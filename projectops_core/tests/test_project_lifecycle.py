# -*- coding: utf-8 -*-

from odoo.exceptions import AccessError, UserError
from odoo.tests.common import TransactionCase


class TestProjectLifecycle(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.customer = cls.env['res.partner'].create({
            'name': 'Lifecycle Test Client',
            'is_projectops_customer': True,
        })
        cls.owner = cls.env['res.users'].create({
            'name': 'Lifecycle Owner',
            'login': 'lifecycle_owner',
            'email': 'lifecycle_owner@example.com',
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_project_manager').id])],
        })
        cls.project = cls.env['project.project'].create({
            'project_code': 'PRJ-LIFECYCLE-01',
            'name': 'Lifecycle Project',
            'customer_id': cls.customer.id,
            'owner_user_id': cls.owner.id,
            'start_date': '2026-05-01',
            'end_date': '2026-11-01',
            'contract_value': 180000.0,
            'cost_budget': 110000.0,
        })

    def test_project_lifecycle_transitions(self):
        """Test the lifecycle flow: draft -> in_progress -> completed."""
        # Initial state is draft
        self.assertEqual(self.project.state, 'draft')

        # Activate project
        self.project.action_activate()
        self.assertEqual(self.project.state, 'in_progress')

        # Cannot activate an in-progress project
        with self.assertRaises(UserError):
            self.project.action_activate()

        # Complete project
        self.project.action_complete()
        self.assertEqual(self.project.state, 'completed')

        # Cannot complete an already completed project
        with self.assertRaises(UserError):
            self.project.action_complete()

    def test_cannot_complete_draft_project(self):
        """Test that a draft project cannot be marked completed directly."""
        with self.assertRaises(UserError):
            self.project.action_complete()

    def test_completion_requires_authority_closed_tasks_and_no_pending_submissions(self):
        """Test BR-27 completion conditions: authority, closed tasks, and no pending submissions."""
        other_pm = self.env['res.users'].create({
            'name': 'Other PM',
            'login': 'lifecycle_other_pm',
            'email': 'lifecycle_other_pm@example.com',
            'group_ids': [(6, 0, [self.env.ref('projectops_core.group_projectops_project_manager').id])],
        })
        member = self.env['res.users'].create({
            'name': 'Lifecycle Member',
            'login': 'lifecycle_member',
            'email': 'lifecycle_member@example.com',
            'group_ids': [(6, 0, [self.env.ref('projectops_core.group_projectops_team_member').id])],
        })
        proj = self.env['project.project'].with_user(self.owner).create({
            'project_code': 'PRJ-LIFECYCLE-02',
            'name': 'Completion Guard Project',
            'customer_id': self.customer.id,
            'owner_user_id': self.owner.id,
        })
        proj.with_user(self.owner).action_activate()
        self.env['projectops.assignment'].with_user(self.owner).create({
            'project_id': proj.id,
            'user_id': member.id,
            'project_role': 'member',
        })

        # Non-owner/non-manager PM cannot complete
        with self.assertRaises(AccessError):
            proj.with_user(other_pm).action_complete()

        # Team member cannot complete
        with self.assertRaises(AccessError):
            proj.with_user(member).action_complete()

        # Open task blocks completion
        task = self.env['project.task'].with_user(self.owner).create({
            'name': 'Open Task',
            'project_id': proj.id,
            'assignee_user_id': member.id,
        })
        with self.assertRaises(UserError):
            proj.with_user(self.owner).action_complete()

        task.with_user(self.owner).action_mark_done()

        # Submitted worklog blocks completion
        wl = self.env['account.analytic.line'].with_user(member).create({
            'name': 'Pending worklog',
            'project_id': proj.id,
            'user_id': member.id,
            'unit_amount': 2.0,
        })
        wl.action_submit()
        with self.assertRaises(UserError):
            proj.with_user(self.owner).action_complete()

        wl.with_user(self.owner).action_approve()
        proj.with_user(self.owner).action_complete()
        self.assertEqual(proj.state, 'completed')
