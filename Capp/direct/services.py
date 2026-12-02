"""Capp/direct/services.py — updates behind the DIRECT dashboard cards.

Called from views (POST only) once the screens exist; nothing calls it yet.
Reads live in dashboard.py. Every function takes the company from
request.owned_company, writes inside a transaction, and logs through
Capp.audit.log_action.

PROVISIONAL RULES. These are open for discussion, so each is isolated in one
place and marked below:
  - who may lock and unlock a month (lock_data / unlock_data)
  - what a lock blocks (assert_unlocked, called by entry screens later)
  - whether approval needs a second person (decide_approval)
  - how step status follows the Aapp batch (sync_cycle_steps)
"""
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from Capp.audit import log_action
from Capp.direct import dashboard as dash
from Capp.direct.models import (
    CYCLE_STEPS, STEP_ORDER, DirectApproval, DirectAttentionItem, DirectCycleStep,
    DirectDataLock, DirectKpiSnapshot, DirectPayrollCycle,
)


class LockedError(Exception):
    """Raised when a change is attempted on a locked month."""


class ApprovalError(Exception):
    """Raised when an approval request or decision breaks a rule."""


# ── cycle ────────────────────────────────────────────────────────────────────

@transaction.atomic
def get_or_create_cycle(request, month, year):
    """The company's cycle for this month with all six step rows in place."""
    company = request.owned_company
    cycle, created = DirectPayrollCycle.objects.get_or_create(
        company=company, month=month, year=year,
        defaults={'created_by': request.user, 'salary_processing': dash.get_batch(company, month, year)})
    for key, _ in CYCLE_STEPS:
        DirectCycleStep.objects.get_or_create(
            cycle=cycle, step_key=key, defaults={'sort_order': STEP_ORDER[key]})
    if created:
        log_action(request, 'cycle.create', cycle, f'{month:02d}-{year}')
    return cycle


@transaction.atomic
def set_step_status(request, cycle, step_key, status, note=''):
    """Move one step. Only forward-safe rule enforced: a step cannot be DONE
    while an earlier step is not DONE. Everything else is provisional."""
    if cycle.company_id != request.owned_company.pk:
        raise PermissionError('Cycle belongs to another company')
    step = DirectCycleStep.objects.select_for_update().get(cycle=cycle, step_key=step_key)
    if status == 'DONE':
        earlier = DirectCycleStep.objects.filter(
            cycle=cycle, sort_order__lt=step.sort_order).exclude(status='DONE')
        if earlier.exists():
            raise ApprovalError('Finish the earlier steps first.')
    step.status = status
    step.note = note
    step.completed_at = timezone.now() if status == 'DONE' else None
    step.completed_by = request.user if status == 'DONE' else None
    step.save()
    log_action(request, 'cycle.step', step, f'{step_key} -> {status}')
    return step


@transaction.atomic
def sync_cycle_steps(request, cycle):
    """Align stored step rows with the Aapp batch status (PROVISIONAL mapping).

    Call after payroll is processed, approved or paid. Steps already DONE are
    not reopened here; reopening is a separate, explicit action.
    """
    batch = dash.get_batch(request.owned_company, cycle.month, cycle.year)
    if batch and cycle.salary_processing_id != batch.pk:
        cycle.salary_processing = batch
        cycle.save(update_fields=['salary_processing'])
    states = dash.derive_step_states(batch.status if batch else None)
    for step in cycle.steps.all():
        if states[step.step_key] == 'DONE' and step.status != 'DONE':
            step.status = 'DONE'
            step.completed_at = timezone.now()
            step.save(update_fields=['status', 'completed_at'])


# ── attention items ──────────────────────────────────────────────────────────

@transaction.atomic
def refresh_attention(request, cycle):
    """Recompute alerts from Aapp and store them. Items no longer found are RESOLVED."""
    company = request.owned_company
    live = {a['code']: a for a in dash.attention_live(company, cycle.month, cycle.year)}
    now = timezone.now()
    for code, a in live.items():
        row, _ = DirectAttentionItem.objects.get_or_create(
            cycle=cycle, code=code,
            defaults={'company': company, 'severity': a['severity'], 'title': a['title']})
        row.severity, row.title = a['severity'], a['title']
        row.blocks_step, row.item_count, row.detail = a['blocks_step'], a['count'], a['detail']
        if row.status == 'RESOLVED':          # came back, so reopen it
            row.status, row.resolved_at = 'OPEN', None
        row.save()
    stale = DirectAttentionItem.objects.filter(cycle=cycle, status='OPEN').exclude(code__in=live)
    stale.update(status='RESOLVED', resolved_at=now, item_count=0)
    return len(live)


@transaction.atomic
def snooze_attention(request, cycle, code):
    """Hide a REVIEW item for now. Items that block payroll cannot be snoozed."""
    row = DirectAttentionItem.objects.get(cycle=cycle, code=code, company=request.owned_company)
    if row.severity == 'BLOCKER':
        raise ApprovalError('Items that block payroll cannot be snoozed.')
    row.status = 'SNOOZED'
    row.save(update_fields=['status'])
    log_action(request, 'attention.snooze', row, code)
    return row


# ── KPI snapshots ────────────────────────────────────────────────────────────

@transaction.atomic
def refresh_kpis(request, cycle):
    """Store the four KPI cards for the cycle. Frozen rows are left untouched."""
    company, m, y = request.owned_company, cycle.month, cycle.year
    hc = dash.headcount_card(company, m, y)
    np_ = dash.net_payroll_card(company, m, y)
    sl = dash.statutory_liability(company, m, y)
    ps = dash.payslips_ready_card(company, m, y)
    values = {
        'HEADCOUNT': (Decimal(hc['active']), None, {k: hc[k] for k in ('joined', 'exited', 'plan_limit')}),
        'NET_PAYROLL': (np_['value'], np_['prev'], {'change_pct': str(np_['change_pct'])}),
        'STAT_LIABILITY': (sl['total'], None, {p['key']: str(p['amount']) for p in sl['parts']}),
        'PAYSLIPS_READY': (Decimal(ps['ready']), Decimal(ps['total']), {}),
    }
    for key, (value, prev, breakdown) in values.items():
        snap, _ = DirectKpiSnapshot.objects.get_or_create(
            cycle=cycle, key=key, defaults={'company': company})
        if snap.is_frozen:
            continue
        snap.value, snap.prev_value, snap.breakdown = value, prev, breakdown
        snap.save()


@transaction.atomic
def freeze_kpis(request, cycle):
    """Stop refreshes so the figures shown at sign-off cannot drift."""
    DirectKpiSnapshot.objects.filter(cycle=cycle, company=request.owned_company).update(is_frozen=True)
    log_action(request, 'kpi.freeze', cycle)


# ── data locks (PROVISIONAL) ─────────────────────────────────────────────────

@transaction.atomic
def lock_data(request, month, year, scope, reason=''):
    """Lock one scope for one month. Idempotent: an existing active lock is returned."""
    company = request.owned_company
    existing = DirectDataLock.objects.filter(
        company=company, month=month, year=year, scope=scope, unlocked_at__isnull=True).first()
    if existing:
        return existing
    lock = DirectDataLock.objects.create(
        company=company, month=month, year=year, scope=scope,
        locked_by=request.user, reason=reason)
    log_action(request, 'lock.create', lock, f'{scope} {month:02d}-{year}')
    return lock


@transaction.atomic
def unlock_data(request, month, year, scope, reason):
    """Release the active lock. A reason is required; the row is kept for the audit trail."""
    if not reason.strip():
        raise ApprovalError('Give a reason to unlock.')
    lock = DirectDataLock.objects.select_for_update().filter(
        company=request.owned_company, month=month, year=year, scope=scope,
        unlocked_at__isnull=True).first()
    if lock is None:
        return None
    lock.unlocked_at, lock.unlocked_by, lock.unlock_reason = timezone.now(), request.user, reason
    lock.save()
    log_action(request, 'lock.release', lock, f'{scope} {month:02d}-{year}: {reason}')
    return lock


def assert_unlocked(company, month, year, scope):
    """Entry screens call this before saving; raises LockedError on a locked month."""
    if dash.is_locked(company, month, year, scope):
        raise LockedError(f'{scope.title()} for {month:02d}-{year} is locked.')


# ── dual approval (PROVISIONAL) ──────────────────────────────────────────────

@transaction.atomic
def request_approval(request, cycle, kind, note=''):
    """Ask for sign-off. Only one PENDING request per kind at a time."""
    if cycle.company_id != request.owned_company.pk:
        raise PermissionError('Cycle belongs to another company')
    if DirectApproval.objects.filter(cycle=cycle, kind=kind, status='PENDING').exists():
        raise ApprovalError('A request is already waiting for approval.')
    row = DirectApproval.objects.create(cycle=cycle, kind=kind, requested_by=request.user, note=note)
    log_action(request, 'approval.request', row, kind)
    return row


@transaction.atomic
def decide_approval(request, approval, approve, note=''):
    """Approve or reject. When dual approval is on, the requester cannot decide."""
    if approval.cycle.company_id != request.owned_company.pk:
        raise PermissionError('Cycle belongs to another company')
    if approval.status != 'PENDING':
        raise ApprovalError('This request was already decided.')
    if dash.get_setting(request.owned_company).dual_approval_required \
            and approval.requested_by_id == request.user.pk:
        raise ApprovalError('A second person must approve this.')
    approval.status = 'APPROVED' if approve else 'REJECTED'
    approval.decided_by, approval.decided_at, approval.note = request.user, timezone.now(), note
    approval.save()
    log_action(request, 'approval.decide', approval, approval.status)
    return approval
