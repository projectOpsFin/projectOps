# -*- coding: utf-8 -*-

from datetime import timedelta

from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import TransactionCase


class TestInvoiceModel(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.customer = cls.env['res.partner'].create({
            'name': 'Billing Test Customer',
            'is_projectops_customer': True,
        })
        cls.user_finance = cls.env['res.users'].create({
            'name': 'Billing Finance',
            'login': 'billing_finance_inv',
            'email': 'billing_finance_inv@example.com',
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_finance').id])],
        })
        cls.user_pm = cls.env['res.users'].create({
            'name': 'Billing PM',
            'login': 'billing_pm_inv',
            'email': 'billing_pm_inv@example.com',
            'group_ids': [(6, 0, [cls.env.ref('projectops_core.group_projectops_project_manager').id])],
        })
        cls.project = cls.env['project.project'].with_user(cls.user_pm).create({
            'project_code': 'PRJ-INV-01',
            'name': 'Invoice Test Project',
            'customer_id': cls.customer.id,
            'owner_user_id': cls.user_pm.id,
            'contract_value': 50000.0,
            'cost_budget': 30000.0,
        })

    def test_01_create_invoice_and_uniqueness(self):
        today = fields.Date.context_today(self)
        inv = self.env['projectops.invoice'].with_user(self.user_finance).create({
            'project_id': self.project.id,
            'invoice_number': 'INV-2026-001',
            'amount': 10000.0,
            'issue_date': today,
            'due_date': today + timedelta(days=30),
        })
        self.assertEqual(inv.status, 'draft')
        self.assertEqual(inv.paid_amount, 0.0)
        self.assertEqual(inv.outstanding_balance, 10000.0)
        self.assertEqual(inv.currency_id, self.project.currency_id)
        self.assertEqual(inv.customer_id, self.customer)

        with self.assertRaises(Exception):
            with self.env.cr.savepoint():
                self.env['projectops.invoice'].with_user(self.user_finance).create({
                    'project_id': self.project.id,
                    'invoice_number': 'INV-2026-001',
                    'amount': 5000.0,
                    'issue_date': today,
                    'due_date': today + timedelta(days=15),
                })

    def test_02_invoice_amount_and_date_validations(self):
        today = fields.Date.context_today(self)
        with self.assertRaises(ValidationError):
            self.env['projectops.invoice'].with_user(self.user_finance).create({
                'project_id': self.project.id,
                'invoice_number': 'INV-2026-ZERO',
                'amount': 0.0,
                'issue_date': today,
                'due_date': today + timedelta(days=10),
            })

        with self.assertRaises(ValidationError):
            self.env['projectops.invoice'].with_user(self.user_finance).create({
                'project_id': self.project.id,
                'invoice_number': 'INV-2026-BADDATE',
                'amount': 1000.0,
                'issue_date': today,
                'due_date': today - timedelta(days=1),
            })

    def test_invoice_billing_respects_contract_capacity_on_create_and_update(self):
        today = fields.Date.context_today(self)
        Invoice = self.env['projectops.invoice'].with_user(self.user_finance)
        first = Invoice.create({
            'project_id': self.project.id,
            'invoice_number': 'INV-CONTRACT-FIRST',
            'amount': 40000.0,
            'issue_date': today,
            'due_date': today + timedelta(days=10),
        })
        first.action_issue()
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            Invoice.create({
                'project_id': self.project.id,
                'invoice_number': 'INV-CONTRACT-TOO-MUCH',
                'amount': 10001.0,
                'issue_date': today,
                'due_date': today + timedelta(days=10),
            })

        second = Invoice.create({
            'project_id': self.project.id,
            'invoice_number': 'INV-CONTRACT-REMAINING',
            'amount': 10000.0,
            'issue_date': today,
            'due_date': today + timedelta(days=10),
        })
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            Invoice.create({
                'project_id': self.project.id,
                'invoice_number': 'INV-CONTRACT-DRAFT-OVERBOOK',
                'amount': 1.0,
                'issue_date': today,
                'due_date': today + timedelta(days=10),
            })
        second.action_issue()
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            second.write({'amount': 10001.0})

        other_project = self.env['project.project'].with_user(self.user_pm).create({
            'project_code': 'PRJ-INV-CAPACITY-02',
            'name': 'Smaller Contract Project',
            'customer_id': self.customer.id,
            'owner_user_id': self.user_pm.id,
            'contract_value': 5000.0,
            'cost_budget': 3000.0,
        })
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            second.write({'project_id': other_project.id})

    def test_invoice_create_rejects_projects_paid_to_contract_value(self):
        today = fields.Date.context_today(self)
        project = self.env['project.project'].with_user(self.user_pm).create({
            'project_code': 'PRJ-INV-FULLY-PAID',
            'name': 'Fully Paid Contract Project',
            'customer_id': self.customer.id,
            'owner_user_id': self.user_pm.id,
            'contract_value': 1000.0,
            'cost_budget': 500.0,
        })
        invoice = self.env['projectops.invoice'].with_user(self.user_finance).create({
            'project_id': project.id,
            'invoice_number': 'INV-CONTRACT-PAID-PROJECT',
            'amount': 500.0,
            'issue_date': today,
            'due_date': today + timedelta(days=10),
        })
        invoice.action_issue()
        invoice.action_register_payment(500.0)
        project.invalidate_recordset(['total_paid_amount', 'invoice_creation_eligible'])
        self.assertTrue(project.invoice_creation_eligible)
        eligible_projects = self.env['project.project'].search([
            ('id', '=', project.id),
            ('invoice_creation_eligible', '=', True),
        ])
        self.assertIn(project, eligible_projects)
        second = self.env['projectops.invoice'].with_user(self.user_finance).create({
            'project_id': project.id,
            'invoice_number': 'INV-CONTRACT-PAID-PROJECT-2',
            'amount': 500.0,
            'issue_date': today,
            'due_date': today + timedelta(days=10),
        })
        second.action_issue()
        second.action_register_payment(500.0)

        project.invalidate_recordset(['total_paid_amount', 'invoice_creation_eligible'])
        self.assertFalse(project.invoice_creation_eligible)
        eligible_projects = self.env['project.project'].search([
            ('id', '=', project.id),
            ('invoice_creation_eligible', '=', True),
        ])
        self.assertNotIn(project, eligible_projects)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.env['projectops.invoice'].with_user(self.user_finance).create({
                'project_id': project.id,
                'invoice_number': 'INV-CONTRACT-PAID-REJECTED',
                'amount': 100.0,
                'issue_date': today,
                'due_date': today + timedelta(days=10),
            })

    def test_invoice_eligibility_paid_over_billed_and_draft_reservation(self):
        today = fields.Date.context_today(self)
        Invoice = self.env['projectops.invoice'].with_user(self.user_finance)
        Project = self.env['project.project'].with_user(self.user_pm)

        def make_project(code, contract):
            return Project.create({
                'project_code': code,
                'name': code,
                'customer_id': self.customer.id,
                'owner_user_id': self.user_pm.id,
                'contract_value': contract,
                'cost_budget': contract / 2,
            })

        def make_invoice(project, number, amount):
            return Invoice.create({
                'project_id': project.id,
                'invoice_number': number,
                'amount': amount,
                'issue_date': today,
                'due_date': today + timedelta(days=10),
            })

        def eligible(project):
            project.invalidate_recordset(['total_billed_amount', 'total_paid_amount', 'invoice_creation_eligible'])
            found = self.env['project.project'].search([
                ('id', '=', project.id),
                ('invoice_creation_eligible', '=', True),
            ])
            return bool(found) and project.invoice_creation_eligible

        # Scenario A: billed = paid = 60k of 100k -> still eligible.
        project_a = make_project('PRJ-INV-A', 100000.0)
        inv_a = make_invoice(project_a, 'INV-ELIG-A', 60000.0)
        inv_a.action_issue()
        inv_a.action_register_payment(60000.0)
        self.assertTrue(eligible(project_a))

        # A draft reserving the remaining 40k leaves no billable capacity.
        draft = make_invoice(project_a, 'INV-ELIG-A-DRAFT', 40000.0)
        self.assertFalse(eligible(project_a))
        draft.unlink()
        self.assertTrue(eligible(project_a))

        # Scenario C: paid reaches contract while billed stays below it.
        # Payments cannot exceed an invoice through the ORM, so seed the
        # received amount directly, as imported/legacy data could arrive.
        project_c = make_project('PRJ-INV-C', 100000.0)
        inv_c = make_invoice(project_c, 'INV-ELIG-C', 80000.0)
        inv_c.action_issue()
        payment_c = inv_c.action_register_payment(80000.0)
        self.env.cr.execute(
            "UPDATE projectops_payment SET amount = %s WHERE id = %s",
            (100000.0, payment_c.id),
        )
        inv_c.invalidate_recordset(['paid_amount', 'outstanding_balance'])
        payment_c.invalidate_recordset(['amount'])
        self.env['projectops.invoice'].browse(inv_c.id).invalidate_recordset(['paid_amount'])
        self.env['projectops.payment'].browse(payment_c.id).invalidate_recordset(['amount'])
        self.assertFalse(eligible(project_c))
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            make_invoice(project_c, 'INV-ELIG-C-REJECTED', 1000.0)

        # Reassigning an existing draft to the fully paid project is also
        # rejected in the backend, bypassing the form domain.
        movable = make_invoice(project_a, 'INV-ELIG-MOVE', 1000.0)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            movable.write({'project_id': project_c.id})
        self.assertEqual(movable.project_id, project_a)

        # Scenario B: billed = paid = contract -> not eligible.
        movable.unlink()
        inv_b2 = make_invoice(project_a, 'INV-ELIG-B2', 40000.0)
        inv_b2.action_issue()
        inv_b2.action_register_payment(40000.0)
        self.assertFalse(eligible(project_a))

    def test_invoice_dates_reject_past_values_on_create_and_change(self):
        today = fields.Date.context_today(self)
        Invoice = self.env['projectops.invoice'].with_user(self.user_finance)
        for invoice_number, dates in (
            ('INV-PAST-ISSUE', {'issue_date': today - timedelta(days=1), 'due_date': today}),
            ('INV-PAST-DUE', {'issue_date': today, 'due_date': today - timedelta(days=1)}),
        ):
            with self.subTest(invoice_number=invoice_number), self.assertRaises(ValidationError):
                Invoice.create({
                    'project_id': self.project.id,
                    'invoice_number': invoice_number,
                    'amount': 100.0,
                    **dates,
                })

        invoice = Invoice.create({
            'project_id': self.project.id,
            'invoice_number': 'INV-DATE-CHANGE',
            'amount': 100.0,
            'issue_date': today,
            'due_date': today + timedelta(days=1),
        })
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            invoice.write({'due_date': today - timedelta(days=1)})
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            invoice.write({'issue_date': today - timedelta(days=1)})

    def test_past_invoice_dates_do_not_block_unrelated_updates(self):
        today = fields.Date.context_today(self)
        invoice = self.env['projectops.invoice'].with_user(self.user_finance).create({
            'project_id': self.project.id,
            'invoice_number': 'INV-OLD-DATES-UPDATE',
            'amount': 100.0,
            'issue_date': today,
            'due_date': today + timedelta(days=1),
        })
        past = today - timedelta(days=30)
        # Seed a naturally aged record directly, as if dates aged after creation.
        self.env.cr.execute(
            "UPDATE projectops_invoice SET issue_date = %s, due_date = %s WHERE id = %s",
            (past, past, invoice.id),
        )
        invoice.invalidate_recordset(['issue_date', 'due_date'])
        invoice.write({'notes': 'Payment follow up'})
        self.assertEqual(invoice.notes, 'Payment follow up')

    def test_03_invoice_currency_must_match_project(self):
        today = fields.Date.context_today(self)
        other_currency = self.env['res.currency'].with_context(active_test=False).search([
            ('id', '!=', self.project.currency_id.id),
        ], limit=1)
        if not other_currency:
            self.skipTest("No second currency is available for the currency mismatch test.")

        Invoice = self.env['projectops.invoice'].with_user(self.user_finance)
        with self.assertRaises(ValidationError):
            Invoice.create({
                'project_id': self.project.id,
                'invoice_number': 'INV-CURRENCY-CREATE-MISMATCH',
                'currency_id': other_currency.id,
                'amount': 1000.0,
                'issue_date': today,
                'due_date': today + timedelta(days=10),
            })

        invoice = Invoice.create({
            'project_id': self.project.id,
            'invoice_number': 'INV-CURRENCY-WRITE-MISMATCH',
            'amount': 1000.0,
            'issue_date': today,
            'due_date': today + timedelta(days=10),
        })
        with self.assertRaises(ValidationError):
            invoice.write({'currency_id': other_currency.id})

        other_project = self.env['project.project'].with_user(self.user_pm).create({
            'project_code': 'PRJ-INV-CURRENCY-02',
            'name': 'Invoice Currency Change Project',
            'customer_id': self.customer.id,
            'owner_user_id': self.user_pm.id,
            'contract_value': 50000.0,
            'cost_budget': 30000.0,
            'currency_id': other_currency.id,
        })
        with self.assertRaises(ValidationError):
            invoice.write({
                'project_id': other_project.id,
                'currency_id': self.project.currency_id.id,
            })

        # A project-only reassignment selects that project's currency atomically.
        invoice.write({'project_id': other_project.id})
        self.assertEqual(invoice.currency_id, other_currency)

    def test_04_invoice_project_cannot_change_after_payments(self):
        today = fields.Date.context_today(self)
        other_currency = self.env['res.currency'].with_context(active_test=False).search([
            ('id', '!=', self.project.currency_id.id),
        ], limit=1)
        if not other_currency:
            self.skipTest("No second currency is available for the project reassignment test.")

        same_currency_project = self.env['project.project'].with_user(self.user_pm).create({
            'project_code': 'PRJ-INV-REASSIGN-SAME',
            'name': 'Invoice Reassignment Same Currency Project',
            'customer_id': self.customer.id,
            'owner_user_id': self.user_pm.id,
            'contract_value': 50000.0,
            'cost_budget': 30000.0,
            'currency_id': self.project.currency_id.id,
        })
        other_currency_project = self.env['project.project'].with_user(self.user_pm).create({
            'project_code': 'PRJ-INV-REASSIGN-OTHER',
            'name': 'Invoice Reassignment Other Currency Project',
            'customer_id': self.customer.id,
            'owner_user_id': self.user_pm.id,
            'contract_value': 50000.0,
            'cost_budget': 30000.0,
            'currency_id': other_currency.id,
        })
        Invoice = self.env['projectops.invoice'].with_user(self.user_finance)

        # Reassignment remains available before any payment, with currency
        # following the target project's currency.
        unpaid = Invoice.create({
            'project_id': self.project.id,
            'invoice_number': 'INV-REASSIGN-UNPAID',
            'amount': 100.0,
            'issue_date': today,
            'due_date': today + timedelta(days=10),
        })
        unpaid.write({'project_id': same_currency_project.id})
        self.assertEqual(unpaid.project_id, same_currency_project)
        self.assertEqual(unpaid.currency_id, same_currency_project.currency_id)

        def make_paid_state_invoice(invoice_number, payment_amount):
            invoice = Invoice.create({
                'project_id': self.project.id,
                'invoice_number': invoice_number,
                'amount': 100.0,
                'issue_date': today,
                'due_date': today + timedelta(days=10),
            })
            invoice.action_issue()
            invoice.action_register_payment(amount=payment_amount, payment_date=today)
            return invoice

        for payment_amount, expected_status in ((25.0, 'partially_paid'), (100.0, 'paid')):
            invoice = make_paid_state_invoice(
                'INV-REASSIGN-%s' % expected_status.upper(),
                payment_amount,
            )
            self.assertEqual(invoice.status, expected_status)
            original_project = invoice.project_id
            original_currency = invoice.currency_id

            # Same-currency reassignment is prohibited once any payment exists.
            with self.subTest(status=expected_status, target='same_currency'):
                with self.assertRaises(UserError), self.env.cr.savepoint():
                    invoice.write({'project_id': same_currency_project.id})
                self.assertEqual(invoice.project_id, original_project)
                self.assertEqual(invoice.currency_id, original_currency)
                self.assertEqual(len(invoice.payment_ids), 1)

            # Supplying the new project's currency in the same write cannot
            # bypass the payment-based reassignment restriction.
            with self.subTest(status=expected_status, target='different_currency'):
                with self.assertRaises(UserError), self.env.cr.savepoint():
                    invoice.write({
                        'project_id': other_currency_project.id,
                        'currency_id': other_currency.id,
                    })
                self.assertEqual(invoice.project_id, original_project)
                self.assertEqual(invoice.currency_id, original_currency)
                self.assertEqual(len(invoice.payment_ids), 1)

    def test_05_invoice_status_transitions_are_backend_controlled(self):
        today = fields.Date.context_today(self)
        Invoice = self.env['projectops.invoice'].with_user(self.user_finance)
        for status in ('issued', 'paid', 'cancelled'):
            with self.subTest(status=status):
                with self.assertRaises(UserError):
                    Invoice.create({
                        'project_id': self.project.id,
                        'invoice_number': 'INV-DIRECT-STATUS-' + status,
                        'amount': 1000.0,
                        'issue_date': today,
                        'due_date': today + timedelta(days=10),
                        'status': status,
                    })

        invoice = Invoice.create({
            'project_id': self.project.id,
            'invoice_number': 'INV-DIRECT-STATUS-WRITE',
            'amount': 1000.0,
            'issue_date': today,
            'due_date': today + timedelta(days=10),
        })
        self.assertEqual(invoice.status, 'draft')
        for status in ('issued', 'partially_paid', 'paid', 'cancelled'):
            with self.subTest(write_status=status):
                with self.assertRaises(UserError):
                    invoice.write({'status': status})

        invoice.action_issue()
        self.assertEqual(invoice.status, 'issued')
        with self.assertRaises(UserError):
            invoice.action_issue()

        with self.assertRaises(UserError):
            invoice.write({'status': 'cancelled'})

    def test_06_lifecycle_and_overdue_detection(self):
        today = fields.Date.context_today(self)
        inv_overdue = self.env['projectops.invoice'].with_user(self.user_finance).create({
            'project_id': self.project.id,
            'invoice_number': 'INV-2026-OVR',
            'amount': 4000.0,
            'issue_date': today - timedelta(days=20),
            'due_date': today - timedelta(days=5),
        })
        # Draft invoices are not overdue
        self.assertFalse(inv_overdue.is_overdue)

        inv_overdue.with_user(self.user_finance).action_issue()
        self.assertEqual(inv_overdue.status, 'issued')
        self.assertTrue(inv_overdue.is_overdue)

        found_overdue = self.env['projectops.invoice'].with_user(self.user_finance).search([
            ('id', '=', inv_overdue.id),
            ('is_overdue', '=', True),
        ])
        self.assertEqual(found_overdue, inv_overdue)

        # Cannot unlink issued invoice
        with self.assertRaises(UserError):
            inv_overdue.with_user(self.user_finance).unlink()

        # Cancel unpaid issued invoice
        inv_overdue.with_user(self.user_finance).action_cancel()
        self.assertEqual(inv_overdue.status, 'cancelled')
        self.assertFalse(inv_overdue.is_overdue)
