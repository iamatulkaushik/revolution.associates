"""revolution/app/portal_guard.py

Role gate per portal. Every portal (Aapp, Capp, Sapp) shares one Django User table, so a view that only
checks "logged in" lets a user of one portal walk into another. This middleware checks the user's ROLE
for the portal the request arrived on (django-hosts sets request.urlconf) and answers 403 otherwise.

  Aapp  superuser, associate, sub-user
  Capp  company owner, operator
  Sapp  superuser

Anonymous requests pass through: each view still enforces login. A logged-in user with the wrong role may
still open that portal's login, logout, password-reset and signup pages, so they can switch account.
Cxapp is not gated here yet (its employee portal needs its own role mapping).
"""
from django.core.exceptions import PermissionDenied
from django.urls import Resolver404, resolve

AUTH_NAME_WORDS = ('login', 'logout', 'password_reset', 'signup')


def _has(user, *related_names):
    # hasattr is False when the reverse one-to-one row does not exist
    return any(hasattr(user, name) for name in related_names)


PORTAL_ROLE = {
    'Aapp.urls': lambda u: u.is_superuser or _has(u, 'associate_profile', 'subuser_profile'),
    'Capp.urls': lambda u: _has(u, 'owner_profile', 'operator_profile'),
    'Sapp.urls': lambda u: u.is_superuser,
}


# The root urlconf (www host) also mounts these portals under a path prefix.
PREFIX_PORTAL = {'/associate/': 'Aapp.urls', '/capp/': 'Capp.urls'}


def _portal(request):
    conf = getattr(request, 'urlconf', None)
    if conf in PORTAL_ROLE:
        return conf
    for prefix, name in PREFIX_PORTAL.items():
        if request.path_info.startswith(prefix):
            return name
    return None


class PortalRoleMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        role_ok = PORTAL_ROLE.get(_portal(request))
        user = getattr(request, 'user', None)
        if role_ok and user is not None and user.is_authenticated and not role_ok(user):
            if not self._is_auth_page(request):
                raise PermissionDenied('Your account does not have access to this portal.')
        return self.get_response(request)

    @staticmethod
    def _is_auth_page(request):
        try:
            name = resolve(request.path_info, urlconf=getattr(request, 'urlconf', None)).url_name or ''
        except Resolver404:
            return True                      # let the normal 404 handling answer
        return any(word in name for word in AUTH_NAME_WORDS)
