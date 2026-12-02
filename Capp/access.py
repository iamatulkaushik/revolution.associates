"""
Capp/access.py — mode- and role-aware permissions (frozen contract).

    get_mode(company)        -> 'DIRECT' | 'ASSOCIATE'
    has_perm(request, perm)  -> bool
    capp_perm(*perms)        -> view decorator; passes only if ALL perms are held
    PERMISSIONS              -> every permission name

Views never compare mode strings; they ask for a permission.

Matrix columns: DIRECT owner, DIRECT operator, ASSOCIATE owner, ASSOCIATE operator.
    True   = allowed
    False  = never
    'flag' = operator needs the matching CompanyOperator flag (see OPERATOR_FLAG)
Owners are additionally limited by the can_view_* flags on CompanyOwnerProfile
(see OWNER_FLAG). Master plan section 4 is the reference.
"""
from functools import wraps

from django.contrib import messages
from django.http import HttpResponseForbidden
from django.shortcuts import redirect

from Capp.views import owner_required

PERMISSIONS = (
    'employees.view', 'employees.add', 'employees.edit', 'employees.relieve',
    'attendance.view', 'attendance.edit',
    'loans.view', 'loans.edit',
    'payroll.process', 'payroll.finalize', 'payroll.download',
    'statutory.edit', 'challan.download', 'bank.edit',
    'masters.edit', 'billing.manage', 'operators.manage',
    # added in AI-1 (view-level, needed to drive the existing menu)
    'wages.view', 'statutory.view', 'compliance.view', 'reports.view',
)

T, F, FLAG = True, False, 'flag'
#                         DIRECT-O  DIRECT-Op  ASSOC-O  ASSOC-Op
MATRIX = {
    'employees.view':    (T, FLAG, T, FLAG),
    'employees.add':     (T, FLAG, T, FLAG),
    'employees.edit':    (T, FLAG, T, FLAG),
    'employees.relieve': (T, F,    F, F),
    'attendance.view':   (T, FLAG, T, FLAG),
    'attendance.edit':   (T, FLAG, T, FLAG),
    'loans.view':        (T, FLAG, T, FLAG),
    'loans.edit':        (T, FLAG, T, FLAG),
    'payroll.process':   (T, F,    F, F),
    'payroll.finalize':  (T, F,    F, F),
    'payroll.download':  (T, FLAG, T, FLAG),
    'statutory.edit':    (T, F,    F, F),
    'challan.download':  (T, FLAG, F, F),     # associate files challans (owner decision)
    'bank.edit':         (T, F,    F, F),
    'masters.edit':      (T, FLAG, T, F),
    'billing.manage':    (T, FLAG, T, F),
    'operators.manage':  (T, F,    T, F),
    'wages.view':        (T, FLAG, T, FLAG),
    'statutory.view':    (T, FLAG, T, FLAG),
    'compliance.view':   (T, FLAG, T, FLAG),
    'reports.view':      (T, FLAG, T, FLAG),
}

# Owner: which CompanyOwnerProfile flag(s) must also be on.
OWNER_FLAG = {
    'employees.view': ('can_view_employees',), 'employees.add': ('can_view_employees',),
    'employees.edit': ('can_view_employees',), 'loans.view': ('can_view_employees',),
    'loans.edit': ('can_view_employees',),
    'attendance.view': ('can_view_attendance',), 'attendance.edit': ('can_view_attendance',),
    'wages.view': ('can_view_wages',), 'payroll.download': ('can_view_wages', 'can_download_pdf'),
    'statutory.view': ('can_view_statutory',), 'challan.download': ('can_view_statutory',),
    'compliance.view': ('can_view_compliance',), 'reports.view': ('can_view_reports',),
    'masters.edit': ('can_manage_masters',), 'billing.manage': ('can_manage_masters',),
}
# Operator: the CompanyOperator flag(s) that must be on.
OPERATOR_FLAG = {
    'employees.view': ('can_view_employees',),
    'employees.add': ('can_view_employees', 'can_add_employees'),
    'employees.edit': ('can_view_employees', 'can_add_employees'),
    'loans.view': ('can_view_employees',),
    'loans.edit': ('can_view_employees', 'can_edit_loans'),
    'attendance.view': ('can_view_attendance',),
    'attendance.edit': ('can_view_attendance', 'can_edit_attendance'),
    'wages.view': ('can_view_wages',),
    'payroll.download': ('can_view_wages', 'can_download_payroll'),
    'statutory.view': ('can_view_statutory',),
    'challan.download': ('can_view_statutory', 'can_download_challans'),
    'compliance.view': ('can_view_compliance',), 'reports.view': ('can_view_reports',),
    'masters.edit': ('can_manage_masters',), 'billing.manage': ('can_manage_billing',),
}


def get_mode(company):
    return getattr(company, 'management_mode', 'ASSOCIATE') or 'ASSOCIATE'


def compute_perms(mode, role, profile):
    """Set of permission names held by this profile. Empty if inactive."""
    if role not in ('OWNER', 'OPERATOR') or profile is None or not profile.can_access_system():
        return set()
    col = (0 if mode == 'DIRECT' else 2) + (0 if role == 'OWNER' else 1)
    flags = OWNER_FLAG if role == 'OWNER' else OPERATOR_FLAG
    held = set()
    for perm, row in MATRIX.items():
        rule = row[col]
        if rule is False:
            continue
        if all(getattr(profile, f, False) for f in flags.get(perm, ())):
            held.add(perm)
    return held


def has_perm(request, perm):
    assert perm in PERMISSIONS, f'unknown permission {perm}'
    perms = getattr(request, 'capp_perms', None)
    return perm in perms if perms is not None else False


def capp_perm_any(*perms):
    """Like capp_perm, but passes when ANY one of the permissions is held."""
    def deco(view_func):
        @wraps(view_func)
        @owner_required
        def _wrapped(request, *args, **kwargs):
            if not any(has_perm(request, p) for p in perms):
                if request.method == 'POST':
                    return HttpResponseForbidden('Permission denied.')
                messages.error(request, 'You do not have permission for that.')
                return redirect('capp_dashboard')
            return view_func(request, *args, **kwargs)
        return _wrapped
    return deco


def capp_perm(*perms):
    def deco(view_func):
        @wraps(view_func)
        @owner_required
        def _wrapped(request, *args, **kwargs):
            if not all(has_perm(request, p) for p in perms):
                if request.method == 'POST':
                    return HttpResponseForbidden('Permission denied.')
                messages.error(request, 'You do not have permission for that.')
                return redirect('capp_dashboard')
            return view_func(request, *args, **kwargs)
        return _wrapped
    return deco
