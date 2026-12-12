# -*- coding: utf-8 -*-

from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests.common import TransactionCase


class TestStep7ReportingAndHealth(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.customer = cls.env['res.partner'].create({
            'name': 'Step 7 Customer',
            'is_projectops_customer': True,
        })
        cls.user_ops = cls.env['res.users'].create({
            'name': 'Step7 Ops',
            'login': 'step7_ops',
            'email': 'step7_ops@example.com',
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_manager').id])],
        })
        cls.user_finance = cls.env['res.users'].create({
            'name': 'Step7 Finance',
            'login': 'step7_finance',
            'email': 'step7_finance@example.com',
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_finance').id])],
        })
        cls.user_pm = cls.env['res.users'].create({
            'name': 'Step7 PM',
            'login': 'step7_pm',
            'email': 'step7_pm@example.com',
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_project_manager').id])],
        })
        cls.user_member = cls.env['res.users'].create({
            'name': 'Step7 Member',
            'login': 'step7_member',
            'email': 'step7_member@example.com',
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_team_member').id])],
        })
        cls.employee_member = cls.env['hr.employee'].create({
            'name': 'Step7 Member Employee',
            'user_id': cls.user_member.id,
            'hourly_cost': 50.0,
        })
        cls.expense_product = cls.env['product.product'].create({
            'name': 'Step7 Travel Expense',
            'can_be_expensed': True,
            'standard_price': 100.0,
        })

    def _create_project(self, code, name, state='in_progress', contract_value=10000.0, cost_budget=1000.0):
        project = self.env['project.project'].with_user(self.user_pm).create({
            'project_code': code,
            'name': name,
            'customer_id': self.customer.id,
            'owner_user_id': self.user_pm.id,
            'contract_value': contract_value,
            'cost_budget': cost_budget,
        })
        if state == 'in_progress':
            project.action_activate()
        elif state == 'completed':
            project.action_activate()
            project.action_complete()
        return project

    def _add_approved_worklog(self, project, hours):
        worklog = self.env['account.analytic.line'].with_user(self.user_member).create({
            'name': 'Step 7 approved work',
            'project_id': project.id,
            'user_id': self.user_member.id,
            'employee_id': self.employee_member.id,
            'unit_amount': hours,
            'date': fields.Date.today(),
        })
        worklog.action_submit()
        worklog.with_user(self.user_pm).action_approve()
        return worklog

    def _add_approved_expense(self, project, amount):
        expense = self.env['hr.expense'].with_user(self.user_member).create({
            'name': 'Step 7 approved expense',
            'project_id': project.id,
            'employee_id': self.employee_member.id,
            'product_id': self.expense_product.id,
            'total_amount': amount,
            'total_amount_currency': amount,
            'date': fields.Date.today(),
            'receipt_file': b'receipt-bytes',
            'receipt_filename': 'receipt.pdf',
        })
        expense.action_submit()
        expense.with_user(self.user_pm).action_approve()
        return expense

    def test_health_grey_draft_and_completed(self):
        draft_proj = self._create_project('PRJ-H-GREY1', 'Draft Project', state='draft')
        self.assertEqual(draft_proj.project_health, 'grey')
        self.assertIn('Draft', draft_proj.health_reason)

        done_proj = self._create_project('PRJ-H-GREY2', 'Completed Project', state='completed')
        self.assertEqual(done_proj.project_health, 'grey')
        self.assertIn('Completed', done_proj.health_reason)

    def test_health_green_amber_red_transitions_and_advisory(self):
        project = self._create_project('PRJ-H-FLOW', 'Health Flow Project', state='in_progress', cost_budget=1000.0)
        self.env['projectops.assignment'].with_user(self.user_pm).create({
            'project_id': project.id,
            'user_id': self.user_member.id,
            'project_role': 'member',
        })
        self.assertEqual(project.project_health, 'green')
        self.assertIn('normal thresholds', project.health_reason)

        # 1 overdue task -> Amber
        yesterday = fields.Date.today() - timedelta(days=1)
        self.env['project.task'].with_user(self.user_pm).create({
            'name': 'Overdue Task 1',
            'project_id': project.id,
            'assignee_user_id': self.user_member.id,
            'deadline': yesterday,
        })
        self.assertEqual(project.project_health, 'amber')
        self.assertIn('1 overdue task', project.health_reason)

        # 3 overdue tasks -> Red (and remains advisory: project stays in_progress and budget unchanged)
        for idx in range(2, 4):
            self.env['project.task'].with_user(self.user_pm).create({
                'name': f'Overdue Task {idx}',
                'project_id': project.id,
                'assignee_user_id': self.user_member.id,
                'deadline': yesterday,
            })
        self.assertEqual(project.project_health, 'red')
        self.assertIn('3 overdue tasks', project.health_reason)
        self.assertEqual(project.state, 'in_progress')
        self.assertEqual(project.cost_budget, 1000.0)

    def test_health_budget_and_billing_triggers_and_search(self):
        # Unconfigured budget -> Amber
        zero_budget_proj = self._create_project('PRJ-H-ZERO', 'Zero Budget Project', cost_budget=0.0)
        self.assertEqual(zero_budget_proj.project_health, 'amber')
        self.assertIn('not configured', zero_budget_proj.health_reason)

        # Budget >= 80% -> Amber, then > 100% -> Red
        budget_proj = self._create_project('PRJ-H-BUD', 'Budget Health Project', cost_budget=1000.0)
        self.env['projectops.assignment'].with_user(self.user_pm).create({
            'project_id': budget_proj.id,
            'user_id': self.user_member.id,
            'project_role': 'member',
        })
        self._add_approved_worklog(budget_proj, 16.0)  # 16 * 50 = 800 (80%)
        self.assertEqual(budget_proj.project_health, 'amber')
        self.assertIn('80.00%', budget_proj.health_reason)

        self._add_approved_expense(budget_proj, 250.0)  # total = 1050 (105%)
        self.assertEqual(budget_proj.project_health, 'red')
        self.assertIn('Over cost budget', budget_proj.health_reason)

        # Overdue invoice -> Red
        inv_proj = self._create_project('PRJ-H-INV', 'Billing Health Project', cost_budget=1000.0)
        inv = self.env['projectops.invoice'].with_user(self.user_finance).create({
            'invoice_number': 'INV-STEP7-001',
            'project_id': inv_proj.id,
            'issue_date': fields.Date.today() - timedelta(days=20),
            'due_date': fields.Date.today() - timedelta(days=5),
            'amount': 2000.0,
        })
        inv.action_issue()
        self.assertEqual(inv_proj.project_health, 'red')
        self.assertIn('overdue invoice', inv_proj.health_reason)

        # Search by project_health
        red_projects = self.env['project.project'].with_user(self.user_pm).search([('project_health', '=', 'red')])
        self.assertIn(budget_proj, red_projects)
        self.assertIn(inv_proj, red_projects)
        self.assertNotIn(zero_budget_proj, red_projects)

    def test_health_reason_hides_commercial_details_from_team_member(self):
        project = self._create_project('PRJ-H-PRIV', 'Privacy Project', cost_budget=1000.0)
        self.env['projectops.assignment'].with_user(self.user_pm).create({
            'project_id': project.id,
            'user_id': self.user_member.id,
            'project_role': 'member',
        })
        self._add_approved_worklog(project, 22.0)  # 1100 > 1000 -> Red due to budget

        member_view = project.with_user(self.user_member)
        self.assertEqual(member_view.project_health, 'red')
        self.assertNotIn('budget', member_view.health_reason.lower())
        self.assertNotIn('110', member_view.health_reason)
        self.assertIn('restricted', member_view.health_reason.lower())

    def test_dashboard_metrics_match_hand_calculations_and_respect_br12(self):
        p1 = self._create_project('PRJ-D-01', 'Dashboard P1', contract_value=10000.0, cost_budget=2000.0)
        p2 = self._create_project('PRJ-D-02', 'Dashboard P2', state='draft', contract_value=5000.0, cost_budget=1000.0)
        self.env['projectops.assignment'].with_user(self.user_pm).create({
            'project_id': p1.id,
            'user_id': self.user_member.id,
            'project_role': 'member',
        })

        # 2 tasks: 1 done, 1 in progress -> 50%
        t1 = self.env['project.task'].with_user(self.user_pm).create({
            'name': 'Task 1',
            'project_id': p1.id,
            'assignee_user_id': self.user_member.id,
        })
        t1.action_mark_done()
        self.env['project.task'].with_user(self.user_pm).create({
            'name': 'Task 2',
            'project_id': p1.id,
            'assignee_user_id': self.user_member.id,
        })

        # Approved worklog: 10h * 50 = 500; Approved expense: 300 -> Total cost = 800
        self._add_approved_worklog(p1, 10.0)
        self._add_approved_expense(p1, 300.0)

        # Invoice 4000, payment 1500 -> balance 2500
        inv = self.env['projectops.invoice'].with_user(self.user_finance).create({
            'invoice_number': 'INV-STEP7-002',
            'project_id': p1.id,
            'issue_date': fields.Date.today(),
            'due_date': fields.Date.today() + timedelta(days=30),
            'amount': 4000.0,
        })
        inv.action_issue()
        self.env['projectops.payment'].with_user(self.user_finance).create({
            'invoice_id': inv.id,
            'payment_date': fields.Date.today(),
            'amount': 1500.0,
        })

        pm_data = p1.with_user(self.user_pm).get_project_dashboard_data()
        self.assertEqual(pm_data['progress'], 50.0)
        self.assertEqual(pm_data['task_count'], 2)
        self.assertEqual(pm_data['completed_task_count'], 1)
        self.assertEqual(pm_data['approved_hours'], 10.0)
        self.assertEqual(pm_data['recorded_labour_cost'], 500.0)
        self.assertEqual(pm_data['recorded_expense_cost'], 300.0)
        self.assertEqual(pm_data['recorded_project_cost'], 800.0)
        self.assertEqual(pm_data['remaining_budget'], 1200.0)
        self.assertEqual(pm_data['budget_utilization'], 40.0)
        self.assertEqual(pm_data['estimated_contribution'], 9200.0)
        self.assertEqual(pm_data['total_billed_amount'], 4000.0)
        self.assertEqual(pm_data['total_paid_amount'], 1500.0)
        self.assertEqual(pm_data['outstanding_billing_balance'], 2500.0)
        self.assertEqual(pm_data['project_health'], 'green')

        # Portfolio aggregation for PM
        portfolio = self.env['project.project'].with_user(self.user_pm).get_portfolio_dashboard_data(
            [('id', 'in', [p1.id, p2.id])]
        )
        self.assertEqual(portfolio['total_projects'], 2)
        self.assertEqual(portfolio['by_state']['in_progress'], 1)
        self.assertEqual(portfolio['by_state']['draft'], 1)
        self.assertEqual(portfolio['by_health']['green'], 1)
        self.assertEqual(portfolio['by_health']['grey'], 1)
        self.assertEqual(portfolio['total_contract_value'], 15000.0)
        self.assertEqual(portfolio['total_cost_budget'], 3000.0)
        self.assertEqual(portfolio['total_recorded_project_cost'], 800.0)
        self.assertEqual(portfolio['total_estimated_contribution'], 14200.0)
        self.assertEqual(portfolio['total_outstanding_balance'], 2500.0)

        # Team member sees only assigned project and NO commercial keys (BR-12)
        member_data = p1.with_user(self.user_member).get_project_dashboard_data()
        self.assertEqual(member_data['progress'], 50.0)
        for forbidden_key in (
            'contract_value',
            'cost_budget',
            'recorded_labour_cost',
            'recorded_expense_cost',
            'recorded_project_cost',
            'budget_utilization',
            'estimated_contribution',
            'total_billed_amount',
            'outstanding_billing_balance',
        ):
            self.assertNotIn(forbidden_key, member_data)

        member_portfolio = self.env['project.project'].with_user(self.user_member).get_portfolio_dashboard_data(
            [('id', 'in', [p1.id, p2.id])]
        )
        self.assertEqual(member_portfolio['total_projects'], 1)
        self.assertNotIn('total_contract_value', member_portfolio)
        self.assertNotIn('total_recorded_project_cost', member_portfolio)

    def test_printable_project_summary_report_access_and_rendering(self):
        project = self._create_project('PRJ-RPT-01', 'Report Project', contract_value=8000.0, cost_budget=2000.0)
        self.env['projectops.assignment'].with_user(self.user_pm).create({
            'project_id': project.id,
            'user_id': self.user_member.id,
            'project_role': 'member',
        })
        self._add_approved_worklog(project, 4.0)  # 200.0

        report_action = self.env.ref('projectops_core.action_report_project_summary')

        # PM and Finance can render QWeb HTML summary report
        html_pm, _ = report_action.with_user(self.user_pm)._render_qweb_html(
            'projectops_core.report_project_summary', [project.id]
        )
        html_text = html_pm.decode('utf-8')
        self.assertIn('PRJ-RPT-01', html_text)
        self.assertIn('Report Project', html_text)
        self.assertIn('200.0', html_text)

        html_fin, _ = report_action.with_user(self.user_finance)._render_qweb_html(
            'projectops_core.report_project_summary', [project.id]
        )
        self.assertIn('PRJ-RPT-01', html_fin.decode('utf-8'))

        # Team Member must be blocked from rendering the commercial summary report
        with self.assertRaises(AccessError):
            self.env['report.projectops_core.report_project_summary'].with_user(self.user_member)._get_report_values(
                [project.id]
            )

    def test_owner_dashboard_data_and_home_action_security(self):
        project = self._create_project('PRJ-OWN-01', 'Owner Dash Project', contract_value=12000.0, cost_budget=3000.0)
        today = fields.Date.context_today(self)
        self.env['project.task'].with_user(self.user_pm).create({
            'name': 'Overdue Owner Task',
            'project_id': project.id,
            'deadline': today - timedelta(days=2),
            'status': 'in_progress',
        })
        invoice = self.env['projectops.invoice'].with_user(self.user_finance).create({
            'invoice_number': 'INV-OWN-001',
            'project_id': project.id,
            'amount': 2500.0,
            'issue_date': today,
            'due_date': today + timedelta(days=7),
        })
        invoice.with_user(self.user_finance).action_issue()

        owner_data = self.env['project.project'].with_user(self.user_ops).get_owner_dashboard_data()
        self.assertGreaterEqual(owner_data['active_projects_count'], 1)
        self.assertGreaterEqual(owner_data['overdue_tasks_count'], 1)
        self.assertGreaterEqual(owner_data['attention_projects_count'], 1)
        self.assertGreaterEqual(owner_data['unpaid_invoices_count'], 1)
        self.assertIn('today_label', owner_data)

        home_action = self.env.ref('projectops_core.action_projectops_home')
        apps_action = self.env.ref('base.open_module_tree')
        self.assertEqual(self.user_ops.action_id.id, home_action.id)
        self.assertEqual(self.env.ref('base.user_admin').action_id.id, apps_action.id)

        # Server-side enforcement: non-Owner roles cannot call get_owner_dashboard_data
        for non_owner in (self.user_pm, self.user_finance, self.user_member):
            with self.assertRaises(AccessError):
                self.env['project.project'].with_user(non_owner).get_owner_dashboard_data()

    def test_pm_dashboard_data_scoping_and_security(self):
        owned_project = self._create_project('PRJ-PM-01', 'PM Owned Project', contract_value=9000.0, cost_budget=2500.0)
        other_project = self.env['project.project'].with_user(self.user_ops).create({
            'project_code': 'PRJ-PM-02',
            'name': 'Ops Only Project',
            'customer_id': self.customer.id,
            'owner_user_id': self.user_ops.id,
            'state': 'in_progress',
        })
        self.env['projectops.assignment'].with_user(self.user_pm).create({
            'project_id': owned_project.id,
            'user_id': self.user_member.id,
            'project_role': 'member',
        })
        today = fields.Date.context_today(self)
        self.env['project.task'].with_user(self.user_pm).create({
            'name': 'PM Active Task',
            'project_id': owned_project.id,
            'deadline': today,
            'status': 'in_progress',
        })
        self.env['projectops.milestone'].with_user(self.user_pm).create({
            'project_id': owned_project.id,
            'title': 'PM Upcoming Milestone',
            'due_date': today + timedelta(days=2),
            'status': 'planned',
        })
        wl = self.env['account.analytic.line'].with_user(self.user_member).create({
            'name': 'Submitted Member Worklog',
            'project_id': owned_project.id,
            'date': today,
            'unit_amount': 3.5,
        })
        wl.with_user(self.user_member).action_submit()

        pm_data = self.env['project.project'].with_user(self.user_pm).get_pm_dashboard_data()
        returned_ids = [p['project_id'] for p in pm_data['projects']]
        self.assertIn(owned_project.id, returned_ids)
        self.assertNotIn(other_project.id, returned_ids)
        self.assertGreaterEqual(pm_data['tasks_in_progress_count'], 1)
        self.assertGreaterEqual(pm_data['pending_worklogs_count'], 1)
        self.assertTrue(any(m['title'] == 'PM Upcoming Milestone' for m in pm_data['upcoming_milestones']))
        self.assertEqual(len(pm_data['weekly_workload']), 5)

        # Server-side enforcement: non-PM roles (Finance, Team Member) cannot call get_pm_dashboard_data
        for non_pm in (self.user_finance, self.user_member):
            with self.assertRaises(AccessError):
                self.env['project.project'].with_user(non_pm).get_pm_dashboard_data()

    def test_finance_dashboard_data_and_security(self):
        project = self._create_project('PRJ-FIN-01', 'Finance Dash Project', contract_value=15000.0, cost_budget=4000.0)
        today = fields.Date.context_today(self)
        inv = self.env['projectops.invoice'].with_user(self.user_finance).create({
            'invoice_number': 'INV-FIN-001',
            'project_id': project.id,
            'amount': 5000.0,
            'issue_date': today,
            'due_date': today + timedelta(days=10),
        })
        inv.with_user(self.user_finance).action_issue()
        self.env['projectops.payment'].with_user(self.user_finance).create({
            'invoice_id': inv.id,
            'amount': 2000.0,
            'payment_date': today,
            'payment_reference': 'PAY-FIN-001',
        })

        fin_data = self.env['project.project'].with_user(self.user_finance).get_finance_dashboard_data('this_month')
        self.assertGreaterEqual(fin_data['total_invoiced'], 5000.0)
        self.assertGreaterEqual(fin_data['payments_received'], 2000.0)
        self.assertGreaterEqual(fin_data['outstanding_balance'], 3000.0)
        self.assertTrue(any(r['invoice_number'] == 'INV-FIN-001' for r in fin_data['recent_invoices']))
        self.assertTrue(any(p['payment_reference'] == 'PAY-FIN-001' for p in fin_data['recent_payments']))

        # Ops Manager inherits Finance Officer and can also access
        ops_fin = self.env['project.project'].with_user(self.user_ops).get_finance_dashboard_data('all')
        self.assertGreaterEqual(ops_fin['total_invoiced'], 5000.0)

        # Server-side enforcement: PM and Team Member cannot call get_finance_dashboard_data
        for non_fin in (self.user_pm, self.user_member):
            with self.assertRaises(AccessError):
                self.env['project.project'].with_user(non_fin).get_finance_dashboard_data()

    def test_member_dashboard_data_and_br12_isolation(self):
        project = self._create_project('PRJ-MEM-01', 'Member Dash Project', contract_value=15000.0, cost_budget=4000.0)
        self.env['projectops.assignment'].with_user(self.user_pm).create({
            'project_id': project.id,
            'user_id': self.user_member.id,
            'project_role': 'member',
        })
        today = fields.Date.context_today(self)
        task = self.env['project.task'].with_user(self.user_pm).create({
            'name': 'Member Assigned Task',
            'project_id': project.id,
            'assignee_user_id': self.user_member.id,
            'deadline': today + timedelta(days=1),
            'status': 'in_progress',
            'progress': 40.0,
        })
        worklog = self.env['account.analytic.line'].with_user(self.user_member).create({
            'name': 'Member Worklog',
            'project_id': project.id,
            'task_id': task.id,
            'date': today,
            'unit_amount': 3.5,
        })
        worklog.with_user(self.user_member).action_submit()

        member_data = self.env['project.project'].with_user(self.user_member).get_member_dashboard_data()
        self.assertGreaterEqual(member_data['open_tasks_count'], 1)
        self.assertGreaterEqual(member_data['due_soon_count'], 1)
        self.assertGreaterEqual(member_data['hours_this_week'], 3.5)
        self.assertGreaterEqual(member_data['submitted_worklogs_count'], 1)
        self.assertTrue(any(t['task_id'] == task.id for t in member_data['tasks']))

        # BR-12: no commercial keys exposed on Team Member dashboard payload
        for forbidden_key in (
            'contract_value',
            'cost_budget',
            'total_contract_value',
            'total_recorded_project_cost',
            'total_outstanding_balance',
        ):
            self.assertNotIn(forbidden_key, member_data)
