"""Capp/entry/excel_downloads.py — Excel versions of the payroll reports, for sharing with the party.

Same gate and permission as the PDF downloads (batch APPROVED, payroll.download).
The Excel carries every payroll head, statutory numbers, bank details and employer cost,
with live SUM formulas in the total rows so the party can re-check the sheet.
"""
import io

from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from Capp.access import capp_perm
from Capp.audit import log_action
from Capp.entry.downloads import _gate, _period

XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
MONTHS = ['', 'January', 'February', 'March', 'April', 'May', 'June', 'July', 'August',
          'September', 'October', 'November', 'December']
NAVY, TEAL, GREY = '1F3A5F', '0F766E', 'E8EEF4'
MONEY = '#,##0.00'
THIN = Side(style='thin', color='B8C4D0')
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

# (header, width, kind, value(slip, emp)), kind: t text | n number | m money | d date
# Grouped for the coloured band above the header row.
GROUPS = [
    ('EMPLOYEE', NAVY, [
        ('Emp Code', 11, 't', lambda s, e: e.employeecode),
        ('Name', 26, 't', lambda s, e: e.name),
        ("Father's Name", 22, 't', lambda s, e: e.fathername),
        ('Designation', 18, 't', lambda s, e: e.designationID.designationname),
        ('Department', 16, 't', lambda s, e: e.departmentID.department_name),
        ('Branch', 14, 't', lambda s, e: e.branchID.branch_name),
        ('Date of Joining', 13, 'd', lambda s, e: e.dateofjoining),
        ('UAN', 14, 't', lambda s, e: e.uan_number),
        ('ESIC No', 13, 't', lambda s, e: e.esic_number),
    ]),
    ('ATTENDANCE', TEAL, [
        ('Days in Month', 9, 'n', lambda s, e: s.total_days),
        ('Days Worked', 9, 'n', lambda s, e: s.working_days),
        ('Paid Days', 9, 'n', lambda s, e: s.paid_days),
        ('Leave Days', 9, 'n', lambda s, e: s.leave_days),
        ('OT Hours', 9, 'n', lambda s, e: s.overtime_hours),
    ]),
    ('EARNINGS', NAVY, [
        ('Basic', 12, 'm', lambda s, e: s.basic_earned),
        ('DA', 11, 'm', lambda s, e: s.da_earned),
        ('HRA', 11, 'm', lambda s, e: s.hra_earned),
        ('Conveyance', 11, 'm', lambda s, e: s.conveyance_earned),
        ('Medical', 11, 'm', lambda s, e: s.medical_allowance_earned),
        ('Lunch', 10, 'm', lambda s, e: s.lunch_allowance_earned),
        ('CCA', 10, 'm', lambda s, e: s.cca_earned),
        ('Special', 11, 'm', lambda s, e: s.special_allowance_earned),
        ('Travel', 10, 'm', lambda s, e: s.travel_allowance_earned),
        ('Washing', 10, 'm', lambda s, e: s.washing_allowance_earned),
        ('Cycle', 10, 'm', lambda s, e: s.cycle_allowance_earned),
        ('Other Allow.', 11, 'm', lambda s, e: s.other_allowance_earned),
        ('OT Amount', 11, 'm', lambda s, e: s.overtime_amount),
        ('Bonus', 11, 'm', lambda s, e: s.bonus_amount),
        ('GROSS', 13, 'M', lambda s, e: s.gross_earnings),
    ]),
    ('DEDUCTIONS', TEAL, [
        ('EPF', 11, 'm', lambda s, e: s.pf_deduction),
        ('ESI', 10, 'm', lambda s, e: s.esi_deduction),
        ('Labour Welfare', 10, 'm', lambda s, e: s.labour_welfare_deduction),
        ('Prof. Tax', 10, 'm', lambda s, e: s.professional_tax),
        ('Income Tax', 10, 'm', lambda s, e: s.income_tax),
        ('Loan', 10, 'm', lambda s, e: s.loan_deduction),
        ('Advance', 10, 'm', lambda s, e: s.advance_deduction),
        ('Late Fine', 10, 'm', lambda s, e: s.late_fine),
        ('Other Ded.', 10, 'm', lambda s, e: s.other_deduction),
        ('TOTAL DED.', 13, 'M', lambda s, e: s.total_deductions),
    ]),
    ('PAYABLE', NAVY, [
        ('Reimbursement', 12, 'm', lambda s, e: s.reimbursement),
        ('NET PAY', 14, 'M', lambda s, e: s.net_pay),
    ]),
    ('EMPLOYER', TEAL, [
        ('EPF (Employer)', 12, 'm', lambda s, e: s.pf_employer_contribution),
        ('ESI (Employer)', 12, 'm', lambda s, e: s.esi_employer_contribution),
        ('LWF (Employer)', 11, 'm', lambda s, e: s.labour_welfare_employer_contribution),
        ('Total Cost to Employer', 15, 'M', lambda s, e: s.employer_total_cost),
    ]),
    ('BANK', NAVY, [
        ('Bank', 20, 't', lambda s, e: e.bank_name),
        ('Account No', 20, 't', lambda s, e: e.bank_account),
        ('IFSC', 13, 't', lambda s, e: e.bank_ifsc),
    ]),
]


def _slips(request, month, year):
    from Aapp.app.salary_processing import salary_slip
    return (salary_slip.objects
            .filter(company_id=request.owned_company, processing_id__month=month, processing_id__year=year)
            .select_related('employee_id', 'employee_id__designationID', 'employee_id__departmentID',
                            'employee_id__branchID', 'processing_id')
            .order_by('employee_id__employeecode'))


def _company_header(ws, company, title, last_col):
    addr = ', '.join(x for x in (company.address1, company.address2, company.address3, company.pin) if x)
    lines = [(company.company_name, Font(bold=True, size=15, color=NAVY)),
             (addr, Font(size=10, color='444444')),
             (' | '.join(x for x in (f'PAN {company.pan}' if company.pan else '',
                                     f'TAN {company.tan}' if company.tan else '') if x), Font(size=10, color='444444')),
             (title, Font(bold=True, size=12, color=TEAL))]
    for r, (text, font) in enumerate(lines, start=1):
        ws.cell(row=r, column=1, value=text).font = font
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=min(last_col, 12))
    return len(lines)


def _send(wb, name):
    buf = io.BytesIO()
    wb.save(buf)
    return HttpResponse(buf.getvalue(), content_type=XLSX,
                        headers={'Content-Disposition': f'attachment; filename="{name}"'})


def _style_cell(c, kind):
    c.border = BORDER
    if kind in ('m', 'M'):
        c.number_format = MONEY
    elif kind == 'd':
        c.number_format = 'DD-MM-YYYY'
        c.alignment = Alignment(horizontal='center')
    elif kind == 'n':
        c.number_format = '0.##'
        c.alignment = Alignment(horizontal='center')
    if kind == 'M':
        c.font = Font(bold=True)


@capp_perm('payroll.download')
def capp_ent_dl_sheet_xlsx(request, month, year):
    month, year = _period(request, month, year)
    blocked = _gate(request, month, year)
    if blocked:
        return blocked
    company = request.owned_company
    cols = [(g, colr, h, w, k, fn) for g, colr, hs in GROUPS for h, w, k, fn in hs]
    wb = Workbook()
    ws = wb.active
    ws.title = 'Salary Sheet'
    top = _company_header(ws, company, f'SALARY SHEET FOR {MONTHS[month].upper()} {year}', len(cols))
    band, head, first = top + 2, top + 3, top + 4
    j = 2                                            # column 1 is S.No
    for g, colr, hs in GROUPS:                       # coloured group band
        ws.cell(row=band, column=j, value=g)
        ws.merge_cells(start_row=band, start_column=j, end_row=band, end_column=j + len(hs) - 1)
        for k in range(j, j + len(hs)):
            ws.cell(row=band, column=k).fill = PatternFill('solid', fgColor=colr)
        ws.cell(row=band, column=j).font = Font(bold=True, color='FFFFFF')
        ws.cell(row=band, column=j).alignment = Alignment(horizontal='center')
        j += len(hs)
    ws.cell(row=head, column=1, value='S.No')
    ws.column_dimensions['A'].width = 6
    for c, (g, colr, h, w, k, fn) in enumerate(cols, start=2):
        cell = ws.cell(row=head, column=c, value=h)
        cell.font, cell.fill = Font(bold=True), PatternFill('solid', fgColor=GREY)
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        cell.border = BORDER
        ws.column_dimensions[get_column_letter(c)].width = w
    ws.cell(row=head, column=1).font = Font(bold=True)
    ws.cell(row=head, column=1).fill = PatternFill('solid', fgColor=GREY)
    ws.cell(row=head, column=1).border = BORDER
    ws.row_dimensions[head].height = 32
    r = first
    for n, s in enumerate(_slips(request, month, year), start=1):
        e = s.employee_id
        ws.cell(row=r, column=1, value=n).border = BORDER
        for c, (g, colr, h, w, k, fn) in enumerate(cols, start=2):
            v = fn(s, e)
            cell = ws.cell(row=r, column=c, value=(float(v) if k in ('m', 'M', 'n') and v is not None else v))
            _style_cell(cell, k)
        r += 1
    last = r - 1
    ws.cell(row=r, column=1, value='TOTAL').font = Font(bold=True)
    for c, (g, colr, h, w, k, fn) in enumerate(cols, start=2):
        cell = ws.cell(row=r, column=c)
        if k in ('m', 'M') or h in ('OT Hours',):
            L = get_column_letter(c)
            cell.value = f'=SUM({L}{first}:{L}{last})' if last >= first else 0
            cell.number_format = MONEY if k != 'n' else '0.##'
        cell.font, cell.fill, cell.border = Font(bold=True), PatternFill('solid', fgColor=GREY), BORDER
    ws.cell(row=r, column=1).fill = PatternFill('solid', fgColor=GREY)
    ws.freeze_panes = ws.cell(row=first, column=4)
    ws.auto_filter.ref = f'A{head}:{get_column_letter(len(cols) + 1)}{max(last, head)}'
    ws.page_setup.orientation = 'landscape'
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = f'{band}:{head}'
    log_action(request, 'download_salary_sheet_xlsx', None, f'{month:02d}/{year}')
    return _send(wb, f'SalarySheet_{MONTHS[month]}_{year}.xlsx')


# ── Abstract ──────────────────────────────────────────────────────────────────
ABSTRACT_FIELDS = [
    ('Head count', None), ('Days Worked', 'working_days'), ('Basic', 'basic_earned'), ('DA', 'da_earned'),
    ('HRA', 'hra_earned'), ('Allowances', None), ('OT Amount', 'overtime_amount'), ('Bonus', 'bonus_amount'),
    ('GROSS', 'gross_earnings'), ('EPF', 'pf_deduction'), ('ESI', 'esi_deduction'),
    ('Labour Welfare', 'labour_welfare_deduction'), ('Prof. Tax', 'professional_tax'),
    ('Income Tax', 'income_tax'), ('Loan + Advance', None), ('Other Ded.', None),
    ('TOTAL DED.', 'total_deductions'), ('NET PAY', 'net_pay'), ('EPF (Employer)', 'pf_employer_contribution'),
    ('ESI (Employer)', 'esi_employer_contribution'), ('LWF (Employer)', 'labour_welfare_employer_contribution'),
    ('Total Cost to Employer', 'employer_total_cost'),
]
ALLOW = ['conveyance_earned', 'medical_allowance_earned', 'lunch_allowance_earned', 'cca_earned',
         'special_allowance_earned', 'travel_allowance_earned', 'washing_allowance_earned',
         'cycle_allowance_earned', 'other_allowance_earned']


def _f(x):
    return float(x or 0)


def _values(slips):
    """One row of the abstract for a list of slips."""
    row = {'Head count': len(slips)}
    for label, field in ABSTRACT_FIELDS:
        if field:
            row[label] = sum(_f(getattr(s, field)) for s in slips)
    row['Allowances'] = sum(_f(getattr(s, a)) for s in slips for a in ALLOW)
    row['Loan + Advance'] = sum(_f(s.loan_deduction) + _f(s.advance_deduction) for s in slips)
    row['Other Ded.'] = sum(_f(s.late_fine) + _f(s.other_deduction) for s in slips)
    return row


def _group_sheet(wb, title, company, heading, groups, month, year):
    ws = wb.create_sheet(title)
    top = _company_header(ws, company, f'SALARY ABSTRACT — {heading.upper()} — {MONTHS[month].upper()} {year}',
                          len(ABSTRACT_FIELDS) + 1)
    head = top + 2
    ws.cell(row=head, column=1, value=heading)
    for c, (label, _f_) in enumerate(ABSTRACT_FIELDS, start=2):
        ws.cell(row=head, column=c, value=label)
    for c in range(1, len(ABSTRACT_FIELDS) + 2):
        cell = ws.cell(row=head, column=c)
        cell.font, cell.fill, cell.border = Font(bold=True, color='FFFFFF'), PatternFill('solid', fgColor=NAVY), BORDER
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        ws.column_dimensions[get_column_letter(c)].width = 24 if c == 1 else 13
    ws.row_dimensions[head].height = 32
    r = head + 1
    for name in sorted(groups):
        vals = _values(groups[name])
        ws.cell(row=r, column=1, value=name).border = BORDER
        for c, (label, _f_) in enumerate(ABSTRACT_FIELDS, start=2):
            cell = ws.cell(row=r, column=c, value=vals[label])
            cell.border = BORDER
            cell.number_format = '0' if label == 'Head count' else MONEY
        r += 1
    ws.cell(row=r, column=1, value='TOTAL')
    for c in range(2, len(ABSTRACT_FIELDS) + 2):
        L = get_column_letter(c)
        ws.cell(row=r, column=c, value=f'=SUM({L}{head + 1}:{L}{r - 1})' if r > head + 1 else 0).number_format = \
            '0' if c == 2 else MONEY
    for c in range(1, len(ABSTRACT_FIELDS) + 2):
        cell = ws.cell(row=r, column=c)
        cell.font, cell.fill, cell.border = Font(bold=True), PatternFill('solid', fgColor=GREY), BORDER
    ws.freeze_panes = ws.cell(row=head + 1, column=2)
    ws.page_setup.orientation = 'landscape'
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True


@capp_perm('payroll.download')
def capp_ent_dl_abstract_xlsx(request, month, year):
    month, year = _period(request, month, year)
    blocked = _gate(request, month, year)
    if blocked:
        return blocked
    company = request.owned_company
    slips = list(_slips(request, month, year))
    wb = Workbook()
    wb.remove(wb.active)
    by = {'Company total': {'All employees': slips}}
    by['By department'] = {}
    by['By designation'] = {}
    by['By branch'] = {}
    for s in slips:
        e = s.employee_id
        by['By department'].setdefault(e.departmentID.department_name, []).append(s)
        by['By designation'].setdefault(e.designationID.designationname, []).append(s)
        by['By branch'].setdefault(e.branchID.branch_name, []).append(s)
    for title, heading in (('Company total', 'Company'), ('By department', 'Department'),
                           ('By designation', 'Designation'), ('By branch', 'Branch')):
        _group_sheet(wb, title, company, heading, by[title], month, year)
    log_action(request, 'download_salary_abstract_xlsx', None, f'{month:02d}/{year}')
    return _send(wb, f'SalaryAbstract_{MONTHS[month]}_{year}.xlsx')
