"""URLs of the ENTRY track (employees, attendance, loans/advances entry, downloads).
Prefixes: entry/ and downloads/.  URL names: capp_ent_*.  Included by Capp/urls.py."""
from django.urls import path, re_path

from Capp.entry import downloads as dl
from Capp.entry import excel_downloads as xl
from Capp.entry import employees as emp
from Capp.entry import import_templates as imt
from Capp.entry import statutory_downloads as sd
from Capp.entry import attendance as att
from Capp.entry import loans as ln

urlpatterns = [
    path('downloads/esi/<int:month>/<int:year>/challan/', sd.capp_ent_dl_esi_challan, name='capp_ent_dl_esi_challan'),
    path('downloads/esi/<int:month>/<int:year>/upload/', sd.capp_ent_dl_esi_upload, name='capp_ent_dl_esi_upload'),
    path('downloads/ecr/<int:month>/<int:year>/text/', sd.capp_ent_dl_ecr_text, name='capp_ent_dl_ecr_text'),
    path('downloads/ecr/<int:month>/<int:year>/create/', sd.capp_ent_ecr_create, name='capp_ent_ecr_create'),
    path('downloads/epf/<int:month>/<int:year>/challan/', sd.capp_ent_dl_epf_challan, name='capp_ent_dl_epf_challan'),
    re_path(r'^entry/(?P<kind>loans|advances)/$', ln.capp_ent_loan_list, name='capp_ent_loan_list'),
    re_path(r'^entry/(?P<kind>loans|advances)/add/$', ln.capp_ent_loan_edit, name='capp_ent_loan_add'),
    re_path(r'^entry/(?P<kind>loans|advances)/(?P<pk>\d+)/edit/$', ln.capp_ent_loan_edit, name='capp_ent_loan_edit'),
    re_path(r'^entry/(?P<kind>loans|advances)/(?P<pk>\d+)/schedule/$', ln.capp_ent_loan_schedule, name='capp_ent_loan_schedule'),
    re_path(r'^entry/(?P<kind>loans|advances)/(?P<pk>\d+)/pdf/$', ln.capp_ent_loan_pdf, name='capp_ent_loan_pdf'),
    re_path(r'^entry/(?P<kind>loans|advances)/(?P<pk>\d+)/stop/$', ln.capp_ent_loan_stop, name='capp_ent_loan_stop'),
    path('entry/attendance/', att.capp_ent_att_grid, name='capp_ent_att_grid'),
    path('entry/attendance/import/', att.capp_ent_att_import, name='capp_ent_att_import'),
    path('entry/attendance/import-template/', imt.capp_ent_att_template, name='capp_ent_att_template'),
    path('entry/employees/import-template/', imt.capp_ent_emp_template, name='capp_ent_emp_template'),
    path('entry/employees/add/', emp.capp_ent_emp_add, name='capp_ent_emp_add'),
    path('entry/employees/<int:pk>/edit/', emp.capp_ent_emp_edit, name='capp_ent_emp_edit'),
    path('entry/employees/relieved/', emp.capp_ent_emp_relieved, name='capp_ent_emp_relieved'),
    path('entry/employees/<int:pk>/reactivate/', emp.capp_ent_emp_reactivate, name='capp_ent_emp_reactivate'),
    path('entry/districts/', emp.capp_ent_districts, name='capp_ent_districts'),
    path('downloads/', dl.capp_ent_dl_hub, name='capp_ent_dl_hub'),
    path('downloads/sheet/<int:month>/<int:year>/', dl.capp_ent_dl_sheet, name='capp_ent_dl_sheet'),
    path('downloads/abstract/<int:month>/<int:year>/', dl.capp_ent_dl_abstract, name='capp_ent_dl_abstract'),
    path('downloads/sheet/<int:month>/<int:year>/xlsx/', xl.capp_ent_dl_sheet_xlsx, name='capp_ent_dl_sheet_xlsx'),
    path('downloads/sheet/<int:month>/<int:year>/xlsx-party/', xl.capp_ent_dl_sheet_party_xlsx,
         name='capp_ent_dl_sheet_party_xlsx'),
    path('downloads/abstract/<int:month>/<int:year>/xlsx/', xl.capp_ent_dl_abstract_xlsx,
         name='capp_ent_dl_abstract_xlsx'),
    path('downloads/slip/<int:slip_id>/', dl.capp_ent_dl_slip, name='capp_ent_dl_slip'),
    path('downloads/slips/<int:month>/<int:year>/', dl.capp_ent_dl_slips_all, name='capp_ent_dl_slips_all'),
    path('downloads/wages-slips/<int:month>/<int:year>/start/', dl.capp_ent_dl_wages_job_start,
         name='capp_ent_dl_wages_job_start'),
    path('downloads/job/<int:job_id>/', dl.capp_ent_dl_job, name='capp_ent_dl_job'),
    path('downloads/job/<int:job_id>/status.json', dl.capp_ent_dl_job_json, name='capp_ent_dl_job_json'),
    path('downloads/job/<int:job_id>/file/', dl.capp_ent_dl_job_file, name='capp_ent_dl_job_file'),
]
