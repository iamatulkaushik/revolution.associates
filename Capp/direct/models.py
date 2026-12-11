"""Capp.direct models. Owned by the direct track. Imported by Capp/models.py.

Rebuilt from how Capp/direct/dashboard.py and Capp/direct/services.py use them.
Tables use the ca_dir_ prefix. Rules marked PROVISIONAL in services.py (locks,
dual approval, step mapping) are reflected only as plain fields, no logic here.
"""
from django.contrib.auth.models import User
from django.db import models

from Sapp.app.company import Company

__all__ = [
    'CYCLE_STEPS', 'STEP_ORDER', 'DirectPayrollCycle', 'DirectCycleStep',
    'DirectAttentionItem', 'DirectKpiSnapshot', 'DirectDataLock', 'DirectApproval',
    'DirectDashboardSetting', 'DirectDueRule',
]

# The six payroll tracker steps, in order. Keys match STEP_HINT / STEP_ACTION in dashboard.py.
CYCLE_STEPS = [
    ('INPUTS', 'Inputs'),
    ('ATTENDANCE', 'Attendance'),
    ('REVIEW', 'Review'),
    ('COMPLIANCE', 'Compliance'),
    ('SIGNOFF', 'Sign-off'),
    ('PAYOUT', 'Payout'),
]
STEP_ORDER = {key: i for i, (key, _) in enumerate(CYCLE_STEPS, start=1)}

BATCH_STATUS = [('DRAFT', 'Draft'), ('PROCESSED', 'Processed'), ('APPROVED', 'Approved'), ('PAID', 'Paid')]


def _company_fk(related_name):
    return models.ForeignKey(Company, on_delete=models.CASCADE, related_name=related_name,
                             db_column='CompanyID')


class DirectPayrollCycle(models.Model):
    """One payroll month for a DIRECT company. Holds the six tracker steps."""
    company = _company_fk('direct_cycles')
    month = models.PositiveSmallIntegerField()
    year = models.PositiveSmallIntegerField()
    salary_processing = models.ForeignKey('Aapp.salary_processing', null=True, blank=True,
                                          on_delete=models.SET_NULL, related_name='+')
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'Capp'
        db_table = 'ca_dir_payroll_cycle'
        unique_together = [('company', 'month', 'year')]
        ordering = ['-year', '-month']

    def __str__(self):
        return f'{self.company_id} {self.month:02d}-{self.year}'


class DirectCycleStep(models.Model):
    STATUS = [('PENDING', 'Pending'), ('IN_PROGRESS', 'In progress'),
              ('BLOCKED', 'Blocked'), ('DONE', 'Done')]
    cycle = models.ForeignKey(DirectPayrollCycle, on_delete=models.CASCADE, related_name='steps')
    step_key = models.CharField(max_length=20, choices=CYCLE_STEPS)
    sort_order = models.PositiveSmallIntegerField(default=0)
    status = models.CharField(max_length=12, choices=STATUS, default='PENDING')
    note = models.CharField(max_length=300, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    completed_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL,
                                     related_name='+')

    class Meta:
        app_label = 'Capp'
        db_table = 'ca_dir_cycle_step'
        unique_together = [('cycle', 'step_key')]
        ordering = ['sort_order']

    def __str__(self):
        return f'{self.cycle_id} {self.step_key} {self.status}'


class DirectAttentionItem(models.Model):
    """A stored 'needs attention' alert for a cycle. Recomputed by services.refresh_attention."""
    SEVERITY = [('BLOCKER', 'Blocks payroll'), ('REVIEW', 'Review')]
    STATUS = [('OPEN', 'Open'), ('RESOLVED', 'Resolved'), ('SNOOZED', 'Snoozed')]
    cycle = models.ForeignKey(DirectPayrollCycle, on_delete=models.CASCADE,
                              related_name='attention_items')
    company = _company_fk('direct_attention_items')
    code = models.CharField(max_length=40)
    severity = models.CharField(max_length=10, choices=SEVERITY)
    title = models.CharField(max_length=200)
    blocks_step = models.CharField(max_length=20, blank=True, default='')
    item_count = models.PositiveIntegerField(default=0)
    detail = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=10, choices=STATUS, default='OPEN')
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        app_label = 'Capp'
        db_table = 'ca_dir_attention_item'
        unique_together = [('cycle', 'code')]
        ordering = ['severity', 'code']   # BLOCKER sorts before REVIEW

    def __str__(self):
        return f'{self.code} ({self.status})'


class DirectKpiSnapshot(models.Model):
    """Stored KPI card value for a cycle. A frozen row is never refreshed."""
    KEYS = [('HEADCOUNT', 'Headcount'), ('NET_PAYROLL', 'Net payroll'),
            ('STAT_LIABILITY', 'Statutory liability'), ('PAYSLIPS_READY', 'Payslips ready')]
    cycle = models.ForeignKey(DirectPayrollCycle, on_delete=models.CASCADE, related_name='kpis')
    company = _company_fk('direct_kpis')
    key = models.CharField(max_length=20, choices=KEYS)
    value = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    prev_value = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    breakdown = models.JSONField(default=dict, blank=True)
    is_frozen = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'Capp'
        db_table = 'ca_dir_kpi_snapshot'
        unique_together = [('cycle', 'key')]

    def __str__(self):
        return f'{self.key} {self.value}'


class DirectDataLock(models.Model):
    """A month/scope lock. Active while unlocked_at is null; released rows are kept for audit."""
    company = _company_fk('direct_locks')
    month = models.PositiveSmallIntegerField()
    year = models.PositiveSmallIntegerField()
    scope = models.CharField(max_length=20, help_text='e.g. ATTENDANCE (provisional set)')
    locked_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL,
                                  related_name='+')
    locked_at = models.DateTimeField(auto_now_add=True)
    reason = models.CharField(max_length=200, blank=True)
    unlocked_at = models.DateTimeField(null=True, blank=True)
    unlocked_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name='+')
    unlock_reason = models.CharField(max_length=200, blank=True)

    class Meta:
        app_label = 'Capp'
        db_table = 'ca_dir_data_lock'
        indexes = [models.Index(fields=['company', 'year', 'month', 'scope'])]
        ordering = ['-locked_at']

    def __str__(self):
        return f'{self.scope} {self.month:02d}-{self.year}'


class DirectApproval(models.Model):
    """A sign-off request for a cycle (kind is provisional, e.g. BANK_FILE)."""
    STATUS = [('PENDING', 'Pending'), ('APPROVED', 'Approved'), ('REJECTED', 'Rejected')]
    cycle = models.ForeignKey(DirectPayrollCycle, on_delete=models.CASCADE, related_name='approvals')
    kind = models.CharField(max_length=20)
    status = models.CharField(max_length=10, choices=STATUS, default='PENDING')
    requested_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL,
                                     related_name='+')
    requested_at = models.DateTimeField(auto_now_add=True)
    decided_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name='+')
    decided_at = models.DateTimeField(null=True, blank=True)
    note = models.CharField(max_length=300, blank=True)

    class Meta:
        app_label = 'Capp'
        db_table = 'ca_dir_approval'
        ordering = ['-requested_at']

    def __str__(self):
        return f'{self.kind} {self.status}'


class DirectDashboardSetting(models.Model):
    """Per-company dashboard switches. A missing row means these defaults."""
    company = models.OneToOneField(Company, on_delete=models.CASCADE,
                                   related_name='direct_dashboard_setting', db_column='CompanyID')
    dual_approval_required = models.BooleanField(
        default=False, help_text='When on, the person who requests an approval cannot decide it.')
    device_offline_minutes = models.PositiveIntegerField(
        default=30, help_text='A biometric device silent for longer than this shows as offline.')

    class Meta:
        app_label = 'Capp'
        db_table = 'ca_dir_dashboard_setting'

    def __str__(self):
        return f'Dashboard settings {self.company_id}'


class DirectDueRule(models.Model):
    """Global rule: a return (act + form) is not ready until the payroll batch reaches a status."""
    act_name = models.CharField(max_length=120)
    form_number = models.CharField(max_length=60)
    needs_batch_status = models.CharField(max_length=10, choices=BATCH_STATUS, blank=True,
                                          help_text='Blank = no payroll prerequisite.')
    is_active = models.BooleanField(default=True)

    class Meta:
        app_label = 'Capp'
        db_table = 'ca_dir_due_rule'
        unique_together = [('act_name', 'form_number')]

    def __str__(self):
        return f'{self.act_name} / {self.form_number}'
