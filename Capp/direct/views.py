"""Capp/direct/views.py — DIRECT company pages. Read-only for now: the dashboard only.

All data comes from Capp.direct.dashboard (one function per card). Buttons link
to screens that already exist; where a screen is not built yet the link is left
empty and the template shows "Coming soon" instead of a dead link.
"""
from datetime import date
from functools import wraps

from django.contrib import messages
from django.shortcuts import redirect, render
from django.urls import NoReverseMatch, reverse

from Capp.access import capp_perm, get_mode
from Capp.direct import dashboard as dash

# Target URL name per tile / alert / step. None = screen not built yet.
TILE_URLS = {
    'add_employee': 'capp_employee_list',
    'upload_attendance': 'capp_ent_att_grid',
    'run_payroll': 'capp_dir_payroll',
    'bank_file': 'capp_bank_file',
}
ALERT_URLS = {
    'attendance_missing': 'capp_ent_att_grid',
    'missing_punches': None,
    'no_bank_details': 'capp_employee_list',
    'no_statutory_setup': 'capp_employee_list',
    'arrears_review': None,
}
STEP_URLS = {'COMPLIANCE': 'capp_compliance', 'REVIEW': 'capp_wages_list', 'PAYOUT': 'capp_bank_file'}


def direct_only(view):
    """Send ASSOCIATE companies back to the normal dashboard.

    Kept here until AI-1 adds a mode guard to Capp/access.py; then swap it in.
    """
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if get_mode(request.owned_company) != 'DIRECT':
            messages.error(request, 'This page is only for companies that run their own payroll.')
            return redirect('capp_dashboard')
        return view(request, *args, **kwargs)
    return wrapped


def _href(name):
    if not name:
        return ''
    try:
        return reverse(name)
    except NoReverseMatch:
        return ''


def _period(request):
    """Month and year from ?month=&year=, falling back to today for anything invalid."""
    today = date.today()
    try:
        month, year = int(request.GET.get('month', today.month)), int(request.GET.get('year', today.year))
    except ValueError:
        return today.month, today.year
    if not (1 <= month <= 12 and 2020 <= year <= 2040):
        return today.month, today.year
    return month, year


@capp_perm('employees.view')
@direct_only
def direct_dashboard(request):
    month, year = _period(request)
    ctx = dash.dashboard_context(request, month, year)

    for tile in ctx['quick_actions']:
        tile['href'] = _href(TILE_URLS.get(tile['key']))
    for item in ctx['attention']:
        item['href'] = _href(ALERT_URLS.get(item['code']))

    tracker = ctx['tracker']
    first_block = next((a for a in ctx['attention']
                        if a['severity'] == 'BLOCKER' and a['blocks_step'] == tracker['current_step']), None)
    tracker['href'] = (first_block['href'] if first_block
                       else _href(STEP_URLS.get(tracker['current_step'])))

    ctx.update({
        'months': [(i, date(2000, i, 1).strftime('%B')) for i in range(1, 13)],
        'years': list(range(year - 2, year + 2)),
        'blocker_count': sum(1 for a in ctx['attention'] if a['severity'] == 'BLOCKER'),
        'compliance_url': _href('capp_compliance'),
    })
    return render(request, 'Capp/direct/dashboard.html', ctx)
