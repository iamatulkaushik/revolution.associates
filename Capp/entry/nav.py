"""Navigation entries of the ENTRY track (frozen NAV schema, master plan section 5).
Nav placement keys (optional): 'section' (main/workflow/records/setup), 'order' (sort inside the section),
'step' (True = numbered step in the monthly workflow). The menu is ordered by them, not by file.
"""
NAV = [
    {'id': 'ent-loan', 'section': 'workflow', 'order': 30, 'step': True, 'label': 'Loans & Advances', 'css': 'employees', 'items': [
        {'label': 'Loans', 'url_name': 'capp_ent_loan_list', 'kwargs': {'kind': 'loans'},
         'perm': 'loans.view', 'feature': 'loans'},
        {'label': 'Advances', 'url_name': 'capp_ent_loan_list', 'kwargs': {'kind': 'advances'},
         'perm': 'loans.view', 'feature': 'loans'},
    ]},
    {'id': 'ent-att', 'section': 'workflow', 'order': 20, 'step': True, 'label': 'Attendance Entry', 'css': 'attandance', 'items': [
        {'label': 'Monthly Entry', 'url_name': 'capp_ent_att_grid', 'perm': 'attendance.edit'},
        {'label': 'Import Attendance', 'url_name': 'capp_ent_att_import', 'perm': 'attendance.edit'},
    ]},
    {'id': 'ent-emp', 'section': 'workflow', 'order': 10, 'step': True, 'label': 'Employee Entry', 'css': 'employees', 'items': [
        {'label': 'Add Employee', 'url_name': 'capp_ent_emp_add', 'perm': 'employees.add'},
        {'label': 'Relieved / Reactivate', 'url_name': 'capp_ent_emp_relieved', 'perm': 'employees.add'},
    ]},
    {'id': 'dl', 'section': 'workflow', 'order': 70, 'step': True, 'label': 'Downloads', 'css': 'statuary', 'url_name': 'capp_ent_dl_hub',
     'perm': 'payroll.download'},
]
