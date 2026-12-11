"""Fill a company's compliance calendar with a full year of TEST items so every dashboard element has a value.

    python manage.py seed_compliance_demo --company "Direct Co" --year 2026

Monthly EPF ECR and ESI challan items for every month (due 15th of the next month), plus the standard
half-yearly and annual returns. Past items are marked filed (with a fake acknowledgement number) except
a few left pending so the Overdue table has rows. Safe to re-run: existing items are skipped.
Test data only. Do not run on a live company.
"""
import random
from datetime import date

from django.core.management.base import BaseCommand, CommandError

from Aapp.app.compliance_tracker import STANDARD_COMPLIANCE_CALENDAR, StatutoryReturnTracker
from Sapp.app.company import Company

MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
LEFT_OVERDUE = {('ESI', 8), ('EPF', 10)}      # (kind, period month) kept pending although the due date has passed


class Command(BaseCommand):
    help = 'Seed a year of test compliance items for one company.'

    def add_arguments(self, parser):
        parser.add_argument('--company', required=True, help='Company name (exact)')
        parser.add_argument('--year', type=int, default=date.today().year)

    def handle(self, *args, company, year, **kw):
        co = Company.objects.filter(company_name=company).first()
        if not co:
            raise CommandError(f'No company named "{company}".')
        rnd, today, made = random.Random(year), date.today(), 0

        def add(act, form, desc, freq, due, period, left_pending=False, penalty=''):
            nonlocal made
            obj, created = StatutoryReturnTracker.objects.get_or_create(
                company=co, act_name=act, form_number=form, return_description=desc, due_date=due,
                defaults={'frequency': freq, 'period_covered': period, 'penalty_if_late': penalty})
            if created:
                made += 1
                if due < today and not left_pending:
                    obj.filing_status, obj.filed_date = 'filed', date.fromordinal(due.toordinal() - rnd.randint(1, 4))
                    obj.acknowledgement_no = f'ACK{rnd.randint(10**9, 10**10 - 1)}'
                    obj.save()

        for m in range(1, 13):
            ny, nm = (year + 1, 1) if m == 12 else (year, m + 1)
            due = date(ny, nm, 15)
            add('EPF & MP Act 1952', 'ECR', 'Monthly Electronic Challan cum Return', 'monthly', due,
                f'{MON[m - 1]} {year}', ('EPF', m) in LEFT_OVERDUE,
                'Interest 12% p.a. and damages under section 14B')
            add('ESI Act 1948', 'ESI Challan', 'Monthly Contribution Payment', 'monthly', due,
                f'{MON[m - 1]} {year}', ('ESI', m) in LEFT_OVERDUE, 'Interest 12% p.a. on delayed payment')
        for act, form, desc, freq, day, month in STANDARD_COMPLIANCE_CALENDAR:
            if freq == 'monthly':
                continue
            due_year = year + 1 if (month and month <= 2 and freq != 'monthly') else year
            try:
                add(act, form, desc, freq, date(due_year, month or 1, day), str(year))
            except ValueError:
                continue
        self.stdout.write(self.style.SUCCESS(f'{made} compliance items created for {co.company_name} ({year}).'))
