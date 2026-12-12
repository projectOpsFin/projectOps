# -*- coding: utf-8 -*-

from datetime import timedelta

from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import TransactionCase


class TestPaymentAndBalance(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.customer = cls.env['res.partner'].create({
            'name': 'Payment Test Customer',
            'is_projectops_customer': True,
        })
        cls.user_finance = cls.env['res.users'].create({
            'name': 'Payment Finance',
            'login': 'pay_finance',
            'email': 'pay_finance@example.com',
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_finance').id])],
        })
        cls.user_pm = cls.env['res.users'].create({
            'name': 'Payment PM',
            'login': 'pay_pm',
            'email': 'pay_pm@example.com',
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_project_manager').id])],
        })
        cls.project = cls.env['project.project'].with_user(cls.user_pm).create({
            'project_code': 'PRJ-PAY-01',
            'name': 'Payment Test Project',
            'customer_id': cls.customer.id,
            'owner_user_id': cls.user_pm.id,
            'contract_value': 25000.0,
            'cost_budget': 15000.0,
        })

    def test_01_partial_and_full_payments_and_project_rollups(self):
        today = fields.Date.context_today(self)
        inv1 = self.env['projectops.invoice'].with_user(self.user_finance).create({
            'project_id': self.project.id,
            'invoice_number': 'INV-PAY-001',
            'amount': 10000.0,
            'issue_date': today - timedelta(days=10),
            'due_date': today - timedelta(days=2),
        })
        inv_draft = self.env['projectops.invoice'].with_user(self.user_finance).create({
            'project_id': self.project.id,
            'invoice_number': 'INV-PAY-DRAFT',
            'amount': 5000.0,
            'issue_date': today,
            'due_date': today + timedelta(days=10),
        })

        # Draft invoice does not count toward billed amount
        self.assertEqual(self.project.total_billed_amount, 0.0)
        self.assertEqual(self.project.invoice_count, 2)

        inv1.with_user(self.user_finance).action_issue()
        self.assertEqual(self.project.total_billed_amount, 10000.0)
        self.assertEqual(self.project.total_paid_amount, 0.0)
        self.assertEqual(self.project.outstanding_billing_balance, 10000.0)
        self.assertTrue(self.project.has_overdue_billing)
        self.assertEqual(self.project.overdue_invoice_count, 1)

        # First partial payment
        pay1 = inv1.with_user(self.user_finance).action_register_payment(
            amount=4000.0,
            payment_date=today,
            payment_reference='TRF-001',
        )
        self.assertEqual(pay1.recorded_by_user_id, self.user_finance)
        self.assertEqual(inv1.status, 'partially_paid')
        self.assertEqual(inv1.paid_amount, 4000.0)
        self.assertEqual(inv1.outstanding_balance, 6000.0)
        self.assertTrue(inv1.is_overdue)
        self.assertEqual(self.project.total_paid_amount, 4000.0)
        self.assertEqual(self.project.outstanding_billing_balance, 6000.0)

        # Overpayment is blocked
        with self.assertRaises(ValidationError):
            inv1.with_user(self.user_finance).action_register_payment(amount=6001.0)

        # Final payment settles the invoice
        inv1.with_user(self.user_finance).action_register_payment(
            amount=6000.0,
            payment_date=today,
            payment_reference='TRF-002',
        )
        self.assertEqual(inv1.status, 'paid')
        self.assertEqual(inv1.paid_amount, 10000.0)
        self.assertEqual(inv1.outstanding_balance, 0.0)
        self.assertFalse(inv1.is_overdue)
        self.assertFalse(self.project.has_overdue_billing)
        self.assertEqual(self.project.outstanding_billing_balance, 0.0)
        self.assertEqual(inv_draft.status, 'draft')

    def test_02_cannot_pay_draft_or_cancelled_or_paid_invoice(self):
        today = fields.Date.context_today(self)
        inv = self.env['projectops.invoice'].with_user(self.user_finance).create({
            'project_id': self.project.id,
            'invoice_number': 'INV-PAY-002',
            'amount': 2000.0,
            'issue_date': today,
            'due_date': today + timedelta(days=15),
        })
        with self.assertRaises(UserError):
            inv.with_user(self.user_finance).action_register_payment(amount=500.0)

        inv.with_user(self.user_finance).action_issue()
        inv.with_user(self.user_finance).action_register_payment(amount=2000.0)
        with self.assertRaises(UserError):
            inv.with_user(self.user_finance).action_register_payment(amount=100.0)

    def test_03_payment_edits_and_deletions_recalculate_invoice(self):
        today = fields.Date.context_today(self)
        invoice = self.env['projectops.invoice'].with_user(self.user_finance).create({
            'project_id': self.project.id,
            'invoice_number': 'INV-PAY-EDIT-001',
            'amount': 10000.0,
            'issue_date': today,
            'due_date': today + timedelta(days=15),
        })
        invoice.action_issue()
        payment = self.env['projectops.payment'].with_user(self.user_finance).create({
            'invoice_id': invoice.id,
            'amount': 4000.0,
            'payment_date': today,
        })
        self.assertEqual(payment.currency_id, invoice.currency_id)
        self.assertEqual(invoice.status, 'partially_paid')
        self.assertEqual(invoice.paid_amount, 4000.0)
        self.assertEqual(invoice.outstanding_balance, 6000.0)

        payment.write({'amount': 10000.0})
        self.assertEqual(invoice.status, 'paid')
        self.assertEqual(invoice.paid_amount, 10000.0)
        self.assertEqual(invoice.outstanding_balance, 0.0)

        # A correction to a paid invoice can reduce the payment and reopen its balance.
        payment.write({'amount': 5000.0})
        self.assertEqual(invoice.status, 'partially_paid')
        self.assertEqual(invoice.paid_amount, 5000.0)
        self.assertEqual(invoice.outstanding_balance, 5000.0)

        payment.write({'amount': 1000.0})
        self.assertEqual(invoice.status, 'partially_paid')
        self.assertEqual(invoice.paid_amount, 1000.0)
        self.assertEqual(invoice.outstanding_balance, 9000.0)

        payment.unlink()
        self.assertEqual(invoice.status, 'issued')
        self.assertEqual(invoice.paid_amount, 0.0)
        self.assertEqual(invoice.outstanding_balance, 10000.0)

    def test_payment_invoice_selection_excludes_zero_outstanding_invoices(self):
        today = fields.Date.context_today(self)
        Invoice = self.env['projectops.invoice'].with_user(self.user_finance)
        unpaid = Invoice.create({
            'project_id': self.project.id,
            'invoice_number': 'INV-PAY-SELECTION-UNPAID',
            'amount': 100.0,
            'issue_date': today,
            'due_date': today + timedelta(days=10),
        })
        partial = Invoice.create({
            'project_id': self.project.id,
            'invoice_number': 'INV-PAY-SELECTION-PARTIAL',
            'amount': 100.0,
            'issue_date': today,
            'due_date': today + timedelta(days=10),
        })
        paid = Invoice.create({
            'project_id': self.project.id,
            'invoice_number': 'INV-PAY-SELECTION-PAID',
            'amount': 100.0,
            'issue_date': today,
            'due_date': today + timedelta(days=10),
        })
        unpaid.action_issue()
        partial.action_issue()
        paid.action_issue()
        Payment = self.env['projectops.payment'].with_user(self.user_finance)
        Payment.create({'invoice_id': partial.id, 'amount': 25.0, 'payment_date': today})
        Payment.create({'invoice_id': paid.id, 'amount': 100.0, 'payment_date': today})

        selectable = Invoice.search([
            ('status', 'not in', ['draft', 'cancelled']),
            ('outstanding_balance', '>', 0),
        ])
        self.assertIn(unpaid, selectable)
        self.assertIn(partial, selectable)
        self.assertNotIn(paid, selectable)
        with self.assertRaises(UserError), self.env.cr.savepoint():
            Payment.create({'invoice_id': paid.id, 'amount': 1.0, 'payment_date': today})

    def test_04_payment_edit_overpayment_and_invoice_cancel_are_rejected(self):
        today = fields.Date.context_today(self)
        invoice = self.env['projectops.invoice'].with_user(self.user_finance).create({
            'project_id': self.project.id,
            'invoice_number': 'INV-PAY-EDIT-OVERPAY',
            'amount': 10000.0,
            'issue_date': today,
            'due_date': today + timedelta(days=15),
        })
        invoice.action_issue()
        payment = self.env['projectops.payment'].with_user(self.user_finance).create({
            'invoice_id': invoice.id,
            'amount': 4000.0,
            'payment_date': today,
        })
        with self.assertRaises(ValidationError):
            with self.env.cr.savepoint():
                payment.write({'amount': 10001.0})

        self.assertEqual(payment.amount, 4000.0)
        self.assertEqual(invoice.status, 'partially_paid')
        with self.assertRaises(UserError):
            invoice.action_cancel()

    def test_05_project_completion_independent_of_unpaid_invoices(self):
        today = fields.Date.context_today(self)
        inv = self.env['projectops.invoice'].with_user(self.user_finance).create({
            'project_id': self.project.id,
            'invoice_number': 'INV-PAY-003',
            'amount': 8000.0,
            'issue_date': today - timedelta(days=10),
            'due_date': today - timedelta(days=1),
        })
        inv.with_user(self.user_finance).action_issue()
        self.assertTrue(inv.is_overdue)

        # BR-10: Project can be activated and completed even while invoice is unpaid/overdue
        self.project.with_user(self.user_pm).action_activate()
        self.project.with_user(self.user_pm).action_complete()
        self.assertEqual(self.project.state, 'completed')
        self.assertEqual(inv.status, 'issued')
        self.assertEqual(inv.outstanding_balance, 8000.0)
