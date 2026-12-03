"""Capp/entry/import_templates.py — downloadable Excel templates for the two imports.

The headers are the ones Capp/importer.py (employees) and Capp/entry/attendance.py (ATT sheet)
already recognise, so a filled template imports without any column mapping.
Sheet 1 is the data sheet (DATA / ATT); sheet 2 explains each column.
"""
import calendar
import io
from datetime import date

from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from Aapp.app.employee import employee
from Capp.access import capp_perm
from revolution.app.plan_gate import has_feature

XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
HEAD_FILL = PatternFill('solid', fgColor='0F766E')
HEAD_FONT = Font(bold=True, color='FFFFFF')
BLANK_ROWS = 200

# header, width, kind (text | date | number), required?, help
EMPLOYEE_COLUMNS = [
    ('ID No.', 12, 'text', True, 'Unique employee code. An existing code in your company is updated, not duplicated.'),
    ('Name', 24, 'text', True, 'Full name.'),
    ("Father's Name", 22, 'text', False, 'Optional.'),
    ('Date of Birth', 14, 'date', True, 'dd-mm-yyyy (dd/mm/yyyy and yyyy-mm-dd also read).'),
    ('DOJ', 14, 'date', True, 'Date of joining, dd-mm-yyyy.'),
    ('Department', 18, 'text', True, 'Created under the branch you pick at upload if it does not exist.'),
    ('Designation', 18, 'text', True, 'Created with Basic, HRA and Other below if it does not exist.'),
    ('Mobile No.', 14, 'text', True, '10 digits.'),
    ('Aadhaar No.', 16, 'text', True, '12 digits, no spaces.'),
    ('A/C No.', 20, 'text', True, 'Bank account, 9 to 18 digits.'),
    ('IFSC', 14, 'text', True, 'Example CNRB0001234 (4 letters, 0, 6 letters or digits).'),
    ('ESI No.', 18, 'text', False, '10 or 17 digits. Leave blank if not covered.'),
    ('UAN', 16, 'text', False, 'Optional.'),
    ('Basic', 12, 'number', False, 'Monthly basic, used when the designation is new.'),
    ('HRA', 12, 'number', False, 'Used when the designation is new.'),
    ('Other Allowance', 16, 'number', False, 'Used when the designation is new.'),
    ('Temporary Address', 36, 'text', True, 'Current address. If blank the Permanent Address is used.'),
    ('Permanent Address', 36, 'text', False, 'Optional.'),
]


def _style_sheet(ws, columns):
    for j, (title, width, kind, *_rest) in enumerate(columns, start=1):
        c = ws.cell(row=1, column=j, value=title)
        c.fill, c.font = HEAD_FILL, HEAD_FONT
        c.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        ws.column_dimensions[get_column_letter(j)].width = width
    ws.row_dimensions[1].height = 30
    ws.freeze_panes = 'A2'


def _format_blank_rows(ws, columns, first_row, count):
    """Text columns are pre-formatted as Text so long numbers (Aadhaar, account) keep every digit."""
    fmt = {'text': '@', 'date': 'DD-MM-YYYY', 'number': '0.00'}
    for r in range(first_row, first_row + count):
        for j, (_t, _w, kind, *_rest) in enumerate(columns, start=1):
            ws.cell(row=r, column=j).number_format = fmt[kind]


def _help_sheet(wb, title, intro, rows):
    ws = wb.create_sheet(title)
    ws['A1'] = title
    ws['A1'].font = Font(bold=True, size=14)
    for i, line in enumerate(intro, start=3):
        ws.cell(row=i, column=1, value=line)
    start = 4 + len(intro)
    for j, h in enumerate(('Column', 'Required', 'What to enter'), start=1):
        c = ws.cell(row=start, column=j, value=h)
        c.fill, c.font = HEAD_FILL, HEAD_FONT
    for i, (a, b, c_) in enumerate(rows, start=start + 1):
        ws.cell(row=i, column=1, value=a)
        ws.cell(row=i, column=2, value=b)
        cell = ws.cell(row=i, column=3, value=c_)
        cell.alignment = Alignment(wrap_text=True, vertical='top')
    ws.column_dimensions['A'].width = 22
    ws.column_dimensions['B'].width = 11
    ws.column_dimensions['C'].width = 90


def _send(wb, filename):
    buf = io.BytesIO()
    wb.save(buf)
    resp = HttpResponse(buf.getvalue(), content_type=XLSX)
    resp['Content-Disposition'] = f'attachment; filename="{filename}"'
    return resp


@capp_perm('employees.add')
def capp_ent_emp_template(request):
    wb = Workbook()
    ws = wb.active
    ws.title = 'DATA'          # the importer looks for a sheet named DATA first
    _style_sheet(ws, EMPLOYEE_COLUMNS)
    _format_blank_rows(ws, EMPLOYEE_COLUMNS, 2, BLANK_ROWS)
    _help_sheet(wb, 'Instructions', [
        'Fill the DATA sheet, one employee per row, starting at row 2. Keep the header row as it is.',
        'Columns may be reordered. Headers are matched by name.',
        'Leave the Text-formatted cells as Text so Aadhaar and account numbers keep every digit.',
        'At upload you pick the branch and a default gender. Rows with problems are shown before anything is saved.',
    ], [(t, 'Yes' if req else 'No', h) for t, _w, _k, req, h in EMPLOYEE_COLUMNS])
    return _send(wb, 'employee_import_template.xlsx')


@capp_perm('attendance.edit')
def capp_ent_att_template(request):
    """ATT sheet prefilled with this company's working employees (ID No. and Name)."""
    company = request.owned_company
    try:
        month, year = int(request.GET.get('month', '')), int(request.GET.get('year', ''))
        calendar.monthrange(year, month)
    except (ValueError, calendar.IllegalMonthError):
        month, year = date.today().month, date.today().year
    use_ot = has_feature(company, 'overtime')
    cols = [('ID No.', 12, 'text', True, 'Employee code. Prefilled, do not change.'),
            ('Name', 26, 'text', False, 'For your reference only. Not imported.'),
            ('ATT', 10, 'number', True, 'Days worked in the month (paid leave counts inside it).'),
            ('H', 10, 'number', False, 'Paid holidays in the month.')]
    if use_ot:
        cols.append(('OT', 10, 'number', False, 'Overtime hours (read as hours, up to 300, 2 decimals).'))
    wb = Workbook()
    ws = wb.active
    ws.title = 'ATT'           # the importer prefers a sheet named ATT
    _style_sheet(ws, cols)
    emps = employee.objects.filter(CompanyID=company, is_working=True).order_by('employeecode')
    n = 0
    for n, e in enumerate(emps, start=2):
        ws.cell(row=n, column=1, value=e.employeecode)
        ws.cell(row=n, column=2, value=e.name)
    rows = max(n - 1, 0)
    _format_blank_rows(ws, cols, 2, max(rows, BLANK_ROWS))
    dim = calendar.monthrange(year, month)[1]
    _help_sheet(wb, 'Instructions', [
        f'Template for {calendar.month_name[month]} {year} ({dim} days). Choose the same month and year when you upload.',
        'ATT and H are summary columns, one row per employee. Blank rows are skipped.',
        f'ATT cannot be more than {dim}. Leave days are entered later in the attendance grid.',
        'Employees added after you downloaded this file can be typed at the bottom using their ID No.',
    ], [(t, 'Yes' if req else 'No', h) for t, _w, _k, req, h in cols])
    return _send(wb, f'attendance_template_{year}_{month:02d}.xlsx')
