# -*- coding: utf-8 -*-

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import float_compare


class ProjectopsPayment(models.Model):
    _name = 'projectops.payment'
    _description = 'ProjectOps Customer Payment'
    _order = 'payment_date desc, id desc'

    invoice_id = fields.Many2one(
        'projectops.invoice',
        string='Invoice',
        required=True,
        ondelete='cascade',
        index=True,
        help='Billing invoice to which this payment applies.',
    )
    project_id = fields.Many2one(
        'project.project',
        string='Project',
        related='invoice_id.project_id',
        store=True,
        readonly=True,
        index=True,
        help='Project associated with the invoice.',
    )
    currency_id = fields.Many2one(
        'res.currency',
        string='Currency',
        related='invoice_id.currency_id',
        store=True,
        readonly=True,
        help='Currency of the payment (matches the invoice currency).',
    )
    amount = fields.Monetary(
        string='Payment Amount',
        currency_field='currency_id',
        required=True,
        help='Amount paid by the customer.',
    )
    payment_date = fields.Date(
        string='Payment Date',
        required=True,
        default=fields.Date.context_today,
        index=True,
        help='Date the payment was received.',
    )
    payment_reference = fields.Char(
        string='Payment Reference',
        help='External receipt, bank transfer, or transaction reference.',
    )
    recorded_by_user_id = fields.Many2one(
        'res.users',
        string='Recorded By',
        required=True,
        default=lambda self: self.env.user,
        readonly=True,
        help='User who recorded this payment.',
    )
    notes = fields.Text(
        string='Notes',
        help='Optional payment notes.',
    )

    _check_payment_amount_positive = models.Constraint(
        'CHECK(amount > 0)',
        'Payment amount must be strictly positive.',
    )

    def _check_payment_manager_role(self):
        """Ensure only Finance Officer or Operations Manager mutates payment records."""
        if self.env.su:
            return
        user = self.env.user
        if not (
            user.has_group('projectops_core.group_projectops_finance')
            or user.has_group('projectops_core.group_projectops_manager')
        ):
            raise AccessError("Only Finance Officers or Operations Managers can record or modify payments.")

    @api.constrains('payment_date')
    def _check_payment_date_not_in_past(self):
        today = fields.Date.context_today(self)
        for payment in self:
            if payment.payment_date and payment.payment_date < today:
                raise ValidationError("Payment date cannot be earlier than today.")

    @api.constrains('amount', 'invoice_id')
    def _check_payment_amount_and_invoice(self):
        for payment in self:
            if not payment.invoice_id:
                raise ValidationError("Every payment must reference an invoice.")
            if payment.amount <= 0.0:
                raise ValidationError("Payment amount must be strictly positive.")
            invoice = payment.invoice_id
            if invoice.status in ('draft', 'cancelled'):
                raise ValidationError("Payments can only be recorded against issued invoices.")
            currency = invoice.currency_id or self.env.company.currency_id
            precision = currency.rounding if currency else 0.01
            total_paid = sum(invoice.payment_ids.mapped('amount'))
            if float_compare(total_paid, invoice.amount, precision_rounding=precision) > 0:
                raise ValidationError("Total payments cannot exceed the invoice amount.")

    @api.model_create_multi
    def create(self, vals_list):
        self._check_payment_manager_role()
        for vals in vals_list:
            invoice_id = vals.get('invoice_id')
            if not invoice_id:
                raise ValidationError("Every payment must reference an invoice.")
            invoice = self.env['projectops.invoice'].browse(invoice_id)
            if invoice.status in ('draft', 'cancelled'):
                raise UserError("Payments cannot be recorded against draft or cancelled invoices.")
            currency = invoice.currency_id or self.env.company.currency_id
            precision = currency.rounding if currency else 0.01
            if float_compare(invoice.outstanding_balance, 0.0, precision_rounding=precision) <= 0:
                raise UserError("This invoice is already fully paid.")
            if vals.get('amount', 0.0) <= 0.0:
                raise ValidationError("Payment amount must be strictly positive.")
            payment_date = fields.Date.to_date(vals.get('payment_date')) or fields.Date.context_today(self)
            if payment_date < fields.Date.context_today(self):
                raise UserError("Payment date cannot be earlier than today.")
        payments = super().create(vals_list)
        payments.mapped('invoice_id')._sync_payment_status()
        return payments

    def write(self, vals):
        self._check_payment_manager_role()
        if 'invoice_id' in vals:
            raise UserError("Cannot reassign a payment to a different invoice.")
        if 'amount' in vals and vals['amount'] <= 0.0:
            raise ValidationError("Payment amount must be strictly positive.")
        if 'payment_date' in vals:
            payment_date = fields.Date.to_date(vals['payment_date']) or fields.Date.context_today(self)
            if payment_date < fields.Date.context_today(self):
                raise UserError("Payment date cannot be earlier than today.")
        invoices = self.mapped('invoice_id')
        res = super().write(vals)
        invoices._sync_payment_status()
        return res

    def unlink(self):
        self._check_payment_manager_role()
        invoices = self.mapped('invoice_id')
        res = super().unlink()
        invoices._sync_payment_status()
        return res
