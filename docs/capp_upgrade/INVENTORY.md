# INVENTORY — reusable Aapp code (checkpoint C1)
Read-only study of `Aapp/app/*` against the plan. Written by AI-1 to unblock AI-2 and AI-3. Branch state: `capp_upgrades`.
"Pure" = takes model objects, no `request`. "Bound" = reads `request`/session or returns a response.

## Risks found (read these first)
| ID | Finding | Effect on the plan |
|---|---|---|
| **R1** | **Nothing in Aapp ever sets `salary_processing.status = 'PAID'`.** Statuses actually used: `DRAFT → PROCESSED → APPROVED`. Guards in `process_salary_batch`, `delete_salary_batch`, `edit_salary_slip` test only `== 'APPROVED'`. | (a) A PAID status written by Capp would unlock edit/delete/reprocess in Aapp. **Never write PAID**; track payment in a Capp table. (b) "Finalized" = `APPROVED`. (c) The mode-change guard must not wait for PAID: AI-1 fixed it to block only `DRAFT`/`PROCESSED`. |
| **R2** | `process_salary_batch` deletes **all** slips of the batch and rebuilds them. Manual slip edits (`edit_salary_slip`: bonus, fines, ad-hoc deductions) are lost on reprocess. | Capp reprocess screen must warn and list slips with manual edits before running. |
| **R3** | Batch lifecycle (`create/process/approve/delete`) is Bound and uses `_get_selected_company(request)` from the session. | Extract pure services (rule in master plan section 3) with golden tests. |
| **R4** | **PARTLY DONE (ESI challan, ESI upload, ECR text, EPF challan):** extracted to `Aapp/app/services/statutory_files.py`; Aapp views call it; Capp serves the same files to DIRECT companies (`Capp/entry/statutory_downloads.py`). Golden tests in `Capp/tests_statutory_files.py`. A Direct company creates the month's ECR record from payroll with Aapp's own `_compute_epf_ecr_totals` (`capp_ent_ecr_create`). Entering the challan number, date and TRRN after paying belongs to AI-2's challan payment register. LWF, PoW, and the registers still wait for register verification. Original finding: | Challan and return generators are Bound views keyed by **record ids** (`ecr_id`, `lwf_id`, `return_id`, `factory_id`...) that associates create in Aapp. ESI generators are keyed by month/year. | DIRECT companies need Capp screens that create those records, or the generators need a month/year entry point. Decide per generator at C1. |
| **R5** | `StatutoryReturnTracker` (Aapp) already is the compliance calendar with filing status, due date, acknowledgement number. Capp has a read-only view. | AI-2 D5 reuses it (write access). Do not build a second calendar. |
| **R6** | `FnFSettlement` (model + create/view/finalize/download) already exists. | AI-2 D6 wraps it. |
| **R7** | Capp invoicing (`Capp/invoicing.py`) accepts slips of any batch status. | Open question for the owner: invoices only from `APPROVED` batches? |

## 1. Payroll batch — `Aapp/app/salary_processing.py` (AI-2)
| Function | Pure? | Plan |
|---|---|---|
| `calculate_employee_salary(employee_obj, desig, month, year, company=None)` | **pure** | Call directly. |
| `_calculate_pf/_esi/_labour_welfare/_pt/_overtime`, `_get_attendance_summary`, `_get_working_days` | pure (private) | Do not call; they are inside the calculator. |
| `create_salary_batch(request)` | Bound | Extract `create_batch(company, month, year, user)`; original view calls it. |
| `process_salary_batch(request, batch_id)` | Bound (atomic; delete+rebuild slips) | Extract `process_batch(company, batch, user)` returning counts and error rows. Golden test: identical slips and totals. |
| `approve_salary_batch(request, batch_id)` | Bound; only `PROCESSED → APPROVED` | Extract `approve_batch(batch, user)`. |
| `delete_salary_batch(request, batch_id)` | Bound; blocks APPROVED | Extract `delete_batch(batch)`. |
| `edit_salary_slip` | Bound | Not needed for DIRECT v1. |
| `export_salary_register`, `export_bank_advice` | Bound | Reuse output via wrapper if wanted; Capp already has its own bank file (`Capp/bank_export.py`). |
| `pf_report`, `esi_report`, `wages_register_report_pdf`, `wages_slip_bulk_pdf`, `grand_total_report_pdf`, `form_x_wages_register_report_pdf` | Bound | AI-3 E4 wraps through the pure PDF builders below. |

## 2. Salary PDFs — `Aapp/app/salary_pdf.py`, `pdf_views.py` (AI-3)
| Function | Pure? | Plan |
|---|---|---|
| `salary_slip_pdf(rec)` | **pure** → bytes | Call directly. Capp already does for single slips. |
| `salary_sheet_pdf(company, month, year)` | **pure** | Call directly. |
| `salary_abstract_pdf(company, month, year)` | **pure** | Call directly. |
| `download_all_slips(request, month, year)`, `email_all_slips`, `email_salary_slip` | Bound | Bulk zip and email go through `BatchJob` (`batch_job_views.py`: status page, JSON, download). Reuse the job, wrap in Capp views. |
| `send_payslip_email(rec)`, `send_bulk_payslip_emails(company, month, year)` | **pure** | Reuse for email (optional). |
| `download_company_profile`, `download_letterhead_doc` | Bound | Already used by Capp. |

## 3. Statutory files (AI-3 downloads; AI-2 registers)
| Generator | Entry | Pure helper available | Note |
|---|---|---|---|
| `ecr_generator.py` | `download_ecr_text(request, ecr_id)`, `download_epf_challan(request, ecr_id)` | `_member_lines(company, month, year)`, `ecr_member_figures(...)` | Needs an ECR **record**. |
| `esi_generator.py` | `download_esi_monthly_challan(request, month, year)`, `download_esi_monthly_upload(...)` | `_esi_slips(company, month, year)`, `_ceil_rupee` | Month/year keyed. ESIC rounds up here only. Fail-closed message when no ESI data. |
| `lwf_generator.py` | `download_lwf_challan(request, lwf_id)` | none | Record keyed. |
| `pow_generator.py` | `download_pow_return(request, return_id)` | none | Record keyed. |
| `phase2_generator.py` | min wages return, bonus return, set on/off, fines/deductions/OT/bonus registers | `_period_picker` | Mixed: records and month/year. |
| `phase3_generator.py` | factory certificate, annual return, registers, leave wages | none | Factory-act; gate by `get_company_gates`. |
| `phase4_generator.py` | contract labour registration, cards, returns | none | Contractor records. |
| `phase5_generator.py` | gratuity/EPF/ESI nomination registers, notices, Form 24Q | none | Mixed. |
Gating: `statutory_gates.get_company_gates(company)` → dict with `epf`, `esi`, `labour`, shop-act flags (+ `lwf_allowed`, `labour_required`, `shop_act_required`). Every download wrapper must call it first (fail-closed).
**Decision for C1 review:** v1 covers ECR, ESI, LWF, PT and the four month/year registers. Other generators are phase 2.

## 4. Attendance — `Aapp/app/attandance.py` (AI-3)
Models `attendance`, `MinimumWagesOvertimeRegister`; forms `AttendanceForm`. Views (Bound, session company): `list_attendance`, `add_attendance`, `update_attendance`, `bulk_attendance`, `delete_attendance`, `download_attendance_template`, `bulk_excel_upload_Attandance`, overtime register CRUD.
Plan: write through the **models and forms**, not the views. Reuse `bulk_excel_upload_Attandance` parsing rules for the ATT import. The month grid (E2) saves rows with `attendance` objects exactly as the add/bulk views do. Confirm the unique key per employee/day at C1.

## 5. Loans and advances — `Aapp/app/loans_advances.py` (AI-3)
Models `Loan`, `Advance` (base `LoanAdvanceBase`), forms `LoanForm`, `AdvanceForm`. Pure helpers: `get_total_loan_deduction_for_month(employee_obj, month, year)`, `get_total_advance_deduction_for_month(...)`, `mark_completed_if_schedule_ended(month, year)`. PDF: `loan_schedule_pdf.py`.
Plan: Capp create/alter views reuse the forms and save the same models; schedule generation stays inside the model/base class. Golden test: same inputs, same schedule.
Note: Capp billing deductions (`EmployeeDeduction`) are a separate feature; do not merge.

## 6. Compliance and exit (AI-2)
| Item | Plan |
|---|---|
| `StatutoryReturnTracker` + `compliance_dashboard`, `list_compliance_items`, `add_compliance_item`, `alter_compliance_item`, `mark_compliance_filed`, `seed_compliance_calendar`, `seed_pt_compliance_item(company, state, year)` (pure) | D5: write access for DIRECT owners over the same model. |
| `FnFSettlement`, `create_fnf_settlement`, `finalize_fnf_settlement`, `download_fnf_settlement`, `download_fnf_certificate`, `fnf_pdf.py` | D6 wrapper (stretch). |
| `statutory/` (`common.py`, `wages_act.py`, `factory_act.py`, `shop_act.py`) | Read for rules; not called directly. |

## 7. Approvals requested at C1 (owner)
1. R1: confirm "finalized = `APPROVED`" and payment tracked only in a Capp table.
2. R4: v1 generator list in section 3.
3. R7: invoices only from `APPROVED` batches? (AI-1 recommends yes.)
4. Extraction permission: new files under `Aapp/app/services/` plus a one-line call from each original view, each with a golden test.

## Added during AI-3 work
| ID | Finding | Effect |
|---|---|---|
| **R8** | **RESOLVED (verified from the repo, latest main):** `Aapp.app.batch_job.BatchJob` is the only Aapp/Sapp model with no migration. Fixed: registered in `Aapp/models.py` and migration `Aapp/migrations/0002_batchjob.py`. Guard test `MigrationCoverage` fails if any model lacks a migration. Original finding: `BatchJob` is not imported at startup, so Django does not register it. `makemigrations` therefore does not see it. In a fresh database its table can be missing (a test database lacked `Aapp_batchjob`). It only loads when Aapp URLs import `batch_job_views`. | Capp does **not** use `BatchJob`. Instant all-slips PDF is capped at 150 slips (copper limit). A background bulk file waits until the owner confirms the production table exists. If it does not, Aapp's own bulk-slip feature is broken in fresh deployments. |

| **R9** | Aapp attendance is a **monthly summary row per employee** (`working_days`, `work_pay`, `holidays`, four leave types, `overtime_hours`, `ordinary_rate`). Paid days = `working_days + work_pay`. With no row, payroll assumes a full Mon-Sat month. | The plan's "employees × days with codes" grid was wrong. E2 is a monthly summary grid; the grid shows who has no entry. |
| **R10** | **FIXED + regression-tested (`Capp/tests_aapp_fixes.py`):** Aapp `create_loan` / `alter_loan` (and the advance twins) restrict the employee dropdown only on GET. A POST can name an employee of another company. | Security fix in Aapp pending owner approval. Capp scopes the list always. |
| **R11** | **DONE:** bank files and formats gated on Gold; loans and overtime gated. `FEATURE_MIN_PLAN` makes `bank_file` a Gold feature, `overtime`, `lwf`, `loans` Silver. Capp's bank payment page has no plan check. | Owner decides whether to gate it. Loans and overtime are gated in Capp. |
| **R14** | Owner assignment (`assign_company_owner`, alter-company owner box) referenced `owner_id`, `get_status_display` and suspension fields that `Capp.CompanyOwnerProfile` no longer has, so assigning an owner always failed. **Fixed:** `Sapp/app/owners.py` and the *Company Owners* screens. Also fixed: `alter_company` crashed on an invalid POST (owner variables only set on GET). | Owners can be created, edited, suspended and reset from Sapp. |
| **R12** | **RESOLVED:** OT column is hours (owner). Import ticks it by default and ignores it on plans without overtime. **Open money difference:** the owner's OT paysheet pays 40 hours (half of the 80 on the ATT sheet) at ₹150, where ₹150 = double of 18000/30/8. Aapp pays every OT hour at double the hourly rate from designation *basic* (15221 gives 126.84 an hour). So 80 hours imported = 80 x 126.84 = ₹10,147, and 40 hours = ₹5,073, against the owner's ₹6,000. The import preview shows this amount before confirming. Owner's ATT sheet: summary columns ATT, AB, H, TATT, OT; day cells blank in the sample; OT shows 80 but the OT bill used 40 hours. | Import uses ID, ATT/TATT, H. OT only on request. |
