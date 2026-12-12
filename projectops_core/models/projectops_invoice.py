# -*- coding: utf-8 -*-

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import float_compare


class ProjectopsInvoice(models.Model):
    _name = 'projectops.invoice'
    _description = 'ProjectOps Billing Invoice'
    _inherit = ['mail.thread']
    _rec_name = 'invoice_number'
    _order = 'issue_date desc, id desc'

    project_id = fields.Many2one(
        'project.project',
        string='Project',
        required=True,
        ondelete='cascade',
        index=True,
        tracking=True,
        help='Project associated with this billing record.',
    )
    customer_id = fields.Many2one(
        'res.partner',
        string='Customer',
        related='project_id.customer_id',
        store=True,
        readonly=True,
        help='Customer associated with the project.',
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        related='project_id.company_id',
        store=True,
        readonly=True,
    )
    invoice_number = fields.Char(
        string='Invoice Number',
        required=True,
        copy=False,
        index=True,
        tracking=True,
        help='Unique billing invoice reference.',
    )
    currency_id = fields.Many2one(
        'res.currency',
        string='Currency',
        compute='_compute_currency_id',
        store=True,
        readonly=False,
        required=True,
        default=lambda self: self.env.company.currency_id,
        help='Currency of the invoice.',
    )
    amount = fields.Monetary(
        string='Invoice Amount',
        currency_field='currency_id',
        required=True,
        tracking=True,
        help='Total billed amount for this invoice.',
    )
    issue_date = fields.Date(
        string='Issue Date',
        required=True,
        default=fields.Date.context_today,
        tracking=True,
        index=True,
        help='Date the invoice was issued.',
    )
    due_date = fields.Date(
        string='Due Date',
        required=True,
        tracking=True,
        index=True,
        help='Payment due date for this invoice.',
    )
    status = fields.Selection(
        selection=[
            ('draft', 'Draft'),
            ('issued', 'Issued'),
            ('partially_paid', 'Partially Paid'),
            ('paid', 'Paid'),
            ('cancelled', 'Cancelled'),
        ],
        string='Status',
        required=True,
        default='draft',
        copy=False,
        tracking=True,
        index=True,
        help='Current lifecycle status of the billing invoice.',
    )
    notes = fields.Text(
        string='Notes',
        help='Optional billing notes or terms.',
    )
    payment_ids = fields.One2many(
        'projectops.payment',
        'invoice_id',
        string='Payments',
        help='Customer payments recorded against this invoice.',
    )
    payment_count = fields.Integer(
        string='Payment Count',
        compute='_compute_payment_count',
    )
    paid_amount = fields.Monetary(
        string='Paid Amount',
        currency_field='currency_id',
        compute='_compute_payment_totals',
        store=True,
        help='Total amount received from payments against this invoice.',
    )
    outstanding_balance = fields.Monetary(
        string='Outstanding Balance',
        currency_field='currency_id',
        compute='_compute_payment_totals',
        store=True,
        help='Remaining unpaid balance (Invoice Amount - Paid Amount).',
    )
    is_overdue = fields.Boolean(
        string='Overdue',
        compute='_compute_is_overdue',
        search='_search_is_overdue',
        help='True when due date is earlier than today and an outstanding balance remains.',
    )

    _unique_invoice_number = models.Constraint(
        'UNIQUE(invoice_number)',
        'The invoice number must be unique.',
    )
    _check_invoice_amount_positive = models.Constraint(
        'CHECK(amount > 0)',
        'Invoice amount must be strictly positive.',
    )
    _check_invoice_dates = models.Constraint(
        'CHECK(due_date >= issue_date)',
        'Invoice due date cannot be earlier than the issue date.',
    )

    def _check_billing_manager_role(self):
        """Ensure only Finance Officer or Operations Manager mutates billing records."""
        if self.env.su:
            return
        user = self.env.user
        if not (
            user.has_group('projectops_core.group_projectops_finance')
            or user.has_group('projectops_core.group_projectops_manager')
        ):
            raise AccessError("Only Finance Officers or Operations Managers can manage billing records.")

    @api.model
    def _validate_project_invoice_capacity(
        self, project, amount, excluded_invoice_ids=(), reserved_amount=0.0, check_paid_capacity=False
    ):
        """Validate an invoice against the project's existing billing aggregation."""
        project = project.sudo()
        project._compute_billing_metrics()
        billed = project.total_billed_amount or 0.0
        excluded = self.browse(excluded_invoice_ids).sudo().filtered(
            lambda invoice: invoice.project_id == project
        )
        active_excluded = excluded.filtered(lambda invoice: invoice.status in ('issued', 'partially_paid', 'paid'))
        if active_excluded:
            billed -= sum(active_excluded.mapped('amount')) # pyright: ignore[reportCallIssue]
        # Draft invoices do not contribute to the project's billed rollup yet,
        # but reserve capacity so separate drafts cannot overbook the contract.
        draft_reserved = project.invoice_ids.filtered(
            lambda invoice: invoice.status == 'draft' and invoice.id not in excluded.ids
        )
        billed += sum(draft_reserved.mapped('amount'))
        currency = project.currency_id or project.company_id.currency_id or self.env.company.currency_id
        if check_paid_capacity and currency and float_compare(
            project.total_paid_amount or 0.0,
            project.contract_value or 0.0,
            precision_rounding=currency.rounding,
        ) >= 0:
            raise ValidationError(
                "This project has already received payments equal to or greater than its contract value."
            )
        if check_paid_capacity and not currency and (project.total_paid_amount or 0.0) >= (project.contract_value or 0.0):
            raise ValidationError(
                "This project has already received payments equal to or greater than its contract value."
            )
        if currency:
            billed = currency.round(billed)
            requested = currency.round(amount + reserved_amount)
            remaining = currency.round((project.contract_value or 0.0) - billed)
            exceeds = float_compare(requested, remaining, precision_rounding=currency.rounding) > 0
        else:
            requested = amount + reserved_amount
            remaining = (project.contract_value or 0.0) - billed
            exceeds = requested > remaining
        if exceeds:
            raise ValidationError(
                "The invoice amount exceeds the project's remaining contract value. "
                f"Remaining billable value: {remaining:.2f}."
            )

    @api.depends('project_id', 'project_id.currency_id', 'project_id.company_id')
    def _compute_currency_id(self):
        default_currency = self.env.company.currency_id
        for invoice in self:
            if not invoice.currency_id:
                invoice.currency_id = (
                    invoice.project_id.currency_id
                    or invoice.project_id.company_id.currency_id
                    or default_currency
                )

    @api.depends('payment_ids')
    def _compute_payment_count(self):
        for invoice in self:
            invoice.payment_count = len(invoice.payment_ids)

    @api.depends('amount', 'currency_id', 'payment_ids.amount', 'payment_ids.currency_id')
    def _compute_payment_totals(self):
        for invoice in self:
            currency = invoice.currency_id or invoice.company_id.currency_id or self.env.company.currency_id
            paid = sum(invoice.payment_ids.mapped('amount')) # pyright: ignore[reportCallIssue]
            balance = (invoice.amount or 0.0) - paid
            if currency:
                paid = currency.round(paid)
                balance = currency.round(balance)
            invoice.paid_amount = paid
            invoice.outstanding_balance = balance

    @api.depends('due_date', 'outstanding_balance', 'status')
    def _compute_is_overdue(self):
        today = fields.Date.context_today(self)
        for invoice in self:
            currency = invoice.currency_id or self.env.company.currency_id
            precision = currency.rounding if currency else 0.01
            has_balance = float_compare(invoice.outstanding_balance, 0.0, precision_rounding=precision) > 0
            invoice.is_overdue = bool(
                invoice.status in ('issued', 'partially_paid')
                and invoice.due_date
                and invoice.due_date < today
                and has_balance
            )

    def _search_is_overdue(self, operator, value):
        if operator not in ('=', '!=') or not isinstance(value, bool):
            raise UserError("Unsupported search operator for is_overdue.")
        want_overdue = (operator == '=' and value) or (operator == '!=' and not value)
        today = fields.Date.context_today(self)
        overdue_domain = [
            ('status', 'in', ('issued', 'partially_paid')),
            ('due_date', '<', today),
            ('outstanding_balance', '>', 0.0),
        ]
        if want_overdue:
            return overdue_domain
        return ['!', *overdue_domain]

    @api.constrains('invoice_number')
    def _check_invoice_number(self):
        for invoice in self:
            if not invoice.invoice_number or not invoice.invoice_number.strip():
                raise ValidationError("Invoice number cannot be empty.")

    @api.constrains('amount')
    def _check_amount(self):
        for invoice in self:
            if invoice.amount <= 0.0:
                raise ValidationError("Invoice amount must be strictly positive.")

    @api.constrains('issue_date', 'due_date')
    def _check_dates(self):
        for invoice in self:
            if invoice.issue_date and invoice.due_date and invoice.due_date < invoice.issue_date:
                raise ValidationError("Invoice due date cannot be earlier than the issue date.")

    @api.model_create_multi
    def create(self, vals_list):
        self._check_billing_manager_role()
        reserved_by_project = {}
        for vals in vals_list:
            if vals.get('status', 'draft') != 'draft':
                raise UserError("New invoices must start in draft.")
            if vals.get('invoice_number'):
                vals['invoice_number'] = vals['invoice_number'].strip()
            if 'amount' in vals and vals['amount'] <= 0.0:
                raise ValidationError("Invoice amount must be strictly positive.")
            if not vals.get('project_id'):
                raise ValidationError("Every invoice must belong to a valid project.")
            project = self.env['project.project'].sudo().browse(vals['project_id']).exists()
            if not project:
                raise ValidationError("Every invoice must belong to a valid project.")
            project_currency = project.currency_id or project.company_id.currency_id or self.env.company.currency_id
            supplied_currency_id = vals.get('currency_id')
            if supplied_currency_id and supplied_currency_id != project_currency.id:
                raise ValidationError("Invoice currency must match the related project's currency.")
            vals['currency_id'] = project_currency.id
            requested_amount = vals.get('amount', 0.0)
            self._validate_project_invoice_capacity(
                project,
                requested_amount,
                reserved_amount=reserved_by_project.get(project.id, 0.0),
                check_paid_capacity=True,
            )
            reserved_by_project[project.id] = reserved_by_project.get(project.id, 0.0) + requested_amount
            issue_date = fields.Date.to_date(vals.get('issue_date')) or fields.Date.context_today(self)
            due_date = fields.Date.to_date(vals.get('due_date'))
            today = fields.Date.context_today(self)
            if issue_date and issue_date < today:
                raise ValidationError("Invoice issue date cannot be earlier than today.")
            if due_date and due_date < today:
                raise ValidationError("Invoice due date cannot be earlier than today.")
            if issue_date and due_date and due_date < issue_date:
                raise ValidationError("Invoice due date cannot be earlier than the issue date.")
        return super().create(vals_list)

    def write(self, vals):
        self._check_billing_manager_role()
        if 'status' in vals:
            raise UserError("Invoice status can only be changed through the approved lifecycle actions.")

        vals = dict(vals)
        capacity_changes = 'amount' in vals or 'project_id' in vals
        target_amounts_by_project = {}
        paid_check_project_ids = set()
        for invoice in self:
            if 'project_id' in vals and vals['project_id'] != invoice.project_id.id and invoice.payment_ids:
                raise UserError("An invoice with recorded payments cannot be reassigned to another project.")

            locked_fields = {'project_id', 'invoice_number', 'amount', 'currency_id'}
            if invoice.status in ('paid', 'cancelled') and locked_fields.intersection(vals.keys()):
                raise UserError("Paid or cancelled invoices cannot have their core billing fields modified.")
            if invoice.payment_ids and 'amount' in vals:
                currency = invoice.currency_id or self.env.company.currency_id
                precision = currency.rounding if currency else 0.01
                if float_compare(vals['amount'], invoice.paid_amount, precision_rounding=precision) < 0:
                    raise ValidationError("Invoice amount cannot be reduced below the already paid amount.")

            if {'project_id', 'currency_id'}.intersection(vals):
                target_project_id = vals.get('project_id', invoice.project_id.id)
                target_project = self.env['project.project'].sudo().browse(target_project_id).exists()
                if not target_project:
                    raise ValidationError("Every invoice must belong to a valid project.")
                project_currency = target_project.currency_id or target_project.company_id.currency_id or self.env.company.currency_id
                if (
                    'project_id' in vals
                    and target_project_id != invoice.project_id.id
                    and 'currency_id' not in vals
                ):
                    vals['currency_id'] = project_currency.id
                supplied_currency_id = vals.get('currency_id', invoice.currency_id.id)
                if supplied_currency_id and supplied_currency_id != project_currency.id:
                    raise ValidationError("Invoice currency must match the related project's currency.")

            if capacity_changes:
                target_project = self.env['project.project'].sudo().browse(
                    vals.get('project_id', invoice.project_id.id)
                ).exists()
                if 'project_id' in vals and vals['project_id'] != invoice.project_id.id:
                    # Reassigning to another project must enforce that the
                    # target has not already been paid up to its contract
                    # value, even if its billed amount is still below it.
                    paid_check_project_ids.add(target_project.id)
                target_amount = vals.get('amount', invoice.amount)
                target_amounts_by_project[target_project.id] = (
                    target_amounts_by_project.get(target_project.id, 0.0) + target_amount
                )

            issue_date = fields.Date.to_date(vals.get('issue_date', invoice.issue_date))
            due_date = fields.Date.to_date(vals.get('due_date', invoice.due_date))
            today = fields.Date.context_today(self)
            if 'issue_date' in vals and issue_date and issue_date < today:
                raise ValidationError("Invoice issue date cannot be earlier than today.")
            if 'due_date' in vals and due_date and due_date < today:
                raise ValidationError("Invoice due date cannot be earlier than today.")
            if issue_date and due_date and due_date < issue_date:
                raise ValidationError("Invoice due date cannot be earlier than the issue date.")
        for project_id, target_amount in target_amounts_by_project.items():
            project = self.env['project.project'].sudo().browse(project_id)
            self._validate_project_invoice_capacity(
                project,
                0.0,
                excluded_invoice_ids=self.ids,
                reserved_amount=target_amount,
                check_paid_capacity=project_id in paid_check_project_ids,
            )
        if 'invoice_number' in vals and vals['invoice_number']:
            vals['invoice_number'] = vals['invoice_number'].strip()
        res = super().write(vals)
        if 'amount' in vals:
            self._sync_payment_status()
        return res

    def unlink(self):
        self._check_billing_manager_role()
        for invoice in self:
            if invoice.status != 'draft' or invoice.payment_ids:
                raise UserError("Only draft invoices without payments can be deleted.")
        return super().unlink()

    def _sync_payment_status(self):
        """Update invoice status based on paid_amount vs amount for issued/partially_paid/paid invoices."""
        for invoice in self:
            if invoice.status in ('draft', 'cancelled'):
                continue
            currency = invoice.currency_id or self.env.company.currency_id
            precision = currency.rounding if currency else 0.01
            paid_cmp = float_compare(invoice.paid_amount, 0.0, precision_rounding=precision)
            bal_cmp = float_compare(invoice.outstanding_balance, 0.0, precision_rounding=precision)
            if bal_cmp <= 0 and paid_cmp > 0:
                new_status = 'paid'
            elif paid_cmp > 0:
                new_status = 'partially_paid'
            else:
                new_status = 'issued'
            if invoice.status != new_status:
                invoice._write_status(new_status)

    def _write_status(self, status):
        """Write a status from trusted lifecycle code, bypassing public write guard."""
        for invoice in self:
            super(ProjectopsInvoice, invoice).write({'status': status})

    def action_issue(self):
        """Issue a draft invoice so payments can be recorded against it."""
        self._check_billing_manager_role()
        for invoice in self:
            if invoice.status != 'draft':
                raise UserError("Only draft invoices can be issued.")
            self._validate_project_invoice_capacity(
                invoice.project_id,
                invoice.amount or 0.0,
                excluded_invoice_ids=invoice.ids,
                check_paid_capacity=True,
            )
            invoice._write_status('issued')

    def action_cancel(self):
        """Cancel an unpaid invoice."""
        self._check_billing_manager_role()
        for invoice in self:
            if invoice.status == 'cancelled':
                raise UserError("Invoice is already cancelled.")
            if invoice.payment_ids or invoice.status == 'paid':
                raise UserError("Cannot cancel an invoice that has recorded payments.")
            invoice._write_status('cancelled')

    def action_register_payment(self, amount, payment_date=False, payment_reference=False, notes=False):
        """Register a full or partial payment against this invoice."""
        self.ensure_one()
        self._check_billing_manager_role()
        vals = {
            'invoice_id': self.id,
            'amount': amount,
            'payment_date': payment_date or fields.Date.context_today(self),
            'payment_reference': payment_reference,
            'notes': notes,
        }
        return self.env['projectops.payment'].create(vals)
