{ # pyright: ignore[reportUnusedExpression]
    'name': 'ProjectOps',
    'version': '19.0.1.0.2',
    'summary': 'Project management and business operations',
    'description': """
        ProjectOps provides integrated project delivery management,
        team assignments, worklog and expense approvals, project cost tracking,
        billing records, and project reporting for Keradion Technology.
    """,
    'category': 'Project',
    'author': 'Keradion Technology',
    'license': 'LGPL-3',
    'depends': [
        'base',
        'mail',
        'project',
        'hr_hourly_cost',
        'hr_timesheet',
        'hr_expense',
    ],
    'data': [
        'security/projectops_security.xml',
        'security/ir.model.access.csv',
        'wizard/expense_review_wizard_views.xml',
        'wizard/worklog_review_wizard_view.xml',
        'views/worklog_views.xml',
        'views/expense_views.xml',
        'views/project_project_views.xml',
        'views/customer_views.xml',
        'views/invoice_views.xml',
        'views/payment_views.xml',
        'views/reporting_views.xml',
        'views/menu_views.xml',
        'report/project_summary_report.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'projectops_core/static/src/js/assignment_end_date_field.js',
        ],
    },
    'installable': True,
    'application': True,
}
