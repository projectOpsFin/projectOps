{ # pyright: ignore[reportUnusedExpression]
    'name': 'DevProjectOps',
    'version': '19.0.1.0.3',
    'summary': 'Software development project operations platform',
    'description': """
        DevProjectOps is an Odoo-based project operations platform designed for
        software development companies and teams delivering software projects
        for clients. It supports project planning, coordination, delivery
        monitoring, team contributions, worklogs, expenses, approvals, project
        costs, operational client billing, payments, dashboards, and reporting.
        The platform is methodology-neutral and does not require Scrum or Agile.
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
        'views/home_views.xml',
        'views/menu_views.xml',
        'report/project_summary_report.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'projectops_core/static/src/js/remove_activity_clock.js',
            'projectops_core/static/src/js/role_company_label.js',
            'projectops_core/static/src/xml/role_company_label.xml',
            'projectops_core/static/src/js/assignment_end_date_field.js',
            'projectops_core/static/src/xml/form_status_indicator.xml',
            'projectops_core/static/src/scss/owner_dashboard.scss',
            'projectops_core/static/src/scss/pm_dashboard.scss',
            'projectops_core/static/src/scss/finance_dashboard.scss',
            'projectops_core/static/src/scss/member_dashboard.scss',
            'projectops_core/static/src/xml/projectops_home.xml',
            'projectops_core/static/src/xml/owner_dashboard.xml',
            'projectops_core/static/src/xml/pm_dashboard.xml',
            'projectops_core/static/src/xml/finance_dashboard.xml',
            'projectops_core/static/src/xml/member_dashboard.xml',
            'projectops_core/static/src/js/owner_dashboard.js',
            'projectops_core/static/src/js/pm_dashboard.js',
            'projectops_core/static/src/js/finance_dashboard.js',
            'projectops_core/static/src/js/member_dashboard.js',
            'projectops_core/static/src/js/projectops_home.js',
        ],
    },
    'installable': True,
    'application': True,
}
