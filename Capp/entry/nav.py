"""Navigation entries of the ENTRY track (frozen NAV schema, master plan section 5)."""
NAV = [
    {'id': 'dl-ch', 'label': 'Challans & Returns', 'css': 'statuary', 'url_name': 'capp_ent_dl_hub',
     'perm': 'challan.download'},
    {'id': 'ent-loan', 'label': 'Loans & Advances', 'css': 'employees', 'items': [
        {'label': 'Loans', 'url_name': 'capp_ent_loan_list', 'kwargs': {'kind': 'loans'},
         'perm': 'loans.view', 'feature': 'loans'},
        {'label': 'Advances', 'url_name': 'capp_ent_loan_list', 'kwargs': {'kind': 'advances'},
         'perm': 'loans.view', 'feature': 'loans'},
    ]},
    {'id': 'ent-att', 'label': 'Attendance Entry', 'css': 'attandance', 'items': [
        {'label': 'Monthly Entry', 'url_name': 'capp_ent_att_grid', 'perm': 'attendance.edit'},
        {'label': 'Import from Excel', 'url_name': 'capp_ent_att_import', 'perm': 'attendance.edit'},
    ]},
    {'id': 'ent-emp', 'label': 'Employee Entry', 'css': 'employees', 'items': [
        {'label': 'Add Employee', 'url_name': 'capp_ent_emp_add', 'perm': 'employees.add'},
        {'label': 'Relieved / Reactivate', 'url_name': 'capp_ent_emp_relieved', 'perm': 'employees.add'},
    ]},
    {'id': 'dl', 'label': 'Downloads', 'css': 'statuary', 'url_name': 'capp_ent_dl_hub',
     'perm': 'payroll.download'},
]
