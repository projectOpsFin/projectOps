# -*- coding: utf-8 -*-

from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests.common import TransactionCase
from odoo.tools.safe_eval import safe_eval


class TestPart1RoleAccessVisibility(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.customer = cls.env['res.partner'].create({
            'name': 'Part1 Registered Customer',
            'is_projectops_customer': True,
        })
        cls.non_customer_partner = cls.env['res.partner'].create({
            'name': 'Unregistered Contact',
            'is_projectops_customer': False,
        })

        cls.group_ops = cls.env.ref('projectops_core.group_projectops_manager')
        cls.group_pm = cls.env.ref('projectops_core.group_projectops_project_manager')
        cls.group_finance = cls.env.ref('projectops_core.group_projectops_finance')
        cls.group_member = cls.env.ref('projectops_core.group_projectops_team_member')

        cls.user_ops = cls.env['res.users'].create({
            'name': 'Part1 Ops Manager',
            'login': 'part1_ops',
            'email': 'part1_ops@example.com',
            'group_ids': [(6, 0, [cls.group_ops.id])],
        })
        cls.user_pm_a = cls.env['res.users'].create({
            'name': 'Part1 PM A',
            'login': 'part1_pm_a',
            'email': 'part1_pm_a@example.com',
            'group_ids': [(6, 0, [cls.group_pm.id])],
        })
        cls.user_pm_b = cls.env['res.users'].create({
            'name': 'Part1 PM B',
            'login': 'part1_pm_b',
            'email': 'part1_pm_b@example.com',
            'group_ids': [(6, 0, [cls.group_pm.id])],
        })
        cls.user_finance = cls.env['res.users'].create({
            'name': 'Part1 Finance',
            'login': 'part1_finance',
            'email': 'part1_finance@example.com',
            'group_ids': [(6, 0, [cls.group_finance.id])],
        })
        cls.user_member = cls.env['res.users'].create({
            'name': 'Part1 Member',
            'login': 'part1_member',
            'email': 'part1_member@example.com',
            'group_ids': [(6, 0, [cls.group_member.id])],
        })
        # Ordinary internal user without any ProjectOps role group
        cls.user_plain_internal = cls.env['res.users'].create({
            'name': 'Part1 Plain Internal',
            'login': 'part1_plain',
            'email': 'part1_plain@example.com',
            'group_ids': [(6, 0, [cls.env.ref('base.group_user').id])],
        })

        cls.project_a = cls.env['project.project'].with_user(cls.user_pm_a).create({
            'project_code': 'PRJ-P1-A',
            'name': 'Part1 Project A',
            'customer_id': cls.customer.id,
            'owner_user_id': cls.user_pm_a.id,
            'start_date': '2026-06-01',
            'contract_value': 100000.0,
            'cost_budget': 50000.0,
        })
        cls.project_b = cls.env['project.project'].with_user(cls.user_pm_b).create({
            'project_code': 'PRJ-P1-B',
            'name': 'Part1 Project B',
            'customer_id': cls.customer.id,
            'owner_user_id': cls.user_pm_b.id,
            'start_date': '2026-06-01',
            'contract_value': 120000.0,
            'cost_budget': 60000.0,
        })

        cls.env['projectops.assignment'].with_user(cls.user_pm_a).create({
            'project_id': cls.project_a.id,
            'user_id': cls.user_member.id,
            'project_role': 'member',
        })
        cls.milestone_a = cls.env['projectops.milestone'].with_user(cls.user_pm_a).create({
            'project_id': cls.project_a.id,
            'title': 'Milestone A',
        })
        cls.task_a = cls.env['project.task'].with_user(cls.user_pm_a).create({
            'project_id': cls.project_a.id,
            'projectops_milestone_id': cls.milestone_a.id,
            'title': 'Task A',
            'assignee_user_id': cls.user_member.id,
        })
        cls.worklog_a = cls.env['account.analytic.line'].with_user(cls.user_member).create({
            'project_id': cls.project_a.id,
            'task_id': cls.task_a.id,
            'unit_amount': 3.0,
            'name': 'Worklog on Project A',
        })

    def _get_field_domain(self, model_name, field_name, eval_ctx=None):
        domain = self.env[model_name].fields_get([field_name])[field_name].get('domain') or []
        return safe_eval(domain, eval_ctx or {}) if isinstance(domain, str) else domain

    def test_01_owner_user_domain_and_backend_validation(self):
        """Non-Project Managers cannot be selected or assigned as Project Manager (owner_user_id)."""
        owner_domain = self._get_field_domain('project.project', 'owner_user_id')
        selectable_owners = self.env['res.users'].search(owner_domain)
        self.assertIn(self.user_pm_a, selectable_owners)
        self.assertIn(self.user_ops, selectable_owners)
        self.assertNotIn(self.user_member, selectable_owners)
        self.assertNotIn(self.user_finance, selectable_owners)
        self.assertNotIn(self.user_plain_internal, selectable_owners)

        for invalid_user in (self.user_member, self.user_finance, self.user_plain_internal):
            with self.assertRaises(ValidationError):
                self.env['project.project'].create({
                    'project_code': f'PRJ-BAD-OWNER-{invalid_user.id}',
                    'name': 'Invalid Owner Project',
                    'customer_id': self.customer.id,
                    'owner_user_id': invalid_user.id,
                    'start_date': '2026-06-01',
                })
            with self.assertRaises(ValidationError):
                self.project_a.write({'owner_user_id': invalid_user.id})

    def test_02_assignment_role_domains_and_backend_validation(self):
        """Assignment user selection and backend validation enforce PM and Team Member groups."""
        # Base Team Member domain on user_id
        member_domain = self._get_field_domain('projectops.assignment', 'user_id')
        selectable_members = self.env['res.users'].search(member_domain)
        self.assertIn(self.user_member, selectable_members)
        self.assertIn(self.user_pm_a, selectable_members)
        self.assertNotIn(self.user_plain_internal, selectable_members)

        # required_group_id switches between PM group and Team Member group
        assign_mgr_draft = self.env['projectops.assignment'].new({
            'project_id': self.project_a.id,
            'project_role': 'manager',
        })
        self.assertEqual(assign_mgr_draft.required_group_id, self.group_pm)
        assign_mem_draft = self.env['projectops.assignment'].new({
            'project_id': self.project_a.id,
            'project_role': 'member',
        })
        self.assertEqual(assign_mem_draft.required_group_id, self.group_member)

        # Plain internal user cannot be assigned at all
        with self.assertRaises(ValidationError):
            self.env['projectops.assignment'].create({
                'project_id': self.project_a.id,
                'user_id': self.user_plain_internal.id,
                'project_role': 'member',
            })

        # Team Member / Finance Officer cannot be assigned with project_role='manager'
        for non_pm in (self.user_member, self.user_finance, self.user_plain_internal):
            with self.assertRaises(ValidationError):
                self.env['projectops.assignment'].create({
                    'project_id': self.project_b.id,
                    'user_id': non_pm.id,
                    'project_role': 'manager',
                })

        # Updating an existing member assignment to manager must also be rejected
        member_assign = self.env['projectops.assignment'].search([
            ('project_id', '=', self.project_a.id),
            ('user_id', '=', self.user_member.id),
        ], limit=1)
        with self.assertRaises(ValidationError):
            member_assign.write({'project_role': 'manager'})

    def test_03_task_assignee_domain_and_backend_validation(self):
        """Task assignee selection and backend validation enforce Team Member group."""
        assignee_domain = self._get_field_domain('project.task', 'assignee_user_id')
        selectable_assignees = self.env['res.users'].search(assignee_domain)
        self.assertIn(self.user_member, selectable_assignees)
        self.assertIn(self.user_pm_a, selectable_assignees)
        self.assertNotIn(self.user_plain_internal, selectable_assignees)

        with self.assertRaises(ValidationError):
            self.env['project.task'].with_user(self.user_pm_a).create({
                'project_id': self.project_a.id,
                'title': 'Invalid Assignee Task',
                'assignee_user_id': self.user_plain_internal.id,
            })
        with self.assertRaises(ValidationError):
            self.task_a.with_user(self.user_pm_a).write({
                'assignee_user_id': self.user_plain_internal.id,
            })

    def test_04_customer_selection_excludes_internal_users_and_non_customers(self):
        """Project customer_id domain and backend validation allow only registered customers."""
        customer_domain = self._get_field_domain(
            'project.project', 'customer_id', {'company_id': self.env.company.id}
        )
        selectable_customers = self.env['res.partner'].search(customer_domain)
        self.assertIn(self.customer, selectable_customers)
        self.assertNotIn(self.non_customer_partner, selectable_customers)
        self.assertNotIn(self.user_pm_a.partner_id, selectable_customers)
        self.assertNotIn(self.user_member.partner_id, selectable_customers)
        self.assertNotIn(self.user_plain_internal.partner_id, selectable_customers)

        # Backend rejects unregistered partners and internal user partners
        for invalid_partner in (self.non_customer_partner, self.user_pm_a.partner_id, self.user_member.partner_id):
            with self.assertRaises(ValidationError):
                self.env['project.project'].create({
                    'project_code': f'PRJ-BAD-CUST-{invalid_partner.id}',
                    'name': 'Invalid Customer Project',
                    'customer_id': invalid_partner.id,
                    'owner_user_id': self.user_pm_a.id,
                    'start_date': '2026-06-01',
                })
            with self.assertRaises(ValidationError):
                self.project_a.write({'customer_id': invalid_partner.id})

    def test_05_project_manager_visibility_scoped_to_managed_projects(self):
        """PM B cannot view, search, or edit Project A, its delivery records, or its worklogs."""
        # Project search/read/write/lifecycle blocked for PM B on Project A
        self.assertFalse(
            self.env['project.project'].with_user(self.user_pm_b).search([('id', '=', self.project_a.id)])
        )
        with self.assertRaises(AccessError):
            _ = self.project_a.with_user(self.user_pm_b).name
        with self.assertRaises(AccessError):
            self.project_a.with_user(self.user_pm_b).write({'name': 'Hijacked'})
        with self.assertRaises(AccessError):
            self.project_a.with_user(self.user_pm_b).action_activate()

        # Related milestone, task, assignment, and worklog blocked for PM B
        self.assertFalse(
            self.env['projectops.milestone'].with_user(self.user_pm_b).search([('id', '=', self.milestone_a.id)])
        )
        self.assertFalse(
            self.env['project.task'].with_user(self.user_pm_b).search([('id', '=', self.task_a.id)])
        )
        self.assertFalse(
            self.env['account.analytic.line'].with_user(self.user_pm_b).search([('id', '=', self.worklog_a.id)])
        )
        with self.assertRaises(AccessError):
            _ = self.worklog_a.with_user(self.user_pm_b).name
        with self.assertRaises(AccessError):
            self.milestone_a.with_user(self.user_pm_b).write({'title': 'Hijacked MS'})
        with self.assertRaises(AccessError):
            self.task_a.with_user(self.user_pm_b).write({'title': 'Hijacked Task'})

        # Assigning PM B as active manager on Project A grants access; deactivating revokes it
        pm_b_assign = self.env['projectops.assignment'].with_user(self.user_pm_a).create({
            'project_id': self.project_a.id,
            'user_id': self.user_pm_b.id,
            'project_role': 'manager',
        })
        self.assertEqual(
            self.env['project.project'].with_user(self.user_pm_b).search([('id', '=', self.project_a.id)]),
            self.project_a,
        )
        self.assertEqual(
            self.env['account.analytic.line'].with_user(self.user_pm_b).search([('id', '=', self.worklog_a.id)]),
            self.worklog_a,
        )

        pm_b_assign.with_user(self.user_pm_a).write({'active': False})
        self.assertFalse(
            self.env['project.project'].with_user(self.user_pm_b).search([('id', '=', self.project_a.id)])
        )
        self.assertFalse(
            self.env['account.analytic.line'].with_user(self.user_pm_b).search([('id', '=', self.worklog_a.id)])
        )

    def test_06_operations_manager_retains_portfolio_access(self):
        """Operations Manager can access all projects and worklogs across PMs."""
        projects = self.env['project.project'].with_user(self.user_ops).search([
            ('id', 'in', [self.project_a.id, self.project_b.id]),
        ])
        self.assertEqual(len(projects), 2)
        worklogs = self.env['account.analytic.line'].with_user(self.user_ops).search([
            ('id', '=', self.worklog_a.id),
        ])
        self.assertEqual(worklogs, self.worklog_a)

    def test_07_finance_management_menus_and_actions_access(self):
        """Finance Management menus and actions are hidden/blocked for PM and TM, available to Finance and Ops."""
        finance_menus = [
            self.env.ref('projectops_core.menu_projectops_financial_management'),
            self.env.ref('projectops_core.menu_projectops_billing'),
            self.env.ref('projectops_core.menu_projectops_payments'),
            self.env.ref('projectops_core.menu_projectops_financial_summary'),
        ]
        actionable_finance_menus = [
            self.env.ref('projectops_core.menu_projectops_financial_management'),
            self.env.ref('projectops_core.menu_projectops_billing'),
            self.env.ref('projectops_core.menu_projectops_payments'),
        ]
        summary_menu = self.env.ref('projectops_core.menu_projectops_financial_summary')
        action_invoices = self.env.ref('projectops_core.action_projectops_invoices')
        action_payments = self.env.ref('projectops_core.action_projectops_payments')

        for restricted_user in (self.user_pm_a, self.user_member):
            visible_ids = self.env['ir.ui.menu'].with_user(restricted_user)._visible_menu_ids()
            for menu in finance_menus:
                self.assertNotIn(menu.id, visible_ids)
            self.assertFalse(summary_menu.group_ids & restricted_user.all_group_ids)

            self.assertFalse(action_invoices.group_ids & restricted_user.all_group_ids)
            self.assertFalse(action_payments.group_ids & restricted_user.all_group_ids)
            # Non-Finance users cannot access Finance Dashboard
            with self.assertRaises(AccessError):
                self.env['project.project'].with_user(restricted_user).get_finance_dashboard_data()

        for authorized_user in (self.user_finance, self.user_ops):
            visible_ids = self.env['ir.ui.menu'].with_user(authorized_user)._visible_menu_ids()
            for menu in actionable_finance_menus:
                self.assertIn(menu.id, visible_ids)
            self.assertTrue(summary_menu.group_ids & authorized_user.all_group_ids)

            self.assertTrue(action_invoices.group_ids & authorized_user.all_group_ids)
            self.assertTrue(action_payments.group_ids & authorized_user.all_group_ids)

        # Finance Officer retains full billing/payment management
        today = fields.Date.context_today(self)
        inv = self.env['projectops.invoice'].with_user(self.user_finance).create({
            'project_id': self.project_a.id,
            'invoice_number': 'INV-P1-001',
            'amount': 5000.0,
            'issue_date': today,
            'due_date': today + timedelta(days=15),
        })
        inv.with_user(self.user_finance).action_issue()
        pay = inv.with_user(self.user_finance).action_register_payment(amount=2000.0)
        self.assertEqual(pay.amount, 2000.0)
        self.assertEqual(inv.status, 'partially_paid')
