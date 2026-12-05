# -*- coding: utf-8 -*-

from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests.common import TransactionCase


class TestStep6Security(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.customer = cls.env['res.partner'].create({
            'name': 'Step 6 Security Customer',
            'is_projectops_customer': True,
        })
        cls.user_ops = cls.env['res.users'].create({
            'name': 'Step6 Ops',
            'login': 'step6_ops',
            'email': 'step6_ops@example.com',
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_manager').id])],
        })
        cls.user_finance = cls.env['res.users'].create({
            'name': 'Step6 Finance',
            'login': 'step6_finance',
            'email': 'step6_finance@example.com',
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_finance').id])],
        })
        cls.user_pm = cls.env['res.users'].create({
            'name': 'Step6 PM',
            'login': 'step6_pm',
            'email': 'step6_pm@example.com',
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_project_manager').id])],
        })
        cls.user_member = cls.env['res.users'].create({
            'name': 'Step6 Member',
            'login': 'step6_member',
            'email': 'step6_member@example.com',
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_team_member').id])],
        })
        cls.project = cls.env['project.project'].with_user(cls.user_pm).create({
            'project_code': 'PRJ-SEC6-01',
            'name': 'Step 6 Security Project',
            'customer_id': cls.customer.id,
            'owner_user_id': cls.user_pm.id,
            'contract_value': 40000.0,
            'cost_budget': 20000.0,
        })
        cls.env['projectops.assignment'].with_user(cls.user_pm).create({
            'project_id': cls.project.id,
            'user_id': cls.user_member.id,
            'project_role': 'member',
        })
        today = fields.Date.context_today(cls)
        cls.invoice = cls.env['projectops.invoice'].with_user(cls.user_finance).create({
            'project_id': cls.project.id,
            'invoice_number': 'INV-SEC6-001',
            'amount': 12000.0,
            'issue_date': today,
            'due_date': today + timedelta(days=15),
        })
        cls.invoice.with_user(cls.user_finance).action_issue()
        cls.payment = cls.invoice.with_user(cls.user_finance).action_register_payment(amount=3000.0)

    def test_01_team_member_denied_billing_and_payment_access(self):
        with self.assertRaises(AccessError):
            self.env['projectops.invoice'].with_user(self.user_member).search([])

        with self.assertRaises(AccessError):
            self.invoice.with_user(self.user_member).read(['amount'])

        with self.assertRaises(AccessError):
            self.env['projectops.payment'].with_user(self.user_member).search([])

        with self.assertRaises(AccessError):
            self.payment.with_user(self.user_member).read(['amount'])

        project_member = self.project.with_user(self.user_member)
        for field_name in (
            'invoice_ids',
            'invoice_count',
            'total_billed_amount',
            'total_paid_amount',
            'outstanding_billing_balance',
            'overdue_invoice_count',
            'has_overdue_billing',
        ):
            with self.assertRaises(AccessError):
                project_member.read([field_name])

    def test_02_project_manager_read_only_on_billing_and_payments(self):
        inv_pm = self.invoice.with_user(self.user_pm)
        self.assertEqual(inv_pm.amount, 12000.0)
        self.assertEqual(inv_pm.outstanding_balance, 9000.0)
        self.assertEqual(self.payment.with_user(self.user_pm).amount, 3000.0)
        self.assertEqual(self.project.with_user(self.user_pm).outstanding_billing_balance, 9000.0)

        with self.assertRaises(AccessError):
            self.env['projectops.invoice'].with_user(self.user_pm).create({
                'project_id': self.project.id,
                'invoice_number': 'INV-PM-FAIL',
                'amount': 1000.0,
                'due_date': fields.Date.context_today(self),
            })

        with self.assertRaises(AccessError):
            inv_pm.write({'notes': 'Not allowed'})

        with self.assertRaises(AccessError):
            inv_pm.action_register_payment(amount=1000.0)

        with self.assertRaises(AccessError):
            inv_pm.unlink()

        with self.assertRaises(AccessError):
            self.env['projectops.payment'].with_user(self.user_pm).create({
                'invoice_id': self.invoice.id,
                'amount': 100.0,
            })

        payment_pm = self.payment.with_user(self.user_pm)
        with self.assertRaises(AccessError):
            payment_pm.write({'notes': 'Not allowed'})
        with self.assertRaises(AccessError):
            payment_pm.unlink()

    def test_03_finance_and_ops_manager_can_manage_billing(self):
        today = fields.Date.context_today(self)
        inv_ops = self.env['projectops.invoice'].with_user(self.user_ops).create({
            'project_id': self.project.id,
            'invoice_number': 'INV-OPS-001',
            'amount': 5000.0,
            'issue_date': today,
            'due_date': today + timedelta(days=10),
        })
        inv_ops.with_user(self.user_ops).action_issue()
        pay_ops = inv_ops.with_user(self.user_ops).action_register_payment(amount=5000.0)
        self.assertEqual(inv_ops.status, 'paid')
        self.assertEqual(pay_ops.amount, 5000.0)

    def test_04_project_manager_billing_scope_follows_owner_or_active_manager_assignment(self):
        projects = {}
        for suffix, name in (
            ('active', 'Active Manager Assignment'),
            ('inactive', 'Inactive Manager Assignment'),
            ('member', 'Non-manager Assignment'),
            ('unrelated', 'Unrelated Project'),
        ):
            projects[suffix] = self.env['project.project'].create({
                'project_code': 'PRJ-SEC6-%s' % suffix.upper(),
                'name': 'Step 6 %s' % name,
                'customer_id': self.customer.id,
                'owner_user_id': self.user_ops.id,
                'contract_value': 40000.0,
                'cost_budget': 20000.0,
            })

        Assignment = self.env['projectops.assignment']
        Assignment.create({
            'project_id': projects['active'].id,
            'user_id': self.user_pm.id,
            'project_role': 'manager',
            'active': True,
        })
        Assignment.create({
            'project_id': projects['inactive'].id,
            'user_id': self.user_pm.id,
            'project_role': 'manager',
            'active': False,
        })
        Assignment.create({
            'project_id': projects['member'].id,
            'user_id': self.user_pm.id,
            'project_role': 'member',
            'active': True,
        })

        today = fields.Date.context_today(self)
        Invoice = self.env['projectops.invoice'].with_user(self.user_finance)
        Payment = self.env['projectops.payment'].with_user(self.user_finance)
        billing = {}
        for suffix, project in projects.items():
            invoice = Invoice.create({
                'project_id': project.id,
                'invoice_number': 'INV-SEC6-SCOPE-%s' % suffix.upper(),
                'amount': 1000.0,
                'issue_date': today,
                'due_date': today + timedelta(days=15),
            })
            invoice.action_issue()
            payment = Payment.create({
                'invoice_id': invoice.id,
                'amount': 100.0,
                'payment_date': today,
            })
            billing[suffix] = (invoice, payment)

        InvoiceModel = self.env['projectops.invoice'].with_user(self.user_pm)
        PaymentModel = self.env['projectops.payment'].with_user(self.user_pm)
        # The existing fixture invoice belongs to a project owned by this PM.
        self.assertEqual(InvoiceModel.search([('id', '=', self.invoice.id)]).ids, [self.invoice.id])
        self.assertEqual(PaymentModel.search([('id', '=', self.payment.id)]).ids, [self.payment.id])
        for suffix in ('active',):
            invoice, payment = billing[suffix]
            self.assertEqual(InvoiceModel.search([('id', '=', invoice.id)]).ids, [invoice.id])
            self.assertEqual(PaymentModel.search([('id', '=', payment.id)]).ids, [payment.id])

        for suffix in ('inactive', 'member', 'unrelated'):
            invoice, payment = billing[suffix]
            self.assertFalse(InvoiceModel.search([('id', '=', invoice.id)]))
            self.assertFalse(PaymentModel.search([('id', '=', payment.id)]))
            with self.assertRaises(AccessError):
                invoice.with_user(self.user_pm).read(['amount'])
            with self.assertRaises(AccessError):
                payment.with_user(self.user_pm).read(['amount'])

    def test_05_finance_and_operations_retain_cross_project_crud(self):
        today = fields.Date.context_today(self)
        unrelated_project = self.env['project.project'].create({
            'project_code': 'PRJ-SEC6-CRUD',
            'name': 'Billing CRUD unrelated project',
            'customer_id': self.customer.id,
            'owner_user_id': self.user_pm.id,
            'contract_value': 40000.0,
            'cost_budget': 20000.0,
        })

        for user, prefix in ((self.user_finance, 'FIN'), (self.user_ops, 'OPS')):
            invoice_model = self.env['projectops.invoice'].with_user(user)
            payment_model = self.env['projectops.payment'].with_user(user)
            draft = invoice_model.create({
                'project_id': unrelated_project.id,
                'invoice_number': 'INV-SEC6-%s-CRUD-DRAFT' % prefix,
                'amount': 500.0,
                'issue_date': today,
                'due_date': today + timedelta(days=10),
            })
            self.assertEqual(invoice_model.search([('id', '=', draft.id)]).ids, [draft.id])
            draft.write({'notes': 'Updated by ' + prefix})
            draft.unlink()

            invoice = invoice_model.create({
                'project_id': unrelated_project.id,
                'invoice_number': 'INV-SEC6-%s-CRUD-PAID' % prefix,
                'amount': 500.0,
                'issue_date': today,
                'due_date': today + timedelta(days=10),
            })
            invoice.action_issue()
            payment = payment_model.create({
                'invoice_id': invoice.id,
                'amount': 250.0,
                'payment_date': today,
            })
            self.assertEqual(payment_model.search([('id', '=', payment.id)]).ids, [payment.id])
            payment.write({'notes': 'Updated by ' + prefix})
            payment.unlink()
            self.assertEqual(invoice.status, 'issued')

    def test_06_team_member_cannot_mutate_billing_or_payments(self):
        today = fields.Date.context_today(self)
        with self.assertRaises(AccessError):
            self.env['projectops.invoice'].with_user(self.user_member).create({
                'project_id': self.project.id,
                'invoice_number': 'INV-SEC6-MEMBER-FAIL',
                'amount': 100.0,
                'issue_date': today,
                'due_date': today + timedelta(days=10),
            })
        with self.assertRaises(AccessError):
            self.invoice.with_user(self.user_member).write({'notes': 'Not allowed'})
        with self.assertRaises(AccessError):
            self.invoice.with_user(self.user_member).unlink()
        with self.assertRaises(AccessError):
            self.env['projectops.payment'].with_user(self.user_member).create({
                'invoice_id': self.invoice.id,
                'amount': 100.0,
            })
        with self.assertRaises(AccessError):
            self.payment.with_user(self.user_member).write({'notes': 'Not allowed'})
        with self.assertRaises(AccessError):
            self.payment.with_user(self.user_member).unlink()
