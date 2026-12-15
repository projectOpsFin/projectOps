# -*- coding: utf-8 -*-

import base64

from odoo.exceptions import AccessError
from odoo.tests.common import TransactionCase


class TestProjectCostTracking(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.customer = cls.env['res.partner'].create({
            'name': 'Cost Tracking Client',
            'is_projectops_customer': True,
        })
        cls.user_ops = cls.env['res.users'].create({
            'name': 'Cost Ops Manager',
            'login': 'cost_ops',
            'email': 'cost_ops@example.com',
            'hourly_cost_rate': 150.0,
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_manager').id])],
        })
        cls.user_pm = cls.env['res.users'].create({
            'name': 'Cost PM',
            'login': 'cost_pm',
            'email': 'cost_pm@example.com',
            'hourly_cost_rate': 120.0,
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_project_manager').id])],
        })
        cls.user_finance = cls.env['res.users'].create({
            'name': 'Cost Finance',
            'login': 'cost_finance',
            'email': 'cost_finance@example.com',
            'hourly_cost_rate': 95.0,
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_finance').id])],
        })
        cls.user_member = cls.env['res.users'].create({
            'name': 'Cost Member',
            'login': 'cost_member',
            'email': 'cost_member@example.com',
            'hourly_cost_rate': 50.0,
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_team_member').id])],
        })

        cls.project = cls.env['project.project'].with_user(cls.user_pm).create({
            'project_code': 'PRJ-COST-01',
            'name': 'Cost Tracking Project',
            'customer_id': cls.customer.id,
            'owner_user_id': cls.user_pm.id,
            'start_date': '2026-08-01',
            'contract_value': 40000.0,
            'cost_budget': 10000.0,
        })
        cls.env['projectops.assignment'].with_user(cls.user_pm).create({
            'project_id': cls.project.id,
            'user_id': cls.user_member.id,
            'project_role': 'member',
        })
        cls.sample_receipt = base64.b64encode(b'Receipt PDF content')

    def _create_worklog(self, user=None, hours=4.0, name='Implementation'):
        user = user or self.user_member
        return self.env['account.analytic.line'].with_user(user).create({
            'project_id': self.project.id,
            'unit_amount': hours,
            'name': name,
        })

    def _create_expense(self, user=None, amount=500.0, name='Cloud hosting'):
        user = user or self.user_member
        return self.env['hr.expense'].with_user(user).create({
            'project_id': self.project.id,
            'category': 'software',
            'total_amount': amount,
            'name': name,
            'receipt_file': self.sample_receipt,
        })

    def test_01_only_approved_worklogs_and_expenses_count(self):
        """Draft, submitted, and rejected records must be excluded from project costs."""
        wl_draft = self._create_worklog(hours=5.0, name='Draft work')
        wl_submitted = self._create_worklog(hours=6.0, name='Submitted work')
        wl_submitted.with_user(self.user_member).action_submit()

        wl_rejected = self._create_worklog(hours=8.0, name='Rejected work')
        wl_rejected.with_user(self.user_member).action_submit()
        wl_rejected.with_user(self.user_pm).action_reject(comment='Needs detail')

        exp_draft = self._create_expense(amount=300.0, name='Draft expense')
        exp_submitted = self._create_expense(amount=400.0, name='Submitted expense')
        exp_submitted.with_user(self.user_member).action_submit()

        exp_rejected = self._create_expense(amount=600.0, name='Rejected expense')
        exp_rejected.with_user(self.user_member).action_submit()
        exp_rejected.with_user(self.user_pm).action_reject(comment='Wrong receipt')

        self.assertEqual(wl_draft.with_user(self.user_pm).recorded_cost, 0.0)
        self.assertEqual(wl_submitted.with_user(self.user_pm).recorded_cost, 0.0)
        self.assertEqual(wl_rejected.with_user(self.user_pm).recorded_cost, 0.0)
        self.assertEqual(exp_draft.with_user(self.user_pm).recorded_cost, 0.0)
        self.assertEqual(exp_submitted.with_user(self.user_pm).recorded_cost, 0.0)
        self.assertEqual(exp_rejected.with_user(self.user_pm).recorded_cost, 0.0)

        self.assertEqual(self.project.approved_hours, 0.0)
        self.assertEqual(self.project.recorded_labour_cost, 0.0)
        self.assertEqual(self.project.recorded_expense_cost, 0.0)
        self.assertEqual(self.project.recorded_project_cost, 0.0)
        self.assertEqual(self.project.budget_utilization, 0.0)
        self.assertEqual(self.project.remaining_budget, 10000.0)
        self.assertEqual(self.project.estimated_contribution, 40000.0)
        self.assertFalse(self.project.is_over_budget)

        # Approve one worklog (6h * 50 = 300) and one expense (400)
        wl_submitted.with_user(self.user_pm).action_approve()
        exp_submitted.with_user(self.user_pm).action_approve()

        self.assertEqual(wl_submitted.with_user(self.user_pm).recorded_cost, 300.0)
        self.assertEqual(exp_submitted.with_user(self.user_pm).recorded_cost, 400.0)
        self.assertEqual(self.project.approved_hours, 6.0)
        self.assertEqual(self.project.recorded_labour_cost, 300.0)
        self.assertEqual(self.project.recorded_expense_cost, 400.0)
        self.assertEqual(self.project.recorded_project_cost, 700.0)
        self.assertEqual(self.project.budget_utilization, 7.0)
        self.assertEqual(self.project.remaining_budget, 9300.0)
        self.assertEqual(self.project.estimated_contribution, 39300.0)
        self.assertFalse(self.project.is_over_budget)

    def test_02_historical_hourly_rate_snapshot_preserved(self):
        """Rate changes after approval must not alter historical recorded labour cost."""
        wl_1 = self._create_worklog(hours=10.0, name='Phase 1 work')
        wl_1.with_user(self.user_member).action_submit()
        wl_1.with_user(self.user_pm).action_approve()
        self.assertEqual(wl_1.with_user(self.user_pm).recorded_cost, 500.0)  # 10 * 50

        # Increase member's hourly rate to 80.0
        self.user_member.sudo().write({'hourly_cost_rate': 80.0})
        self.assertEqual(wl_1.with_user(self.user_pm).recorded_cost, 500.0)
        self.assertEqual(self.project.recorded_labour_cost, 500.0)

        # New worklog uses new rate (80.0)
        wl_2 = self._create_worklog(hours=5.0, name='Phase 2 work')
        wl_2.with_user(self.user_member).action_submit()
        wl_2.with_user(self.user_pm).action_approve()
        self.assertEqual(wl_2.with_user(self.user_pm).recorded_cost, 400.0)  # 5 * 80
        self.assertEqual(self.project.approved_hours, 15.0)
        self.assertEqual(self.project.recorded_labour_cost, 900.0)

    def test_03_budget_utilization_overrun_and_zero_budget(self):
        """Over-budget (>100%) and zero-budget edge cases must compute cleanly."""
        wl = self._create_worklog(hours=100.0, name='Heavy dev')  # 100 * 50 = 5000
        wl.with_user(self.user_member).action_submit()
        wl.with_user(self.user_pm).action_approve()

        exp = self._create_expense(amount=7500.0, name='Server hardware')
        exp.with_user(self.user_member).action_submit()
        exp.with_user(self.user_pm).action_approve()

        # Total = 5000 + 7500 = 12500 against budget 10000 -> 125.0%
        self.assertEqual(self.project.recorded_project_cost, 12500.0)
        self.assertEqual(self.project.budget_utilization, 125.0)
        self.assertEqual(self.project.remaining_budget, -2500.0)
        self.assertEqual(self.project.estimated_contribution, 27500.0)
        self.assertTrue(self.project.is_over_budget)

        # Zero budget must not raise ZeroDivisionError and must not flag over-budget
        zero_budget_project = self.env['project.project'].with_user(self.user_pm).create({
            'project_code': 'PRJ-COST-ZERO',
            'name': 'Zero Budget Project',
            'customer_id': self.customer.id,
            'owner_user_id': self.user_pm.id,
            'start_date': '2026-08-01',
            'contract_value': 5000.0,
            'cost_budget': 0.0,
        })
        self.assertEqual(zero_budget_project.budget_utilization, 0.0)
        self.assertFalse(zero_budget_project.is_over_budget)

    def test_04_multi_currency_expense_conversion(self):
        """Approved expenses in another currency must convert into project currency."""
        other_currency = self.env['res.currency'].search([
            ('id', '!=', self.project.currency_id.id),
            ('active', '=', True),
        ], limit=1)
        if not other_currency:
            other_currency = self.env['res.currency'].create({
                'name': 'TST',
                'symbol': 'T',
                'rate_ids': [(0, 0, {'name': '2026-08-01', 'rate': 2.0})],
            })
        exp = self.env['hr.expense'].with_user(self.user_member).create({
            'project_id': self.project.id,
            'category': 'travel',
            'total_amount': 200.0,
            'total_amount_currency': 200.0,
            'currency_id': other_currency.id,
            'name': 'Foreign currency ticket',
            'receipt_file': self.sample_receipt,
        })
        exp.with_user(self.user_member).action_submit()
        exp.with_user(self.user_pm).action_approve()

        expected_cost = other_currency._convert(
            200.0,
            self.project.currency_id,
            self.project.company_id or self.env.company,
            exp.date,
        )
        self.assertAlmostEqual(self.project.recorded_expense_cost, expected_cost, places=2)

    def test_05_security_team_member_cannot_access_cost_or_budget_fields(self):
        """Team Members must be blocked from reading cost and budget fields (BR-12, BR-20)."""
        restricted_project_fields = [
            'recorded_labour_cost',
            'recorded_expense_cost',
            'recorded_project_cost',
            'remaining_budget',
            'budget_utilization',
            'is_over_budget',
            'estimated_contribution',
        ]
        for field_name in restricted_project_fields:
            with self.assertRaises(AccessError):
                self.project.with_user(self.user_member).read([field_name])

        wl = self._create_worklog(hours=2.0, name='Sec check worklog')
        with self.assertRaises(AccessError):
            wl.with_user(self.user_member).read(['recorded_cost'])

        exp = self._create_expense(amount=100.0, name='Sec check expense')
        with self.assertRaises(AccessError):
            exp.with_user(self.user_member).read(['recorded_cost'])

        # Authorized roles can read all cost and budget fields
        for authorized_user in (self.user_pm, self.user_finance, self.user_ops):
            data = self.project.with_user(authorized_user).read(restricted_project_fields)
            self.assertEqual(len(data), 1)
            wl_data = wl.with_user(authorized_user).read(['recorded_cost'])
            self.assertEqual(len(wl_data), 1)
            exp_data = exp.with_user(authorized_user).read(['recorded_cost'])
            self.assertEqual(len(exp_data), 1)
