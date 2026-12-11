"""URLs of the DIRECT track (statutory, challans, payroll processing, direct reports).
Prefix: direct/.  URL names: capp_dir_*.  Included by Capp/urls.py.

Every view here is wrapped in direct_perm (owner login + DIRECT mode + permission),
so an ASSOCIATE company is redirected with a message on any of these URLs.
"""
from django.urls import path

from Capp.direct import bonus as bn
from Capp.direct import challans as ch
from Capp.direct import checklist as ck
from Capp.direct import compliance as cm
from Capp.direct import contract_labour as cl
from Capp.direct import factory as fa
from Capp.direct import fnf
from Capp.direct import nominations as nm
from Capp.direct import payroll as pr
from Capp.direct import registers as rg
from Capp.direct import reports as rp
from Capp.direct import returns as rt
from Capp.direct import statutory as st
from Capp.direct import views as dv

urlpatterns = [
    # ── Dashboard / month-end checklist / statutory setup ────────────────────
    path('direct/dashboard/', dv.direct_dashboard, name='capp_dir_dashboard'),
    path('direct/compliance/<int:pk>/filed/', cm.capp_dir_compliance_filed, name='capp_dir_compliance_filed'),
    path('direct/checklist/', ck.capp_dir_checklist, name='capp_dir_checklist'),
    path('direct/statutory/', st.capp_dir_statutory, name='capp_dir_statutory'),

    # ── Payroll batch lifecycle ──────────────────────────────────────────────
    path('direct/payroll/', pr.capp_dir_payroll, name='capp_dir_payroll'),
    path('direct/payroll/<int:pk>/', pr.capp_dir_payroll_detail, name='capp_dir_payroll_detail'),
    path('direct/payroll/<int:pk>/process/', pr.capp_dir_payroll_process, name='capp_dir_payroll_process'),
    path('direct/payroll/<int:pk>/reopen/', pr.capp_dir_payroll_reopen, name='capp_dir_payroll_reopen'),
    path('direct/payroll/<int:pk>/finalize/', pr.capp_dir_payroll_finalize, name='capp_dir_payroll_finalize'),
    path('direct/payroll/<int:pk>/paid/', pr.capp_dir_payroll_paid, name='capp_dir_payroll_paid'),
    path('direct/payroll/<int:pk>/delete/', pr.capp_dir_payroll_delete, name='capp_dir_payroll_delete'),

    # ── Challans (EPF, ESI, LWF, PT) ─────────────────────────────────────────
    path('direct/challans/', ch.capp_dir_challans, name='capp_dir_challans'),
    path('direct/challans/ecr/create/', ch.capp_dir_ecr_create, name='capp_dir_ecr_create'),
    path('direct/challans/ecr/<int:year>/<int:month>/text/', ch.capp_dir_ecr_text, name='capp_dir_ecr_text'),
    path('direct/challans/epf/<int:year>/<int:month>/', ch.capp_dir_epf_challan, name='capp_dir_epf_challan'),
    path('direct/challans/esi/<int:year>/<int:month>/', ch.capp_dir_esi_challan, name='capp_dir_esi_challan'),
    path('direct/challans/esi/<int:year>/<int:month>/upload/', ch.capp_dir_esi_upload, name='capp_dir_esi_upload'),
    path('direct/challans/lwf/create/', ch.capp_dir_lwf_create, name='capp_dir_lwf_create'),
    path('direct/challans/lwf/<int:lwf_id>/', ch.capp_dir_lwf_challan, name='capp_dir_lwf_challan'),
    path('direct/challans/pt/<int:year>/<int:month>/', ch.capp_dir_pt_schedule, name='capp_dir_pt_schedule'),

    # ── Bonus ────────────────────────────────────────────────────────────────
    path('direct/bonus/', bn.capp_dir_bonus, name='capp_dir_bonus'),
    path('direct/bonus/add/', bn.capp_dir_bonus_add, name='capp_dir_bonus_add'),
    path('direct/bonus/<int:pk>/edit/', bn.capp_dir_bonus_edit, name='capp_dir_bonus_edit'),
    path('direct/bonus/<int:pk>/pay/', bn.capp_dir_bonus_pay, name='capp_dir_bonus_pay'),
    path('direct/bonus/<int:pk>/delete/', bn.capp_dir_bonus_delete, name='capp_dir_bonus_delete'),
    path('direct/bonus/register/<int:year>/<int:month>/', bn.capp_dir_bonus_register, name='capp_dir_bonus_register'),
    path('direct/bonus/set-off/', bn.capp_dir_bonus_so, name='capp_dir_bonus_so'),
    path('direct/bonus/set-off/add/', bn.capp_dir_bonus_so_add, name='capp_dir_bonus_so_add'),
    path('direct/bonus/set-off/<int:pk>/edit/', bn.capp_dir_bonus_so_edit, name='capp_dir_bonus_so_edit'),
    path('direct/bonus/set-off/<int:pk>/delete/', bn.capp_dir_bonus_so_delete, name='capp_dir_bonus_so_delete'),
    path('direct/bonus/set-off/<int:pk>/pdf/', bn.capp_dir_bonus_so_pdf, name='capp_dir_bonus_so_pdf'),

    # ── Full & final / relieving ─────────────────────────────────────────────
    path('direct/fnf/', fnf.capp_dir_fnf, name='capp_dir_fnf'),
    path('direct/fnf/relieve/', fnf.capp_dir_relieve, name='capp_dir_relieve'),
    path('direct/fnf/reinstate/<int:eid>/', fnf.capp_dir_reinstate, name='capp_dir_reinstate'),
    path('direct/fnf/add/', fnf.capp_dir_fnf_add, name='capp_dir_fnf_add'),
    path('direct/fnf/<int:pk>/', fnf.capp_dir_fnf_view, name='capp_dir_fnf_view'),
    path('direct/fnf/<int:pk>/edit/', fnf.capp_dir_fnf_edit, name='capp_dir_fnf_edit'),
    path('direct/fnf/<int:pk>/recompute/', fnf.capp_dir_fnf_recompute, name='capp_dir_fnf_recompute'),
    path('direct/fnf/<int:pk>/delete/', fnf.capp_dir_fnf_delete, name='capp_dir_fnf_delete'),
    path('direct/fnf/<int:pk>/finalize/', fnf.capp_dir_fnf_finalize, name='capp_dir_fnf_finalize'),
    path('direct/fnf/<int:pk>/paid/', fnf.capp_dir_fnf_paid, name='capp_dir_fnf_paid'),
    path('direct/fnf/<int:pk>/pdf/', fnf.capp_dir_fnf_pdf, name='capp_dir_fnf_pdf'),
    path('direct/fnf/<int:pk>/cert/<str:cert_type>/', fnf.capp_dir_fnf_cert, name='capp_dir_fnf_cert'),

    # ── Nominations ──────────────────────────────────────────────────────────
    path('direct/nominations/', nm.capp_dir_nominations, name='capp_dir_nominations'),
    path('direct/nominations/<str:key>/', nm.capp_dir_nom_list, name='capp_dir_nom_list'),
    path('direct/nominations/<str:key>/add/', nm.capp_dir_nom_add, name='capp_dir_nom_add'),
    path('direct/nominations/<str:key>/download/', nm.capp_dir_nom_download, name='capp_dir_nom_download'),
    path('direct/nominations/<str:key>/<int:pk>/edit/', nm.capp_dir_nom_edit, name='capp_dir_nom_edit'),
    path('direct/nominations/<str:key>/<int:pk>/delete/', nm.capp_dir_nom_delete, name='capp_dir_nom_delete'),
    path('direct/nominations/<str:key>/<int:pk>/remove/', nm.capp_dir_nom_remove, name='capp_dir_nom_remove'),

    # ── Statutory registers ──────────────────────────────────────────────────
    path('direct/registers/', rg.capp_dir_registers, name='capp_dir_registers'),
    path('direct/registers/<str:key>/', rg.capp_dir_reg_list, name='capp_dir_reg_list'),
    path('direct/registers/<str:key>/add/', rg.capp_dir_reg_add, name='capp_dir_reg_add'),
    path('direct/registers/<str:key>/<int:pk>/delete/', rg.capp_dir_reg_delete, name='capp_dir_reg_delete'),
    path('direct/registers/<str:key>/download/<int:year>/<int:month>/', rg.capp_dir_reg_download,
         name='capp_dir_reg_download'),

    # ── Returns ──────────────────────────────────────────────────────────────
    path('direct/returns/', rt.capp_dir_returns, name='capp_dir_returns'),
    path('direct/returns/<str:key>/', rt.capp_dir_ret_list, name='capp_dir_ret_list'),
    path('direct/returns/<str:key>/generate/', rt.capp_dir_ret_generate, name='capp_dir_ret_generate'),
    path('direct/returns/<str:key>/<int:pk>/edit/', rt.capp_dir_ret_edit, name='capp_dir_ret_edit'),
    path('direct/returns/<str:key>/<int:pk>/recompute/', rt.capp_dir_ret_recompute, name='capp_dir_ret_recompute'),
    path('direct/returns/<str:key>/<int:pk>/delete/', rt.capp_dir_ret_delete, name='capp_dir_ret_delete'),
    path('direct/returns/<str:key>/<int:pk>/download/', rt.capp_dir_ret_download, name='capp_dir_ret_download'),

    # ── Direct reports ───────────────────────────────────────────────────────
    path('direct/reports/', rp.capp_dir_reports, name='capp_dir_reports'),
    path('direct/reports/form24q/<str:financial_year>/', rp.capp_dir_form24q, name='capp_dir_form24q'),
    path('direct/reports/<int:year>/<int:month>/<str:kind>/', rp.capp_dir_report, name='capp_dir_report'),

    # ── Contract labour ──────────────────────────────────────────────────────
    path('direct/contract-labour/', cl.capp_dir_cl, name='capp_dir_cl'),
    path('direct/contract-labour/registrations/add/', cl.capp_dir_cl_reg_add, name='capp_dir_cl_reg_add'),
    path('direct/contract-labour/registrations/<int:pk>/edit/', cl.capp_dir_cl_reg_edit, name='capp_dir_cl_reg_edit'),
    path('direct/contract-labour/registrations/<int:pk>/delete/', cl.capp_dir_cl_reg_delete,
         name='capp_dir_cl_reg_delete'),
    path('direct/contract-labour/registrations/<int:pk>/pdf/', cl.capp_dir_cl_reg_pdf, name='capp_dir_cl_reg_pdf'),
    path('direct/contract-labour/contractors/add/', cl.capp_dir_cl_con_add, name='capp_dir_cl_con_add'),
    path('direct/contract-labour/contractors/<int:cid>/edit/', cl.capp_dir_cl_con_edit, name='capp_dir_cl_con_edit'),
    path('direct/contract-labour/contractors/<int:cid>/delete/', cl.capp_dir_cl_con_delete,
         name='capp_dir_cl_con_delete'),
    path('direct/contract-labour/contractors/<int:cid>/list/<str:key>/', cl.capp_dir_cl_list, name='capp_dir_cl_list'),
    path('direct/contract-labour/contractors/<int:cid>/list/<str:key>/add/', cl.capp_dir_cl_add,
         name='capp_dir_cl_add'),
    path('direct/contract-labour/contractors/<int:cid>/list/<str:key>/pdf/', cl.capp_dir_cl_list_pdf,
         name='capp_dir_cl_list_pdf'),
    path('direct/contract-labour/contractors/<int:cid>/list/<str:key>/<int:pk>/delete/', cl.capp_dir_cl_delete,
         name='capp_dir_cl_delete'),
    path('direct/contract-labour/contractors/<int:cid>/list/<str:key>/<int:pk>/pdf/', cl.capp_dir_cl_pdf,
         name='capp_dir_cl_pdf'),
    path('direct/contract-labour/contractors/<int:cid>/workers/<int:pk>/end/', cl.capp_dir_cl_worker_end,
         name='capp_dir_cl_worker_end'),
    path('direct/contract-labour/contractors/<int:cid>/returns/', cl.capp_dir_cl_ret, name='capp_dir_cl_ret'),
    path('direct/contract-labour/contractors/<int:cid>/returns/add/', cl.capp_dir_cl_ret_add,
         name='capp_dir_cl_ret_add'),
    path('direct/contract-labour/contractors/<int:cid>/returns/<int:pk>/edit/', cl.capp_dir_cl_ret_edit,
         name='capp_dir_cl_ret_edit'),
    path('direct/contract-labour/contractors/<int:cid>/returns/<int:pk>/recompute/', cl.capp_dir_cl_ret_recompute,
         name='capp_dir_cl_ret_recompute'),
    path('direct/contract-labour/contractors/<int:cid>/returns/<int:pk>/delete/', cl.capp_dir_cl_ret_delete,
         name='capp_dir_cl_ret_delete'),
    path('direct/contract-labour/contractors/<int:cid>/returns/<int:pk>/pdf/', cl.capp_dir_cl_ret_pdf,
         name='capp_dir_cl_ret_pdf'),

    # ── Factories (Factories Act) ────────────────────────────────────────────
    path('direct/factories/', fa.capp_dir_factories, name='capp_dir_factories'),
    path('direct/factories/add/', fa.capp_dir_factory_add, name='capp_dir_factory_add'),
    path('direct/factories/<int:fid>/edit/', fa.capp_dir_factory_edit, name='capp_dir_factory_edit'),
    path('direct/factories/<int:fid>/certificate/', fa.capp_dir_factory_cert, name='capp_dir_factory_cert'),
    path('direct/factories/<int:fid>/list/<str:key>/', fa.capp_dir_fac_list, name='capp_dir_fac_list'),
    path('direct/factories/<int:fid>/list/<str:key>/add/', fa.capp_dir_fac_add, name='capp_dir_fac_add'),
    path('direct/factories/<int:fid>/list/<str:key>/download/', fa.capp_dir_fac_download,
         name='capp_dir_fac_download'),
    path('direct/factories/<int:fid>/list/<str:key>/<int:pk>/delete/', fa.capp_dir_fac_delete,
         name='capp_dir_fac_delete'),
    path('direct/factories/<int:fid>/annual-returns/', fa.capp_dir_fac_ar, name='capp_dir_fac_ar'),
    path('direct/factories/<int:fid>/annual-returns/add/', fa.capp_dir_fac_ar_add, name='capp_dir_fac_ar_add'),
    path('direct/factories/<int:fid>/annual-returns/<int:pk>/edit/', fa.capp_dir_fac_ar_edit,
         name='capp_dir_fac_ar_edit'),
    path('direct/factories/<int:fid>/annual-returns/<int:pk>/delete/', fa.capp_dir_fac_ar_delete,
         name='capp_dir_fac_ar_delete'),
    path('direct/factories/<int:fid>/annual-returns/<int:pk>/download/', fa.capp_dir_fac_ar_download,
         name='capp_dir_fac_ar_download'),
]
