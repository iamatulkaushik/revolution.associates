"""
Capp/entry/statutory_downloads.py — challans and returns for DIRECT companies (AI-3, E4 part 2).

Same files as Aapp (Aapp/app/services/statutory_files.py, golden-tested). Permission
`challan.download` = DIRECT owner, or DIRECT operator with the flag; never an Under-associate
company. Month batch must be APPROVED; no registration (epfo/esic) = no file (fail closed).
"""
from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect
from django.urls import reverse

from Aapp.app.epf_esi import EpfMonthlyEcr
from Aapp.app.services import statutory_files as sf
from Aapp.app.statutory_gates import get_company_gates
from Capp.access import capp_perm
from Capp.audit import log_action
from Capp.entry.downloads import _gate, _period

PDF, TXT = 'application/pdf', 'text/plain'
XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'


def _hub(month, year):
    return redirect(f"{reverse('capp_ent_dl_hub')}?month={month}&year={year}")


def _check(request, month, year, gate, label):
    """None when allowed, else a redirect: month's batch APPROVED and the registration on file."""
    stop = _gate(request, month, year)
    if stop:
        return stop
    if not get_company_gates(request.owned_company)[gate]:
        messages.error(request, f'No {label} registration on file for this company: nothing to file.')
        return _hub(month, year)
    return None


def _serve(request, month, year, *, gate, label, build, prefix, ext, ctype, action):
    """The one path: period -> approved batch -> registration -> build -> audit -> file."""
    month, year = _period(request, month, year)
    hub, company = _hub(month, year), request.owned_company
    stop = _check(request, month, year, gate, label)
    if stop:
        return stop
    try:
        content, note = build(company, month, year)
    except (sf.NoStatutoryData, sf.StatutoryFileError, LookupError) as e:
        messages.error(request, str(e.args[0]) if e.args else 'Nothing to file.')
        return hub
    log_action(request, action, None, f'{month:02d}/{year} {note}'.strip())
    if note:                                   # never silently leave employees out of a return
        messages.warning(request, f'File downloaded. Note: {note}')
    name = prefix + '_' + company.company_name.replace(' ', '_') + f'_{month}_{year}.{ext}'
    resp = HttpResponse(content, content_type=ctype)
    resp['Content-Disposition'] = f'attachment; filename="{name}"'
    return resp


def _ecr_text(company, month, year):
    content, skipped = sf.ecr_text(company, month, year)
    return content, (f'{len(skipped)} employee(s) without UAN were left out of the ECR: '
                     + ', '.join(skipped) + '.') if skipped else ''


def _epf_challan(company, month, year):
    ecr = EpfMonthlyEcr.objects.filter(company=company, salary_month=month, salary_year=year).first()
    if ecr is None:
        raise LookupError(f'No ECR record for {month:02d}/{year} yet. The EPF challan is built from it.')
    return sf.epf_challan_pdf(company, ecr), ''


@capp_perm('challan.download')
def capp_ent_dl_esi_challan(request, month, year):
    return _serve(request, month, year, gate='esi', label='ESIC', prefix='ESI_Challan', ext='pdf',
                  ctype=PDF, action='download_esi_challan', build=lambda c, m, y: (sf.esi_challan_pdf(c, m, y), ''))


@capp_perm('challan.download')
def capp_ent_dl_esi_upload(request, month, year):
    return _serve(request, month, year, gate='esi', label='ESIC', prefix='ESI_Upload', ext='xlsx',
                  ctype=XLSX, action='download_esi_upload', build=lambda c, m, y: (sf.esi_upload_xlsx(c, m, y), ''))


@capp_perm('challan.download')
def capp_ent_dl_ecr_text(request, month, year):
    return _serve(request, month, year, gate='epf', label='EPFO', prefix='ECR', ext='txt',
                  ctype=TXT, action='download_ecr_text', build=_ecr_text)


@capp_perm('challan.download')
def capp_ent_dl_epf_challan(request, month, year):
    return _serve(request, month, year, gate='epf', label='EPFO', prefix='EPF_Challan', ext='pdf',
                  ctype=PDF, action='download_epf_challan', build=_epf_challan)


@capp_perm('challan.download')
def capp_ent_ecr_create(request, month, year):
    """Create the month's ECR record from payroll (Aapp's own totals function). POST only."""
    month, year = _period(request, month, year)
    stop = _check(request, month, year, 'epf', 'EPFO')
    if stop or request.method != 'POST':
        return stop or _hub(month, year)
    from Aapp.app.epf_esi import _compute_epf_ecr_totals
    company = request.owned_company
    if EpfMonthlyEcr.objects.filter(company=company, salary_month=month, salary_year=year).exists():
        messages.error(request, f'An ECR record for {month:02d}/{year} already exists.')
        return _hub(month, year)
    totals = _compute_epf_ecr_totals(company, month, year)
    if not totals['total_members']:
        messages.error(request, f'No EPF-enrolled employees (with UAN) have salary for {month:02d}/{year}.')
        return _hub(month, year)
    ecr = EpfMonthlyEcr.objects.create(company=company, salary_month=month, salary_year=year,
                                       created_by=request.user, **totals)
    log_action(request, 'ecr_create', ecr, f'{month:02d}/{year}: {totals["total_members"]} members')
    messages.success(request, f'ECR record for {month:02d}/{year} created from payroll.')
    return _hub(month, year)
