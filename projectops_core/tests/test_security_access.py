# -*- coding: utf-8 -*-

import base64

from odoo.exceptions import AccessError
from odoo.tests.common import TransactionCase


class TestSecurityAccess(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.customer = cls.env['res.partner'].create({
            'name': 'Security Test Partner',
            'is_projectops_customer': True,
        })

        # Role 1: Owner / Operations Manager
        cls.user_operations_manager = cls.env['res.users'].create({
            'name': 'Ops Manager User',
            'login': 'ops_manager_user',
            'email': 'ops_mgr@example.com',
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_manager').id])],
        })

        # Role 2: Project Manager
        cls.user_pm = cls.env['res.users'].create({
            'name': 'PM User',
            'login': 'pm_user',
            'email': 'pm@example.com',
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_project_manager').id])],
        })

        # Role 3: Finance Officer
        cls.user_finance = cls.env['res.users'].create({
            'name': 'Finance User',
            'login': 'finance_user',
            'email': 'finance@example.com',
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_finance').id])],
        })

        # Role 4: Team Member
        cls.user_member = cls.env['res.users'].create({
            'name': 'Member User',
            'login': 'member_user',
            'email': 'member@example.com',
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_team_member').id])],
        })

        # Another unassigned team member
        cls.user_unassigned_member = cls.env['res.users'].create({
            'name': 'Unassigned Member User',
            'login': 'unassigned_member_user',
            'email': 'unassigned@example.com',
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_team_member').id])],
        })

        # Project created by PM
        cls.project = cls.env['project.project'].with_user(cls.user_pm).create({
            'project_code': 'PRJ-SEC-01',
            'name': 'Security Controlled Project',
            'customer_id': cls.customer.id,
            'owner_user_id': cls.user_pm.id,
            'start_date': '2026-06-01',
            'end_date': '2026-12-01',
            'contract_value': 300000.0,
            'cost_budget': 180000.0,
        })

        # Assign user_member to project
        cls.env['projectops.assignment'].with_user(cls.user_pm).create({
            'project_id': cls.project.id,
            'user_id': cls.user_member.id,
            'project_role': 'member',
        })

    def test_pm_can_create_and_edit_project(self):
        """Verify that a Project Manager can create and edit projects."""
        project = self.project.with_user(self.user_pm)
        self.assertEqual(project.name, 'Security Controlled Project')
        project.write({'name': 'Updated PM Project Name'})
        self.assertEqual(project.name, 'Updated PM Project Name')

    def test_finance_can_read_project_and_financials(self):
        """Verify that Finance Officer can read projects and financial fields."""
        project = self.project.with_user(self.user_finance)
        self.assertEqual(project.contract_value, 300000.0)
        self.assertEqual(project.cost_budget, 180000.0)

    def test_finance_cannot_create_project(self):
        """Verify that Finance Officer cannot create projects."""
        with self.assertRaises(AccessError):
            self.env['project.project'].with_user(self.user_finance).create({
                'project_code': 'PRJ-FIN-FAIL',
                'name': 'Unauthorized Finance Project',
                'customer_id': self.customer.id,
                'owner_user_id': self.user_pm.id,
                'start_date': '2026-01-01',
                'contract_value': 10000.0,
                'cost_budget': 5000.0,
            })

    def test_assigned_member_can_read_assigned_project(self):
        """Verify that assigned team member can read the project they are assigned to."""
        project = self.project.with_user(self.user_member)
        self.assertEqual(project.name, 'Security Controlled Project')

    def test_team_member_cannot_edit_project(self):
        """Verify that team member cannot modify project details."""
        project = self.project.with_user(self.user_member)
        with self.assertRaises(AccessError):
            project.write({'name': 'Hacked by Team Member'})

    def test_team_member_cannot_access_commercial_fields(self):
        """Verify BR-12 / SC-04: Team members must not access commercial data (contract_value, cost_budget)."""
        project = self.project.with_user(self.user_member)
        with self.assertRaises(AccessError):
            _ = project.contract_value

        with self.assertRaises(AccessError):
            _ = project.cost_budget

    def test_unassigned_member_cannot_see_project(self):
        """Verify record rule: unassigned team member cannot see or read project records."""
        project_ids = self.env['project.project'].with_user(self.user_unassigned_member).search([
            ('id', '=', self.project.id)
        ])
        self.assertEqual(len(project_ids), 0)


class TestFinanceExpenseReadOnly(TransactionCase):
    """Expense mutation is denied to Finance-only users without blocking managers."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.customer = cls.env['res.partner'].create({
            'name': 'Expense Access Test Customer',
            'is_projectops_customer': True,
        })
        cls.group_finance = cls.env.ref('projectops_core.group_projectops_finance')
        cls.group_pm = cls.env.ref('projectops_core.group_projectops_project_manager')
        cls.group_ops = cls.env.ref('projectops_core.group_projectops_manager')
        cls.group_member = cls.env.ref('projectops_core.group_projectops_team_member')

        def make_user(name, login, groups):
            return cls.env['res.users'].create({
                'name': name,
                'login': login,
                'email': f'{login}@example.com',
                'group_ids': [(6, 0, [group.id for group in groups])],
            })

        cls.finance = make_user('Expense Finance', 'expense_access_finance', [cls.group_finance])
        cls.pm = make_user('Expense Project Manager', 'expense_access_pm', [cls.group_pm])
        cls.ops = make_user('Expense Operations Manager', 'expense_access_ops', [cls.group_ops])
        cls.member = make_user('Expense Team Member', 'expense_access_member', [cls.group_member])
        cls.finance_pm = make_user(
            'Expense Finance and PM', 'expense_access_finance_pm', [cls.group_finance, cls.group_pm]
        )

        cls.project = cls.env['project.project'].with_user(cls.pm).create({
            'project_code': 'PRJ-EXP-ACCESS',
            'name': 'Expense Access Project',
            'customer_id': cls.customer.id,
            'owner_user_id': cls.pm.id,
            'start_date': '2026-01-01',
            'contract_value': 10000.0,
            'cost_budget': 5000.0,
        })
        cls.env['projectops.assignment'].with_user(cls.pm).create([
            {'project_id': cls.project.id, 'user_id': cls.member.id, 'project_role': 'member'},
            {'project_id': cls.project.id, 'user_id': cls.finance.id, 'project_role': 'member'},
            {'project_id': cls.project.id, 'user_id': cls.finance_pm.id, 'project_role': 'manager'},
        ])
        cls.finance_employee = cls.env['hr.employee'].create({
            'name': cls.finance.name,
            'user_id': cls.finance.id,
            'company_id': cls.finance.company_id.id,
        })
        cls.receipt = base64.b64encode(b'Expense access test receipt')

    def _create_expense(self, user=None, **values):
        vals = {
            'project_id': self.project.id,
            'category': 'travel',
            'total_amount': 120.0,
            'name': 'Expense access test',
            'receipt_file': self.receipt,
        }
        vals.update(values)
        return self.env['hr.expense'].with_user(user or self.member).create(vals)

    def _finance_submitter_draft(self):
        return self._create_expense(
            self.pm,
            employee_id=self.finance_employee.id,
            submitter_user_id=self.finance.id,
        )

    def _submitted_by_member(self):
        expense = self._create_expense(self.member)
        expense.with_user(self.member).action_submit()
        return expense

    def test_finance_readonly_helper_matches_effective_projectops_roles(self):
        expense = self._create_expense(self.member)
        role_expectations = (
            (self.finance, True),
            (self.member, False),
            (self.pm, False),
            (self.ops, False),
            (self.finance_pm, False),
        )
        for user, expected in role_expectations:
            with self.subTest(user=user.login):
                self.assertEqual(
                    expense.with_user(user).projectops_finance_readonly,
                    expected,
                )

    def test_finance_only_can_read_but_cannot_create_edit_or_delete(self):
        expense = self._create_expense(self.member)
        self.assertEqual(expense.with_user(self.finance).read(['name'])[0]['name'], 'Expense access test')

        with self.assertRaises(AccessError):
            self._create_expense(self.finance)
        with self.assertRaises(AccessError):
            expense.with_user(self.finance).write({'name': 'Finance edit attempt'})
        with self.assertRaises(AccessError):
            expense.with_user(self.finance).unlink()

        # The central access API must also report Finance's effective ACL as read-only.
        self.assertFalse(expense.with_user(self.finance).has_access('write'))
        self.assertFalse(self.env['hr.expense'].with_user(self.finance).has_access('create'))

    def test_finance_only_cannot_submit_reset_approve_or_reject(self):
        draft = self._finance_submitter_draft()
        with self.assertRaises(AccessError):
            draft.with_user(self.finance).action_submit()

        rejected = self._finance_submitter_draft()
        rejected.with_user(self.pm).action_submit()
        rejected.with_user(self.pm).action_reject(comment='Needs correction')
        with self.assertRaises(AccessError):
            rejected.with_user(self.finance).action_reset_to_draft()

        submitted_for_approval = self._submitted_by_member()
        with self.assertRaises(AccessError):
            submitted_for_approval.with_user(self.finance).action_approve()
        with self.assertRaises(AccessError):
            submitted_for_approval.with_user(self.finance).action_reject()

    def test_finance_only_cannot_use_native_mutation_entry_points(self):
        expense = self._create_expense(self.member)
        for method, args in (
            ('action_refuse', ()),
            ('action_post', ()),
            ('action_pay', ()),
            ('action_reset', ()),
            ('action_split_wizard', ()),
            ('action_approve_duplicates', ()),
            ('_do_approve', ()),
            ('_do_refuse', ('Finance cannot refuse',)),
            ('_do_reset_approval', ()),
            ('message_post', ()),
        ):
            with self.subTest(method=method), self.assertRaises(AccessError):
                getattr(expense.with_user(self.finance), method)(*args)
        with self.assertRaises(AccessError):
            expense.with_user(self.finance).attach_document(attachment_ids=[1])

    def test_project_manager_retains_expense_management_and_approval(self):
        created = self._create_expense(self.pm)
        created.with_user(self.pm).write({'name': 'PM managed draft'})
        self.assertEqual(created.name, 'PM managed draft')
        created.with_user(self.pm).unlink()
        submitted_by_pm = self._create_expense(self.pm)
        submitted_by_pm.with_user(self.pm).action_submit()
        self.assertEqual(submitted_by_pm.status, 'submitted')

        to_approve = self._submitted_by_member()
        to_approve.with_user(self.pm).action_approve(comment='PM approval retained')
        self.assertEqual(to_approve.status, 'approved')

        to_reject = self._submitted_by_member()
        to_reject.with_user(self.pm).action_reject(comment='PM rejection retained')
        self.assertEqual(to_reject.status, 'rejected')

    def test_operations_manager_retains_expense_management_and_approval(self):
        created = self._create_expense(self.ops)
        created.with_user(self.ops).write({'name': 'Operations managed draft'})
        self.assertEqual(created.name, 'Operations managed draft')
        created.with_user(self.ops).unlink()
        submitted_by_ops = self._create_expense(self.ops)
        submitted_by_ops.with_user(self.ops).action_submit()
        self.assertEqual(submitted_by_ops.status, 'submitted')

        to_approve = self._submitted_by_member()
        to_approve.with_user(self.ops).action_approve(comment='Operations approval retained')
        self.assertEqual(to_approve.status, 'approved')

        to_reject = self._submitted_by_member()
        to_reject.with_user(self.ops).action_reject(comment='Operations rejection retained')
        self.assertEqual(to_reject.status, 'rejected')

    def test_finance_plus_project_manager_is_not_treated_as_finance_only(self):
        self.assertTrue(self.finance_pm.has_group('projectops_core.group_projectops_finance'))
        self.assertTrue(self.finance_pm.has_group('projectops_core.group_projectops_project_manager'))

        expense = self._create_expense(self.finance_pm)
        expense.with_user(self.finance_pm).write({'name': 'Manager authority retained'})
        self.assertEqual(expense.name, 'Manager authority retained')

        submitted = self._submitted_by_member()
        submitted.with_user(self.finance_pm).action_approve(comment='Combined role retains approval')
        self.assertEqual(submitted.status, 'approved')
