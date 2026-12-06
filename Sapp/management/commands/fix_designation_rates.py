"""List or fix designations whose EPF and ESI percentages are all 0.

Such designations make payroll skip EPF/ESI, so payslips show no deduction while the ECR/challan (computed
from statutory rates) still include them.

    python manage.py fix_designation_rates              # report only
    python manage.py fix_designation_rates --apply      # set today's statutory rates
    python manage.py fix_designation_rates --apply --company "Direct Co"
"""
from django.core.management.base import BaseCommand

from Aapp.app.designation import designation
from Aapp.app.employee import employee
from revolution.statutory_rates import DESIGNATION_RATE_DEFAULTS


class Command(BaseCommand):
    help = 'Report or fix designations with 0% EPF and ESI.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true', help='Write the rates (default: report only)')
        parser.add_argument('--company', help='Limit to one company name')

    def handle(self, *args, apply, company, **kw):
        qs = designation.objects.filter(is_deleted=False, ed_epf_per=0, er_epf_per=0, ed_esi_per=0, er_esi_per=0)
        if company:
            qs = qs.filter(company__company_name=company)
        total = 0
        for d in qs.select_related('company'):
            emps = employee.objects.filter(designationID=d)
            covered = sum(1 for e in emps if e.uan_number or e.esic_number)
            self.stdout.write(f'{d.company.company_name} | {d.designationname} | {emps.count()} employees '
                              f'({covered} with UAN or ESIC)')
            if apply:
                for k, v in DESIGNATION_RATE_DEFAULTS.items():
                    setattr(d, k, v)
                d.save()
            total += 1
        verb = 'updated' if apply else 'found (run with --apply to fix)'
        self.stdout.write(self.style.SUCCESS(f'{total} designation(s) {verb}.'))
