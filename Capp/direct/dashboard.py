"""Capp/direct/dashboard.py — read-only data for each card on the DIRECT dashboard.

One function per card. Every function takes the company (request.owned_company)
and filters on it, so another company's rows can never appear. Nothing here
writes to the database; writes live in services.py.

Card -> source map (details in docs/capp_upgrade/06_DIRECT_DASHBOARD_DB.md):
    cycle_tracker        ca_dir_cycle_step, else derived from Aapp salary_processing.status
    attention_items      ca_dir_attention_item, else computed live from Aapp
    headcount_card       Aapp employee
    net_payroll_card     Aapp salary_processing
    statutory_liability  Aapp salary_slip
    payslips_ready_card  Aapp salary_processing
    compliance_calendar  Aapp StatutoryReturnTracker + ca_dir_due_rule
    attendance_snapshot  Aapp DailyAttendance
    device_sync_status   Aapp BiometricDevice, PunchLog
    recent_activity      CappAuditLog (AI-1, F5)
    quick_actions        Capp.access permissions + locks and approvals
"""
import calendar
from datetime import date, timedelta
from decimal import Decimal

from django.apps import apps
from django.db.models import F, Max, Q, Sum
from django.utils import timezone

from Aapp.app.arrear import Arrear
from Aapp.app.attandance import attendance
from Aapp.app.biometric_device import BiometricDevice
from Aapp.app.compliance_tracker import StatutoryReturnTracker
from Aapp.app.employee import employee
from Aapp.app.punch_log import DailyAttendance, PunchLog
from Aapp.app.salary_processing import salary_processing, salary_slip
from Aapp.app.statutory_gates import get_company_gates
from Capp.access import has_perm
from Capp.direct.models import (
    CYCLE_STEPS, DirectApproval, DirectAttentionItem, DirectCycleStep,
    DirectDashboardSetting, DirectDataLock, DirectDueRule, DirectPayrollCycle,
)
from revolution.app.plan_limits import employee_limit

ZERO = Decimal('0')
BATCH_ORDER = ['DRAFT', 'PROCESSED', 'APPROVED', 'PAID']

# Text for the main button: "Continue: <verb phrase>". {n} is the open count.
ACTION_TEXT = {
    'attendance_missing': 'enter attendance for {n} employees',
    'missing_punches': 'fix {n} missing punches',
    'no_bank_details': 'add bank details for {n} employees',
    'no_statutory_setup': 'set up PF / ESI for {n} new joiners',
    'arrears_review': 'review {n} arrears',
}
STEP_ACTION = {
    'INPUTS': 'check joiners, exits and loans',
    'ATTENDANCE': 'lock attendance',
    'REVIEW': 'review salaries',
    'COMPLIANCE': 'run compliance checks',
    'SIGNOFF': 'sign off payroll',
    'PAYOUT': 'generate the bank file',
}
STEP_HINT = {
    'INPUTS': 'Joiners, exits, loans',
    'ATTENDANCE': 'Punches and leave',
    'REVIEW': 'Arrears, OT, LOP, loans',
    'COMPLIANCE': 'PF, ESI, PT, TDS checks',
    'SIGNOFF': 'Dual approval',
    'PAYOUT': 'Bank file, payslips',
}


# ── small helpers ─────────────────────────────────────────────────────────────

def month_bounds(month, year):
    last = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last)


def prev_month(month, year):
    return (12, year - 1) if month == 1 else (month - 1, year)


def get_batch(company, month, year):
    """The Aapp payroll batch for this month, or None."""
    return salary_processing.objects.filter(company_id=company, month=month, year=year).first()


def get_cycle(company, month, year):
    return DirectPayrollCycle.objects.filter(company=company, month=month, year=year).first()


def get_setting(company):
    """Dashboard settings; an unsaved default object when the company has none yet."""
    return (DirectDashboardSetting.objects.filter(company=company).first()
            or DirectDashboardSetting(company=company))


def _active_employees(company):
    return employee.objects.filter(CompanyID=company, is_working=True)


# ── data locks and approvals (read side only) ────────────────────────────────

def is_locked(company, month, year, scope):
    """True while an un-released lock exists for this scope and month."""
    return DirectDataLock.objects.filter(
        company=company, month=month, year=year, scope=scope, unlocked_at__isnull=True).exists()


def approval_status(cycle, kind):
    """Latest approval status for the cycle ('PENDING', 'APPROVED', 'REJECTED') or None."""
    if cycle is None:
        return None
    row = DirectApproval.objects.filter(cycle=cycle, kind=kind).order_by('-requested_at').first()
    return row.status if row else None


# ── Needs attention ──────────────────────────────────────────────────────────

def attention_live(company, month, year):
    """Compute the alert list straight from Aapp data. Returns a list of dicts."""
    first, last = month_bounds(month, year)
    items = []

    def add(code, severity, blocks, title, count, detail=None):
        if count:
            items.append({'code': code, 'severity': severity, 'blocks_step': blocks,
                          'title': title, 'count': count, 'detail': detail or {}})

    # Attendance not entered for working employees.
    have = attendance.objects.filter(companyid=company, salary_month=month, salary_year=year
                                     ).values_list('employee_id', flat=True)
    missing_att = _active_employees(company).filter(dateofjoining__lte=last).exclude(pk__in=have).count()
    add('attendance_missing', 'BLOCKER', 'ATTENDANCE', 'Attendance not entered', missing_att)

    # Punch in without a punch out (biometric companies only).
    bad = DailyAttendance.objects.filter(
        company=company, attendance_date__range=(first, last), first_in__isnull=False,
    ).filter(Q(last_out__isnull=True) | Q(last_out=F('first_in')))
    add('missing_punches', 'BLOCKER', 'ATTENDANCE', 'Missing punches', bad.count(),
        {'employees': bad.values('employee').distinct().count()})

    # Cannot be paid without bank details.
    nobank = _active_employees(company).filter(
        Q(bank_account='') | Q(bank_ifsc='') | Q(bank_name='')).count()
    add('no_bank_details', 'BLOCKER', 'PAYOUT', 'Employees without bank details', nobank)

    # New joiners missing the UAN / ESIC number, only for schemes the company is registered for.
    gates = get_company_gates(company)
    gap = Q(pk__in=[])
    if gates['epf']:
        gap |= Q(uan_number='')
    if gates['esi']:
        gap |= Q(esic_number='')
    if gates['epf'] or gates['esi']:
        joiners = _active_employees(company).filter(dateofjoining__range=(first, last)).filter(gap)
        add('no_statutory_setup', 'BLOCKER', 'COMPLIANCE', 'New joiners without PF / ESI set up',
            joiners.count())

    # Backdated pay changes waiting to be paid out this month.
    pending = Arrear.objects.filter(company=company, payout_month=month, payout_year=year, is_paid=False)
    add('arrears_review', 'REVIEW', 'REVIEW', 'Arrears entries to review', pending.count())
    return items


def attention_items(company, month, year):
    """Stored alert rows when the cycle has them, otherwise the live list."""
    cycle = get_cycle(company, month, year)
    if cycle is not None:
        rows = list(DirectAttentionItem.objects.filter(cycle=cycle, status='OPEN'))
        if rows:
            return [{'code': r.code, 'severity': r.severity, 'blocks_step': r.blocks_step,
                     'title': r.title, 'count': r.item_count, 'detail': r.detail} for r in rows]
    return attention_live(company, month, year)


# ── Payroll cycle tracker ────────────────────────────────────────────────────

def derive_step_states(batch_status, blocked_steps=()):
    """Provisional mapping from the Aapp batch status to the six tracker steps.

    Returns {step_key: status}. Only used when a cycle has no stored step rows.
    The real rules depend on the payroll and data-lock decisions still to be made.
    """
    keys = [k for k, _ in CYCLE_STEPS]
    done_upto = {'PROCESSED': 2, 'APPROVED': 5, 'PAID': 6}.get(batch_status, 0)
    states = {}
    current_set = False
    for i, key in enumerate(keys):
        if i < done_upto:
            states[key] = 'DONE'
        elif not current_set:
            states[key] = 'BLOCKED' if key in blocked_steps else 'IN_PROGRESS'
            current_set = True
        else:
            states[key] = 'PENDING'
    return states


def cycle_tracker(company, month, year):
    """Steps with state, the current step and the label for the main button."""
    cycle = get_cycle(company, month, year)
    batch = get_batch(company, month, year)
    alerts = attention_items(company, month, year)
    blocked = {a['blocks_step'] for a in alerts if a['severity'] == 'BLOCKER' and a['blocks_step']}

    stored = {s.step_key: s for s in cycle.steps.all()} if cycle is not None else {}
    derived = derive_step_states(batch.status if batch else None, blocked)

    steps = []
    for key, label in CYCLE_STEPS:
        status = stored[key].status if key in stored else derived[key]
        steps.append({'key': key, 'label': label, 'status': status, 'hint': STEP_HINT[key]})

    current = next((s for s in steps if s['status'] != 'DONE'), None)
    action = None
    if current is not None:
        mine = [a for a in alerts if a['blocks_step'] == current['key'] and a['severity'] == 'BLOCKER']
        if mine:
            top = mine[0]
            action = 'Continue: ' + ACTION_TEXT.get(top['code'], top['title'].lower()).format(n=top['count'])
        else:
            action = 'Continue: ' + STEP_ACTION[current['key']]
    return {
        'steps': steps,
        'current_step': current['key'] if current else None,
        'done_count': sum(1 for s in steps if s['status'] == 'DONE'),
        'total_steps': len(steps),
        'primary_action': action,
        'batch_status': batch.status if batch else None,
    }


# ── KPI cards ────────────────────────────────────────────────────────────────

def headcount_card(company, month, year):
    first, last = month_bounds(month, year)
    everyone = employee.objects.filter(CompanyID=company)
    return {
        'active': everyone.filter(is_working=True).count(),
        'joined': everyone.filter(dateofjoining__range=(first, last)).count(),
        'exited': everyone.filter(dateofleaving__range=(first, last)).count(),
        'plan_limit': employee_limit(company),     # None means unlimited
    }


def net_payroll_card(company, month, year):
    batch = get_batch(company, month, year)
    pm, py = prev_month(month, year)
    prev = get_batch(company, pm, py)
    value = batch.total_net if batch else None
    before = prev.total_net if prev else None
    change = None
    if value is not None and before:
        change = ((value - before) / before * 100).quantize(Decimal('0.1'))
    return {'value': value, 'prev': before, 'change_pct': change,
            'batch_status': batch.status if batch else None}


def statutory_liability(company, month, year):
    """Employee plus employer share of each levy, from this month's salary slips."""
    slips = salary_slip.objects.filter(company_id=company, processing_id__month=month,
                                       processing_id__year=year)
    a = slips.aggregate(
        pf=Sum('pf_deduction'), pf_er=Sum('pf_employer_contribution'),
        esi=Sum('esi_deduction'), esi_er=Sum('esi_employer_contribution'),
        lwf=Sum('labour_welfare_deduction'), lwf_er=Sum('labour_welfare_employer_contribution'),
        pt=Sum('professional_tax'), tds=Sum('income_tax'),
    )

    def n(key):
        return a[key] or ZERO

    parts = [
        {'key': 'TDS', 'label': 'TDS', 'amount': n('tds')},
        {'key': 'EPF', 'label': 'EPF', 'amount': n('pf') + n('pf_er')},
        {'key': 'ESI', 'label': 'ESI', 'amount': n('esi') + n('esi_er')},
        {'key': 'PT', 'label': 'Professional Tax', 'amount': n('pt')},
        {'key': 'LWF', 'label': 'Labour Welfare', 'amount': n('lwf') + n('lwf_er')},
    ]
    parts = [p for p in parts if p['amount'] or p['key'] != 'LWF']   # hide LWF when unused
    biggest = max((p['amount'] for p in parts), default=ZERO)
    for p in parts:
        p['bar_pct'] = int(p['amount'] / biggest * 100) if biggest else 0
    return {'total': sum((p['amount'] for p in parts), ZERO), 'parts': parts,
            'has_data': slips.exists()}


def payslips_ready_card(company, month, year):
    batch = get_batch(company, month, year)
    total = batch.total_employees if batch else _active_employees(company).count()
    ready = 0
    if batch and batch.status in ('APPROVED', 'PAID'):
        ready = salary_slip.objects.filter(processing_id=batch).count()
    return {'ready': ready, 'total': total, 'locked': ready == 0}


# ── Compliance calendar ──────────────────────────────────────────────────────

def compliance_calendar(company, month, year, limit=5):
    today = timezone.localdate()
    batch = get_batch(company, month, year)
    batch_rank = BATCH_ORDER.index(batch.status) if batch and batch.status in BATCH_ORDER else -1
    rules = {(r.act_name, r.form_number): r for r in DirectDueRule.objects.filter(is_active=True)}

    rows = (StatutoryReturnTracker.objects.filter(company=company)
            .filter(Q(filing_status='pending') | Q(filed_date__gte=today - timedelta(days=60)))
            .order_by('due_date')[:limit])
    out = []
    for r in rows:
        if r.filing_status == 'filed':
            status = 'filed'
        elif r.due_date < today:
            status = 'overdue'
        else:
            rule = rules.get((r.act_name, r.form_number))
            needs = rule.needs_batch_status if rule else ''
            ready = (not needs) or batch_rank >= BATCH_ORDER.index(needs)
            status = 'pending' if ready else 'not_ready'
        out.append({'id': r.pk, 'form': r.form_number, 'title': r.return_description,
                    'act': r.act_name, 'period': r.period_covered,
                    'due_date': r.due_date, 'status': status})
    return out


# ── Attendance snapshot and device sync ──────────────────────────────────────

def attendance_snapshot(company, day=None):
    """Counts for one day from biometric data; has_data is False when none exists."""
    day = day or timezone.localdate()
    rows = DailyAttendance.objects.filter(company=company, attendance_date=day)
    total = rows.count()
    present = rows.filter(is_present=True).count()
    absent = rows.filter(is_lop=True).count()
    return {
        'date': day, 'has_data': total > 0, 'present': present, 'absent': absent,
        'late': rows.filter(is_present=True, late_minutes__gt=0).count(),
        # Not present and not loss-of-pay: leave, weekly off or holiday. The monthly
        # attendance table has no per-day leave, so this is the best split available.
        'other': max(total - present - absent, 0),
    }


def device_sync_status(company):
    """One row per active device with synced / offline / never."""
    limit = timedelta(minutes=get_setting(company).device_offline_minutes)
    now = timezone.now()
    devices = BiometricDevice.objects.filter(company=company, is_active=True).order_by('device_name')
    last_punch = dict(PunchLog.objects.filter(device__in=devices)
                      .values_list('device').annotate(m=Max('punch_datetime')))
    out = []
    for d in devices:
        if d.last_sync_at is None:
            status = 'never'
        else:
            status = 'synced' if now - d.last_sync_at <= limit else 'offline'
        out.append({'id': d.pk, 'name': d.device_name, 'type': d.device_type,
                    'last_sync_at': d.last_sync_at, 'last_punch_at': last_punch.get(d.pk),
                    'status': status})
    return out


# ── Recent activity ──────────────────────────────────────────────────────────

def recent_activity(company, limit=4):
    """Latest audit rows. Empty until AI-1 delivers CappAuditLog (package F5)."""
    try:
        log = apps.get_model('Capp', 'CappAuditLog')
    except LookupError:
        return []
    return list(log.objects.filter(company=company).order_by('-at')[:limit])


# ── Quick actions ────────────────────────────────────────────────────────────

def quick_actions(request, month, year):
    """The four action tiles with allowed / locked state and the reason shown on a lock."""
    company = request.owned_company
    cycle = get_cycle(company, month, year)
    batch = get_batch(company, month, year)
    limit = employee_limit(company)
    full = limit is not None and _active_employees(company).count() >= limit
    bank_ok = approval_status(cycle, 'BANK_FILE') == 'APPROVED'

    def tile(key, label, perm, reason=''):
        allowed = has_perm(request, perm) and not reason
        return {'key': key, 'label': label, 'allowed': allowed,
                'reason': reason or ('' if has_perm(request, perm) else 'No permission')}

    return [
        tile('add_employee', 'Add employee', 'employees.add',
             'Employee limit reached for your plan' if full else ''),
        tile('upload_attendance', 'Upload attendance', 'attendance.edit',
             'Attendance is locked for this month' if is_locked(company, month, year, 'ATTENDANCE') else ''),
        tile('run_payroll', 'Run payroll', 'payroll.process',
             'Payroll already approved' if batch and batch.status in ('APPROVED', 'PAID') else ''),
        # Provisional: unlocks only after a BANK_FILE approval row is APPROVED.
        tile('bank_file', 'Generate bank file', 'bank.edit',
             '' if bank_ok else 'Locked until Owner sign-off'),
    ]


# ── Everything for one page load ─────────────────────────────────────────────

def dashboard_context(request, month, year):
    company = request.owned_company
    return {
        'month': month, 'year': year, 'month_name': calendar.month_name[month],
        'tracker': cycle_tracker(company, month, year),
        'attention': attention_items(company, month, year),
        'quick_actions': quick_actions(request, month, year),
        'headcount': headcount_card(company, month, year),
        'net_payroll': net_payroll_card(company, month, year),
        'liability': statutory_liability(company, month, year),
        'payslips': payslips_ready_card(company, month, year),
        'calendar': compliance_calendar(company, month, year),
        'attendance': attendance_snapshot(company),
        'devices': device_sync_status(company),
        'activity': recent_activity(company),
    }
