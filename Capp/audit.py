"""
Capp/audit.py — who did what (frozen contract).

    log_action(request, action, obj=None, detail="")  -> None

Writes one CappAuditLog row. Never raises: an audit failure must not break the
request it describes.
"""
import logging

logger = logging.getLogger(__name__)


def _ip(request):
    raw = request.META.get('HTTP_X_FORWARDED_FOR') or request.META.get('REMOTE_ADDR') or ''
    return raw.split(',')[0].strip() or None


def log_action(request, action, obj=None, detail=''):
    try:
        company = getattr(request, 'owned_company', None)
        if company is None or not request.user.is_authenticated:
            return None
        from Capp.foundation.models import CappAuditLog
        CappAuditLog.objects.create(
            company=company, user=request.user, username=request.user.username,
            role=getattr(request, 'capp_role', '') or '', action=action[:40],
            model=obj.__class__.__name__ if obj is not None else '',
            object_id=str(getattr(obj, 'pk', '') or '')[:40], detail=str(detail)[:300],
            ip=_ip(request))
    except Exception:                                     # pragma: no cover
        logger.exception('audit log failed (action=%s)', action)
    return None
