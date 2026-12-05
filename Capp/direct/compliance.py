"""Capp/direct/compliance.py — the Direct Owner files his own returns: mark a calendar item as filed."""
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST

from Capp.audit import log_action
from Capp.direct.guards import direct_perm


@direct_perm('statutory.edit')
@require_POST
def capp_dir_compliance_filed(request, pk):
    from Aapp.app.compliance_tracker import StatutoryReturnTracker
    item = get_object_or_404(StatutoryReturnTracker, pk=pk, company=request.owned_company)
    item.filing_status = 'filed'
    item.filed_date = timezone.now().date()
    item.acknowledgement_no = request.POST.get('ack', '').strip()[:100]
    item.save()
    log_action(request, 'compliance_filed', item.pk, f'{item.act_name} {item.form_number} due {item.due_date}')
    messages.success(request, f'{item.form_number} marked as filed.')
    return redirect('capp_dashboard')
