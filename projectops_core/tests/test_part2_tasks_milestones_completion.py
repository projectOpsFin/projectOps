# -*- coding: utf-8 -*-

import base64
from datetime import timedelta

from lxml import etree
from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests.common import TransactionCase
from odoo.tools.safe_eval import safe_eval


class TestPart2TasksMilestonesCompletion(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.customer = cls.env['res.partner'].create({
            'name': 'Part2 Customer',
            'is_projectops_customer': True,
        })
        cls.group_pm = cls.env.ref('projectops_core.group_projectops_project_manager')
        cls.group_member = cls.env.ref('projectops_core.group_projectops_team_member')
        cls.group_finance = cls.env.ref('projectops_core.group_projectops_finance')

        cls.user_pm = cls.env['res.users'].create({
            'name': 'Part2 PM',
            'login': 'part2_pm',
            'email': 'part2_pm@example.com',
            'group_ids': [(6, 0, [cls.group_pm.id])],
        })
        cls.user_other_pm = cls.env['res.users'].create({
            'name': 'Part2 Other PM',
            'login': 'part2_other_pm',
            'email': 'part2_other_pm@example.com',
            'group_ids': [(6, 0, [cls.group_pm.id])],
        })
        cls.user_member = cls.env['res.users'].create({
            'name': 'Part2 Member',
            'login': 'part2_member',
            'email': 'part2_member@example.com',
            'group_ids': [(6, 0, [cls.group_member.id])],
        })
        cls.user_finance = cls.env['res.users'].create({
            'name': 'Part2 Finance',
            'login': 'part2_finance',
            'email': 'part2_finance@example.com',
            'group_ids': [(6, 0, [cls.group_finance.id])],
        })

        cls.project_a = cls.env['project.project'].with_user(cls.user_pm).create({
            'project_code': 'PRJ-P2-A',
            'name': 'Part2 Project A',
            'customer_id': cls.customer.id,
            'owner_user_id': cls.user_pm.id,
            'start_date': '2026-06-01',
            'contract_value': 50000.0,
            'cost_budget': 25000.0,
        })
        cls.project_b = cls.env['project.project'].with_user(cls.user_pm).create({
            'project_code': 'PRJ-P2-B',
            'name': 'Part2 Project B',
            'customer_id': cls.customer.id,
            'owner_user_id': cls.user_pm.id,
            'start_date': '2026-06-01',
        })
        cls.project_empty = cls.env['project.project'].with_user(cls.user_pm).create({
            'project_code': 'PRJ-P2-EMPTY',
            'name': 'Part2 Empty Project',
            'customer_id': cls.customer.id,
            'owner_user_id': cls.user_pm.id,
            'start_date': '2026-06-01',
        })

        cls.env['projectops.assignment'].with_user(cls.user_pm).create({
            'project_id': cls.project_a.id,
            'user_id': cls.user_member.id,
            'project_role': 'member',
        })

        cls.ms_a = cls.env['projectops.milestone'].with_user(cls.user_pm).create({
            'project_id': cls.project_a.id,
            'title': 'Alpha Launch',
        })
        cls.ms_b = cls.env['projectops.milestone'].with_user(cls.user_pm).create({
            'project_id': cls.project_b.id,
            'title': 'Beta Launch',
        })

    def test_01_milestone_display_name_and_task_domain_filtering(self):
        """Milestone dropdown displays title (not PK) and filters strictly by task project."""
        self.assertEqual(self.ms_a.display_name, 'Alpha Launch')
        self.assertEqual(self.ms_b.display_name, 'Beta Launch')

        domain_str = self.env['project.task'].fields_get(['projectops_milestone_id'])['projectops_milestone_id']['domain']
        domain_a = safe_eval(domain_str, {'project_id': self.project_a.id})
        self.assertEqual(self.env['projectops.milestone'].search(domain_a), self.ms_a)

        domain_empty = safe_eval(domain_str, {'project_id': self.project_empty.id})
        self.assertFalse(self.env['projectops.milestone'].search(domain_empty))

        domain_unset = safe_eval(domain_str, {'project_id': False})
        self.assertFalse(self.env['projectops.milestone'].search(domain_unset))

        # Backend rejects assigning milestone from another project on create and write
        with self.assertRaises(ValidationError):
            self.env['project.task'].with_user(self.user_pm).create({
                'project_id': self.project_a.id,
                'projectops_milestone_id': self.ms_b.id,
                'title': 'Cross-project Milestone Task',
                'assignee_user_id': self.user_member.id,
            })

        task = self.env['project.task'].with_user(self.user_pm).create({
            'project_id': self.project_a.id,
            'projectops_milestone_id': self.ms_a.id,
            'title': 'Valid Task',
            'assignee_user_id': self.user_member.id,
        })
        with self.assertRaises(ValidationError):
            task.with_user(self.user_pm).write({'projectops_milestone_id': self.ms_b.id})

    def test_02_progress_and_is_overdue_hidden_on_task_creation_form(self):
        """Progress and Is Overdue are hidden during task creation (not id) and visible on saved tasks."""
        form_view = self.env.ref('projectops_core.projectops_task_view_form')
        arch = etree.fromstring(form_view.arch_db)

        progress_nodes = arch.xpath("//field[@name='progress']")
        overdue_nodes = arch.xpath("//field[@name='is_overdue']")
        self.assertEqual(len(progress_nodes), 1)
        self.assertEqual(len(overdue_nodes), 1)
        self.assertEqual(progress_nodes[0].get('invisible'), 'not id')
        self.assertEqual(overdue_nodes[0].get('invisible'), 'not id')

        # Progress tracking and completion behavior on saved tasks remain intact
        task = self.env['project.task'].with_user(self.user_pm).create({
            'project_id': self.project_a.id,
            'title': 'Saved Task',
            'assignee_user_id': self.user_member.id,
            'deadline': fields.Date.context_today(self) - timedelta(days=2),
        })
        self.assertTrue(task.is_overdue)
        task.with_user(self.user_member).action_mark_done()
        self.assertEqual(task.status, 'done')
        self.assertEqual(task.progress, 100.0)
        self.assertFalse(task.is_overdue)

    def test_03_milestone_completion_requires_all_tasks_done(self):
        """Milestone cannot be completed via action_complete or write while any task is not done."""
        task = self.env['project.task'].with_user(self.user_pm).create({
            'project_id': self.project_a.id,
            'projectops_milestone_id': self.ms_a.id,
            'title': 'Milestone Task',
            'assignee_user_id': self.user_member.id,
        })

        with self.assertRaises(ValidationError):
            self.ms_a.with_user(self.user_pm).action_complete()
        with self.assertRaises(ValidationError):
            self.ms_a.with_user(self.user_pm).write({'status': 'completed'})

        # Cancelled task is also not done -> still blocks milestone completion
        task.with_user(self.user_pm).action_cancel()
        with self.assertRaises(ValidationError):
            self.ms_a.with_user(self.user_pm).action_complete()

        # Reopen and mark done -> milestone can be completed
        task.with_user(self.user_pm).action_reopen()
        task.with_user(self.user_pm).action_mark_done()
        self.ms_a.with_user(self.user_pm).action_complete()
        self.assertEqual(self.ms_a.status, 'completed')

    def test_04_project_completion_validates_tasks_milestones_and_existing_rules(self):
        """Project completion requires all tasks done, all milestones completed, and no pending submissions."""
        self.project_a.with_user(self.user_pm).action_activate()

        task = self.env['project.task'].with_user(self.user_pm).create({
            'project_id': self.project_a.id,
            'projectops_milestone_id': self.ms_a.id,
            'title': 'Delivery Task',
            'assignee_user_id': self.user_member.id,
        })

        # Both task and milestone incomplete -> blocked via action_complete and write
        with self.assertRaises(ValidationError) as ctx_both:
            self.project_a.with_user(self.user_pm).action_complete()
        self.assertIn('task', str(ctx_both.exception).lower())
        self.assertIn('milestone', str(ctx_both.exception).lower())

        with self.assertRaises(ValidationError):
            self.project_a.with_user(self.user_pm).write({'state': 'completed'})

        # Mark task done, milestone still planned -> blocked
        task.with_user(self.user_pm).action_mark_done()
        with self.assertRaises(ValidationError) as ctx_ms:
            self.project_a.with_user(self.user_pm).action_complete()
        self.assertIn('milestone', str(ctx_ms.exception).lower())
        with self.assertRaises(ValidationError):
            self.project_a.with_user(self.user_pm).write({'state': 'completed'})

        # Complete milestone
        self.ms_a.with_user(self.user_pm).action_complete()

        # Pending worklog still blocks completion
        wl = self.env['account.analytic.line'].with_user(self.user_member).create({
            'project_id': self.project_a.id,
            'task_id': task.id,
            'unit_amount': 2.0,
            'name': 'Pending worklog',
        })
        wl.with_user(self.user_member).action_submit()
        with self.assertRaises(UserError):
            self.project_a.with_user(self.user_pm).action_complete()
        wl.with_user(self.user_pm).action_approve()

        # Pending expense still blocks completion
        exp = self.env['hr.expense'].with_user(self.user_member).create({
            'project_id': self.project_a.id,
            'category': 'travel',
            'total_amount': 50.0,
            'name': 'Pending expense',
            'receipt_file': base64.b64encode(b'receipt'),
        })
        exp.with_user(self.user_member).action_submit()
        with self.assertRaises(UserError):
            self.project_a.with_user(self.user_pm).action_complete()
        exp.with_user(self.user_pm).action_approve()

        # Unpaid invoice does not block project completion
        today = fields.Date.context_today(self)
        inv = self.env['projectops.invoice'].with_user(self.user_finance).create({
            'project_id': self.project_a.id,
            'invoice_number': 'INV-P2-UNPAID',
            'amount': 10000.0,
            'issue_date': today,
            'due_date': today + timedelta(days=30),
        })
        inv.with_user(self.user_finance).action_issue()

        # Unauthorized PM and Team Member still cannot complete
        with self.assertRaises(AccessError):
            self.project_a.with_user(self.user_other_pm).action_complete()
        with self.assertRaises(AccessError):
            self.project_a.with_user(self.user_member).action_complete()

        # Draft project cannot be completed via write
        with self.assertRaises(UserError):
            self.project_empty.with_user(self.user_pm).write({'state': 'completed'})

        # Authorized PM completes project A
        self.project_a.with_user(self.user_pm).action_complete()
        self.assertEqual(self.project_a.state, 'completed')
