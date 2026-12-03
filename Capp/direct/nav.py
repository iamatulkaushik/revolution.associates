"""Navigation entries for the Capp menu (frozen contract, see docs/capp_upgrade/00_MASTER_PLAN.md section 5).

Each item: {"label", "url_name", "perm", "modes"}; modes subset of {"DIRECT","ASSOCIATE"}.
All DIRECT-track entries are DIRECT-only. Permissions mirror the view decorators.

Nav placement keys (optional): 'section' (main/workflow/records/setup), 'order' (sort inside the section),
'step' (True = numbered step in the monthly workflow). The menu is ordered by them, not by file.
"""
D = ('DIRECT',)

NAV = [
    {'id': 'dir-pay', 'section': 'workflow', 'order': 40, 'step': True, 'label': 'Payroll Processing', 'css': 'statuary', 'modes': D, 'items': [
        {'label': 'Payroll Dashboard', 'url_name': 'capp_dir_dashboard', 'perm': 'employees.view', 'modes': D},
        {'label': 'Month-end Checklist', 'url_name': 'capp_dir_checklist', 'perm': 'payroll.process', 'modes': D},
        {'label': 'Payroll Batches', 'url_name': 'capp_dir_payroll', 'perm': 'payroll.process', 'modes': D},
        {'label': 'Bonus', 'url_name': 'capp_dir_bonus', 'perm': 'payroll.process', 'modes': D},
        {'label': 'Bonus Set-off', 'url_name': 'capp_dir_bonus_so', 'perm': 'payroll.process', 'modes': D},
        {'label': 'Full & Final', 'url_name': 'capp_dir_fnf', 'perm': 'employees.relieve', 'modes': D},
    ]},
    {'id': 'dir-chal', 'section': 'workflow', 'order': 50, 'step': True, 'label': 'Challans & Returns', 'css': 'statuary', 'modes': D, 'items': [
        {'label': 'Challans', 'url_name': 'capp_dir_challans', 'perm': 'challan.download', 'modes': D},
        {'label': 'Returns', 'url_name': 'capp_dir_returns', 'perm': 'payroll.process', 'modes': D},
        {'label': 'Payroll Reports', 'url_name': 'capp_dir_reports', 'perm': 'challan.download', 'modes': D},
    ]},
    {'id': 'dir-reg', 'section': 'workflow', 'order': 60, 'step': True, 'label': 'Registers & Nominations', 'css': 'statuary', 'modes': D, 'items': [
        {'label': 'Statutory Registers', 'url_name': 'capp_dir_registers', 'perm': 'payroll.process', 'modes': D},
        {'label': 'Nominations', 'url_name': 'capp_dir_nominations', 'perm': 'employees.view', 'modes': D},
    ]},
    {'id': 'dir-setup', 'section': 'setup', 'order': 20, 'label': 'Statutory Setup', 'css': 'employees', 'modes': D, 'items': [
        {'label': 'Registrations (EPF, ESI, LWF, PT)', 'url_name': 'capp_dir_statutory',
         'perm': 'statutory.edit', 'modes': D},
        {'label': 'Contract Labour', 'url_name': 'capp_dir_cl', 'perm': 'statutory.edit', 'modes': D},
        {'label': 'Factories', 'url_name': 'capp_dir_factories', 'perm': 'statutory.edit', 'modes': D},
    ]},
]
