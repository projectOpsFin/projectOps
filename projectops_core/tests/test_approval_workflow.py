# -*- coding: utf-8 -*-

import base64

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests.common import TransactionCase


class TestApprovalWorkflow(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.customer = cls.env['res.partner'].create({
            'name': 'Approval Test Client',
            'is_projectops_customer': True,
        })
        cls.user_ops = cls.env['res.users'].create({
            'name': 'Approval Ops Manager',
            'login': 'app_ops',
            'email': 'app_ops@example.com',
            'hourly_cost_rate': 140.0,
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_manager').id])],
        })
        cls.user_pm = cls.env['res.users'].create({
            'name': 'Approval PM',
            'login': 'app_pm',
            'email': 'app_pm@example.com',
            'hourly_cost_rate': 110.0,
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_project_manager').id])],
        })
        cls.user_pm_other = cls.env['res.users'].create({
            'name': 'Approval Other PM',
            'login': 'app_pm_other',
            'email': 'app_pm_other@example.com',
            'hourly_cost_rate': 115.0,
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_project_manager').id])],
        })
        cls.user_finance = cls.env['res.users'].create({
            'name': 'Approval Finance',
            'login': 'app_finance',
            'email': 'app_finance@example.com',
            'hourly_cost_rate': 95.0,
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_finance').id])],
        })
        cls.user_member_1 = cls.env['res.users'].create({
            'name': 'Approval Member 1',
            'login': 'app_member_1',
            'email': 'app_m1@example.com',
            'hourly_cost_rate': 75.0,
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_team_member').id])],
        })
        cls.user_member_2 = cls.env['res.users'].create({
            'name': 'Approval Member 2',
            'login': 'app_member_2',
            'email': 'app_m2@example.com',
            'hourly_cost_rate': 80.0,
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_team_member').id])],
        })

        cls.project = cls.env['project.project'].with_user(cls.user_pm).create({
            'project_code': 'PRJ-APP-01',
            'name': 'Approval Workflow Project',
            'customer_id': cls.customer.id,
            'owner_user_id': cls.user_pm.id,
            'start_date': '2026-07-01',
            'contract_value': 200000.0,
            'cost_budget': 100000.0,
        })
        cls.env['projectops.assignment'].with_user(cls.user_pm).create([
            {'project_id': cls.project.id, 'user_id': cls.user_member_1.id, 'project_role': 'member'},
            {'project_id': cls.project.id, 'user_id': cls.user_member_2.id, 'project_role': 'member'},
        ])
        cls.sample_receipt = base64.b64encode(b'Receipt PDF content')

    def _create_worklog(self, user, hours=4.0, name='Development work'):
        return self.env['account.analytic.line'].with_user(user).create({
            'project_id': self.project.id,
            'unit_amount': hours,
            'name': name,
        })

    def _create_expense(self, user, amount=120.0, name='Travel ticket'):
        return self.env['hr.expense'].with_user(user).create({
            'project_id': self.project.id,
            'category': 'travel',
            'total_amount': amount,
            'name': name,
            'receipt_file': self.sample_receipt,
        })

    def test_approval_log_xor_and_immutability(self):
        wl = self._create_worklog(self.user_member_1)
        exp = self._create_expense(self.user_member_1)

        with self.assertRaises(ValidationError):
            self.env['projectops.approval.log'].create({
                'approver_user_id': self.user_pm.id,
                'decision': 'approved',
            })

        with self.assertRaises(ValidationError):
            self.env['projectops.approval.log'].create({
                'approver_user_id': self.user_pm.id,
                'worklog_id': wl.id,
                'expense_id': exp.id,
                'decision': 'approved',
            })

        log = self.env['projectops.approval.log'].create({
            'approver_user_id': self.user_pm.id,
            'worklog_id': wl.id,
            'decision': 'approved',
            'comment': 'Valid log',
        })
        self.assertEqual(log.project_id, self.project)

        with self.assertRaises(UserError):
            log.write({'comment': 'Tampered'})
        with self.assertRaises(UserError):
            log.unlink()

    def test_worklog_approval_and_permanent_lock(self):
        wl = self._create_worklog(self.user_member_1, hours=5.0, name='Backend API')
        wl.with_user(self.user_member_1).action_submit()
        self.assertEqual(wl.status, 'submitted')

        wl.with_user(self.user_pm).action_approve(comment='Approved for sprint 1')
        self.assertEqual(wl.status, 'approved')
        self.assertEqual(len(wl.approval_log_ids), 1)
        self.assertEqual(wl.approval_log_ids.approver_user_id, self.user_pm)
        self.assertEqual(wl.approval_log_ids.decision, 'approved')
        self.assertEqual(wl.approval_log_ids.comment, 'Approved for sprint 1')
        self.assertTrue(wl.approval_log_ids.decided_at)

        with self.assertRaises(UserError):
            wl.with_user(self.user_pm).write({'unit_amount': 8.0})
        with self.assertRaises(UserError):
            wl.with_user(self.user_pm).unlink()
        with self.assertRaises(UserError):
            wl.with_user(self.user_pm).action_reset_to_draft()
        with self.assertRaises(UserError):
            wl.with_user(self.user_ops).action_reject(comment='Too late')

    def test_worklog_rejection_and_resubmission(self):
        wl = self._create_worklog(self.user_member_1, hours=12.0, name='Unscoped spike')
        wl.with_user(self.user_member_1).action_submit()

        wl.with_user(self.user_ops).action_reject(comment='Hours too high, please split')
        self.assertEqual(wl.status, 'rejected')
        self.assertEqual(len(wl.approval_log_ids), 1)
        self.assertEqual(wl.approval_log_ids.decision, 'rejected')

        # Another member cannot reset someone else's rejected worklog
        with self.assertRaises(AccessError):
            wl.with_user(self.user_member_2).action_reset_to_draft()

        # Original submitter resets to draft, edits, resubmits, and PM approves
        wl.with_user(self.user_member_1).action_reset_to_draft()
        self.assertEqual(wl.status, 'draft')
        wl.with_user(self.user_member_1).write({'unit_amount': 6.0})
        wl.with_user(self.user_member_1).action_submit()
        wl.with_user(self.user_pm).action_approve(comment='Adjusted hours approved')

        self.assertEqual(wl.status, 'approved')
        self.assertEqual(len(wl.approval_log_ids), 2)
        self.assertEqual(set(wl.approval_log_ids.mapped('decision')), {'rejected', 'approved'})

    def test_expense_approval_rejection_and_resubmission(self):
        exp = self._create_expense(self.user_member_1, amount=250.0, name='Hotel stay')
        exp.with_user(self.user_member_1).action_submit()
        self.assertEqual(exp.status, 'submitted')
        self.assertEqual(exp.approval_state, 'submitted')

        exp.with_user(self.user_pm).action_reject(comment='Missing itemized invoice')
        self.assertEqual(exp.status, 'rejected')
        self.assertEqual(exp.approval_state, 'refused')
        self.assertEqual(len(exp.approval_log_ids), 1)
        self.assertEqual(exp.approval_log_ids.decision, 'rejected')

        with self.assertRaises(AccessError):
            exp.with_user(self.user_member_2).action_reset_to_draft()

        exp.with_user(self.user_member_1).action_reset_to_draft()
        self.assertEqual(exp.status, 'draft')
        self.assertFalse(exp.approval_state)
        exp.with_user(self.user_member_1).write({'total_amount': 210.0})
        exp.with_user(self.user_member_1).action_submit()
        exp.with_user(self.user_ops).action_approve(comment='Approved by Ops')

        self.assertEqual(exp.status, 'approved')
        self.assertEqual(exp.approval_state, 'approved')
        self.assertEqual(len(exp.approval_log_ids), 2)

        with self.assertRaises(UserError):
            exp.with_user(self.user_ops).action_reset_to_draft()
        with self.assertRaises(UserError):
            exp.with_user(self.user_ops).write({'total_amount': 100.0})

    def test_self_approval_and_self_rejection_prevented(self):
        wl_pm = self._create_worklog(self.user_pm, hours=3.0, name='PM planning')
        wl_pm.with_user(self.user_pm).action_submit()
        exp_pm = self._create_expense(self.user_pm, amount=90.0, name='PM client lunch')
        exp_pm.with_user(self.user_pm).action_submit()

        with self.assertRaises(UserError):
            wl_pm.with_user(self.user_pm).action_approve()
        with self.assertRaises(UserError):
            wl_pm.with_user(self.user_pm).action_reject(comment='Self reject')
        with self.assertRaises(UserError):
            exp_pm.with_user(self.user_pm).action_approve()
        with self.assertRaises(UserError):
            exp_pm.with_user(self.user_pm).action_reject(comment='Self reject')

        # Another authorized approver (Ops Manager) can approve PM's submissions
        wl_pm.with_user(self.user_ops).action_approve()
        exp_pm.with_user(self.user_ops).action_approve()
        self.assertEqual(wl_pm.status, 'approved')
        self.assertEqual(exp_pm.status, 'approved')

    def test_approval_authorization_and_log_visibility(self):
        wl_1 = self._create_worklog(self.user_member_1, hours=2.0, name='M1 work')
        wl_2 = self._create_worklog(self.user_member_2, hours=3.0, name='M2 work')
        exp_1 = self._create_expense(self.user_member_1, amount=40.0, name='M1 expense')
        exp_2 = self._create_expense(self.user_member_2, amount=50.0, name='M2 expense')

        wl_1.with_user(self.user_member_1).action_submit()
        wl_2.with_user(self.user_member_2).action_submit()
        exp_1.with_user(self.user_member_1).action_submit()
        exp_2.with_user(self.user_member_2).action_submit()

        # Team Member and Finance Officer cannot approve or reject
        for unauthorized in (self.user_member_2, self.user_finance):
            with self.assertRaises(AccessError):
                wl_1.with_user(unauthorized).action_approve()
            with self.assertRaises(AccessError):
                wl_1.with_user(unauthorized).action_reject()
            with self.assertRaises(AccessError):
                exp_1.with_user(unauthorized).action_approve()
            with self.assertRaises(AccessError):
                exp_1.with_user(unauthorized).action_reject()

        wl_1.with_user(self.user_pm).action_approve()
        wl_2.with_user(self.user_pm).action_approve()
        exp_1.with_user(self.user_pm).action_approve()
        exp_2.with_user(self.user_pm).action_approve()

        # Team Member 1 sees only approval logs for their own submissions
        m1_logs = self.env['projectops.approval.log'].with_user(self.user_member_1).search([
            ('project_id', '=', self.project.id),
        ])
        self.assertEqual(set(m1_logs.mapped('worklog_id').ids), {wl_1.id})
        self.assertEqual(set(m1_logs.mapped('expense_id').ids), {exp_1.id})

        # Finance Officer and Managers can read all approval logs
        fin_logs = self.env['projectops.approval.log'].with_user(self.user_finance).search([
            ('project_id', '=', self.project.id),
        ])
        self.assertEqual(len(fin_logs), 4)

        # Team Member cannot create approval logs directly
        with self.assertRaises(AccessError):
            self.env['projectops.approval.log'].with_user(self.user_member_1).create({
                'approver_user_id': self.user_member_1.id,
                'worklog_id': wl_1.id,
                'decision': 'approved',
            })

    def test_project_manager_scope_and_optional_rejection_comment(self):
        wl = self._create_worklog(self.user_member_1, hours=3.0, name='Scoped worklog')
        exp = self._create_expense(self.user_member_1, amount=75.0, name='Scoped expense')
        wl.with_user(self.user_member_1).action_submit()
        exp.with_user(self.user_member_1).action_submit()

        # Unrelated PM who neither owns nor manages the project cannot approve or reject
        with self.assertRaises(AccessError):
            wl.with_user(self.user_pm_other).action_approve()
        with self.assertRaises(AccessError):
            exp.with_user(self.user_pm_other).action_reject()

        # Assigning other PM with 'member' role is still not enough to approve
        assign_other = self.env['projectops.assignment'].with_user(self.user_pm).create({
            'project_id': self.project.id,
            'user_id': self.user_pm_other.id,
            'project_role': 'member',
        })
        with self.assertRaises(AccessError):
            wl.with_user(self.user_pm_other).action_approve()

        # Promoting assignment to 'manager' grants approval authority on this project
        assign_other.with_user(self.user_pm).write({'project_role': 'manager'})
        # Rejection comment is optional
        wl.with_user(self.user_pm_other).action_reject()
        self.assertEqual(wl.status, 'rejected')
        self.assertFalse(wl.approval_log_ids.comment)

        exp.with_user(self.user_pm_other).action_approve()
        self.assertEqual(exp.status, 'approved')

    def test_expense_review_eligibility_matches_reviewer_policy(self):
        expense = self._create_expense(self.user_member_1, name='Eligibility check')
        expense.with_user(self.user_member_1).action_submit()

        # The project owner can review; an unrelated PM cannot.
        self.assertTrue(expense.with_user(self.user_pm).projectops_can_review)
        self.assertFalse(expense.with_user(self.user_pm_other).projectops_can_review)

        assignment = self.env['projectops.assignment'].with_user(self.user_pm).create({
            'project_id': self.project.id,
            'user_id': self.user_pm_other.id,
            'project_role': 'manager',
            'active': True,
        })
        self.assertTrue(expense.with_user(self.user_pm_other).projectops_can_review)

        assignment.with_user(self.user_pm).write({'active': False})
        self.assertFalse(expense.with_user(self.user_pm_other).projectops_can_review)

        assignment.with_user(self.user_pm).write({'active': True, 'project_role': 'member'})
        self.assertFalse(expense.with_user(self.user_pm_other).projectops_can_review)

        self.assertTrue(expense.with_user(self.user_ops).projectops_can_review)
        self.assertFalse(expense.with_user(self.user_member_2).projectops_can_review)
        self.assertFalse(expense.with_user(self.user_finance).projectops_can_review)

        own_expense = self._create_expense(self.user_pm, name='Self review check')
        own_expense.with_user(self.user_pm).action_submit()
        self.assertFalse(own_expense.with_user(self.user_pm).projectops_can_review)
