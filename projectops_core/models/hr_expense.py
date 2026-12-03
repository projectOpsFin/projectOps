# -*- coding: utf-8 -*-

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

EXPENSE_STATE_TO_STATUS = {
    'draft': 'draft',
    'submitted': 'submitted',
    'approved': 'approved',
    'posted': 'approved',
    'in_payment': 'approved',
    'paid': 'approved',
    'refused': 'rejected',
}


class HrExpense(models.Model):
    _inherit = 'hr.expense'

    def _is_projectops_finance_only(self):
        """Finance access is read-only unless the user also has manager authority."""
        if self.env.su:
            return False
        user = self.env.user
        return (
            user.has_group('projectops_core.group_projectops_finance')
            and not user.has_group('projectops_core.group_projectops_project_manager')
            and not user.has_group('projectops_core.group_projectops_manager')
        )

    def _check_projectops_expense_mutation(self):
        if self._is_projectops_finance_only():
            raise AccessError(self.env._("Finance Officers have read-only access to expenses."))

    def _check_access(self, operation):
        # ACLs are additive, so the Team Member CRUD ACL would otherwise grant
        # Finance Officers mutation rights. Keep this check in Odoo's central
        # access path so check_access(), has_access(), and access-right checks
        # all report the same effective permission.
        if operation in ('create', 'write', 'unlink') and self._is_projectops_finance_only():
            return self, lambda: AccessError(
                self.env._("Finance Officers have read-only access to expenses.")
            )
        return super()._check_access(operation)

    project_id = fields.Many2one(
        'project.project',
        string='Project',
        ondelete='cascade',
        index=True,
        tracking=True,
        help='Project to which this expense applies.',
    )
    submitter_user_id = fields.Many2one(
        'res.users',
        string='Submitted By',
        compute='_compute_submitter_user_id',
        store=True,
        readonly=False,
        index=True,
        tracking=True,
        help='User who incurred and submitted the expense.',
    )
    category = fields.Selection(
        selection=[
            ('travel', 'Travel'),
            ('accommodation', 'Accommodation'),
            ('meals', 'Meals & Subsistence'),
            ('software', 'Software & Subscriptions'),
            ('hardware', 'Equipment & Hardware'),
            ('materials', 'Materials & Supplies'),
            ('other', 'Other'),
        ],
        string='ProjectOps Category',
        required=True,
        default='other',
        tracking=True,
        help='Standardized ProjectOps expense category.',
    )
    receipt_file = fields.Binary(
        string='Receipt File',
        attachment=True,
        help='Optional direct receipt file upload alongside chatter attachments.',
    )
    receipt_filename = fields.Char(
        string='Receipt Filename',
    )
    status = fields.Selection(
        selection=[
            ('draft', 'Draft'),
            ('submitted', 'Submitted'),
            ('approved', 'Approved'),
            ('rejected', 'Rejected'),
        ],
        string='ProjectOps Status',
        required=True,
        default='draft',
        copy=False,
        tracking=True,
        index=True,
        help='Current ProjectOps submission and approval status of the expense.',
    )
    approval_log_ids = fields.One2many(
        'projectops.approval.log',
        'expense_id',
        string='Approval History',
        readonly=True,
        help='Chronological record of approval and rejection decisions for this expense.',
    )
    recorded_cost = fields.Monetary(
        string='Recorded Expense Cost',
        currency_field='currency_id',
        compute='_compute_recorded_cost',
        store=True,
        compute_sudo=True,
        readonly=True,
        groups='projectops_core.group_projectops_project_manager,projectops_core.group_projectops_finance',
        help='Approved expense cost in expense currency. Zero until approved.',
    )
    projectops_finance_readonly = fields.Boolean(
        string='Finance Read-Only',
        compute='_compute_projectops_finance_readonly',
        readonly=True,
        help='Whether the current user has Finance-only, read-only expense access.',
    )
    projectops_can_submit = fields.Boolean(
        string='Can Submit ProjectOps Expense',
        compute='_compute_projectops_workflow_visibility',
        readonly=True,
    )
    projectops_can_review = fields.Boolean(
        string='Can Review ProjectOps Expense',
        compute='_compute_projectops_workflow_visibility',
        readonly=True,
    )
    projectops_can_reset = fields.Boolean(
        string='Can Reset ProjectOps Expense',
        compute='_compute_projectops_workflow_visibility',
        readonly=True,
    )

    @api.depends_context('uid')
    def _compute_projectops_finance_readonly(self):
        finance_only = self._is_projectops_finance_only()
        for expense in self:
            expense.projectops_finance_readonly = finance_only

    @api.depends_context('uid')
    @api.depends('status', 'submitter_user_id', 'employee_id', 'project_id', 'project_id.owner_user_id')
    def _compute_projectops_workflow_visibility(self):
        user = self.env.user
        is_project_manager = user.has_group('projectops_core.group_projectops_project_manager')
        is_operations_manager = user.has_group('projectops_core.group_projectops_manager')
        finance_only = self._is_projectops_finance_only()
        for expense in self:
            expense.projectops_can_submit = bool(
                expense.status == 'draft'
                and not finance_only
                and expense.has_access('write')
                and (is_project_manager or expense.submitter_user_id == user or expense.employee_id.user_id == user)
            )
            reviewer_authorized = False
            if not finance_only:
                if is_operations_manager:
                    reviewer_authorized = True
                elif is_project_manager:
                    reviewer_authorized = expense.project_id.owner_user_id == user or bool(
                        self.env['projectops.assignment'].sudo().search_count([
                            ('project_id', '=', expense.project_id.id),
                            ('user_id', '=', user.id),
                            ('project_role', '=', 'manager'),
                            ('active', '=', True),
                        ])
                    )
            can_review = False
            if (
                expense.status == 'submitted'
                and not finance_only
                and expense.submitter_user_id != user
                and expense.employee_id.user_id != user
            ):
                can_review = reviewer_authorized
            expense.projectops_can_review = can_review
            can_reset = False
            if expense.status == 'rejected' and not finance_only:
                can_reset = (
                    expense.submitter_user_id == user
                    or expense.employee_id.user_id == user
                    or reviewer_authorized
                )
            expense.projectops_can_reset = can_reset

    def action_open_review_wizard(self, decision=None):
        self.ensure_one()
        decision = decision or self.env.context.get('decision')
        if decision not in ('approved', 'rejected'):
            raise UserError("The review decision must be approved or rejected.")
        if not self.projectops_can_review:
            raise AccessError("You are not authorized to review this expense.")
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Review Expense"),
            'res_model': 'projectops.expense.review.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                **self.env.context,
                'default_expense_id': self.id,
                'default_decision': decision,
            },
        }

    @api.depends('employee_id.user_id')
    def _compute_submitter_user_id(self):
        for expense in self:
            if expense.employee_id.user_id:
                expense.submitter_user_id = expense.employee_id.user_id
            elif not expense.submitter_user_id:
                expense.submitter_user_id = self.env.user

    @api.constrains('project_id')
    def _check_project_required(self):
        for expense in self:
            if not expense.project_id:
                raise ValidationError("Every ProjectOps expense must belong to a valid project.")

    @api.constrains('total_amount', 'total_amount_currency')
    def _check_amount_positive_val(self):
        for expense in self:
            effective_amount = expense.total_amount_currency or expense.total_amount
            if effective_amount <= 0.0:
                raise ValidationError("Expense amount must be strictly positive.")

    @api.constrains('name')
    def _check_name_not_empty(self):
        for expense in self:
            if not expense.name or not expense.name.strip():
                raise ValidationError("Expense description cannot be empty.")

    @api.constrains('project_id', 'submitter_user_id', 'employee_id')
    def _check_submitter_authorized(self):
        for expense in self:
            submitter = expense.submitter_user_id or expense.employee_id.user_id
            if not expense.project_id or not submitter:
                continue
            expense._validate_submitter_on_project(submitter, expense.project_id)

    def _validate_submitter_on_project(self, user, project):
        project_sudo = project.sudo()
        is_owner = project_sudo.owner_user_id == user
        is_assigned = user in project_sudo.assigned_user_ids
        is_pm = user.has_group('projectops_core.group_projectops_project_manager')
        if not (is_owner or is_assigned or is_pm):
            raise ValidationError("The submitter must be assigned to or authorized on the selected project.")

    def _has_receipt(self):
        self.ensure_one()
        if self.receipt_file or self.message_main_attachment_id or self.attachment_ids:
            return True
        attachment_count = self.env['ir.attachment'].sudo().search_count([
            ('res_model', '=', 'hr.expense'),
            ('res_id', '=', self.id),
        ])
        return attachment_count > 0

    @api.model
    def _ensure_employee_for_user(self, user):
        """Return an hr.employee for user, creating one if none exists."""
        employee = user.sudo().employee_id
        if employee:
            return employee
        return self.env['hr.employee'].sudo().create({
            'name': user.name,
            'user_id': user.id,
            'company_id': user.company_id.id or self.env.company.id,
        })

    @api.model_create_multi
    def create(self, vals_list):
        self._check_projectops_expense_mutation()
        allow_transition = self.env.context.get('_projectops_workflow_transition')
        is_manager = self.env.user.has_group('projectops_core.group_projectops_project_manager')
        cleaned_vals_list = []
        for vals in vals_list:
            vals_copy = dict(vals)
            if not allow_transition and vals_copy.get('status') not in (None, 'draft'):
                raise UserError("New expenses must start in Draft status.")
            if not vals_copy.get('project_id'):
                raise ValidationError("Every ProjectOps expense must belong to a valid project.")
            if 'total_amount' in vals_copy and vals_copy['total_amount'] <= 0.0:
                raise ValidationError("Expense amount must be strictly positive.")
            if 'total_amount_currency' in vals_copy and vals_copy['total_amount_currency'] <= 0.0:
                raise ValidationError("Expense amount must be strictly positive.")
            if 'name' in vals_copy and (not vals_copy['name'] or not str(vals_copy['name']).strip()):
                raise ValidationError("Expense description cannot be empty.")

            if not vals_copy.get('employee_id'):
                submitter_id = vals_copy.get('submitter_user_id') or self.env.user.id
                submitter = self.env['res.users'].sudo().browse(submitter_id)
                vals_copy['employee_id'] = self._ensure_employee_for_user(submitter).id
                vals_copy.setdefault('submitter_user_id', submitter_id)

            if not self.env.su and not is_manager:
                project = self.env['project.project'].sudo().browse(vals_copy['project_id'])
                if project.owner_user_id != self.env.user and self.env.user not in project.assigned_user_ids:
                    raise AccessError("You can only create expenses on projects you are assigned to.")
            cleaned_vals_list.append(vals_copy)
        return super().create(cleaned_vals_list)

    def write(self, vals):
        self._check_projectops_expense_mutation()
        if not self.env.su:
            self.check_access('write')
        allow_transition = self.env.context.get('_projectops_workflow_transition')
        if 'total_amount' in vals and vals['total_amount'] <= 0.0:
            raise ValidationError("Expense amount must be strictly positive.")
        if 'total_amount_currency' in vals and vals['total_amount_currency'] <= 0.0:
            raise ValidationError("Expense amount must be strictly positive.")
        if 'name' in vals and (not vals['name'] or not str(vals['name']).strip()):
            raise ValidationError("Expense description cannot be empty.")
        if not allow_transition:
            if 'status' in vals:
                raise UserError("Expense status must be changed through workflow actions.")
            for record in self:
                if record.status != 'draft':
                    raise UserError("Only draft expenses can be modified.")
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_only_draft_expenses(self):
        self._check_projectops_expense_mutation()
        if not self.env.su:
            self.check_access('unlink')
        for record in self:
            if record.status != 'draft':
                raise UserError("Only draft expenses can be deleted.")

    def action_submit(self):
        self._check_projectops_expense_mutation()
        self.check_access('write')
        is_manager = self.env.user.has_group('projectops_core.group_projectops_project_manager')
        for expense in self:
            if expense.status != 'draft':
                raise UserError("Only draft expenses can be submitted.")
            submitter = expense.submitter_user_id or expense.employee_id.user_id
            if not is_manager and submitter != self.env.user:
                raise AccessError("You can only submit your own expenses.")
            effective_amount = expense.total_amount_currency or expense.total_amount
            if effective_amount <= 0.0:
                raise ValidationError("Expense amount must be strictly positive.")
            if not expense.name or not expense.name.strip():
                raise ValidationError("Expense description cannot be empty.")
            if submitter:
                expense._validate_submitter_on_project(submitter, expense.project_id)
            if not expense._has_receipt():
                raise ValidationError("A supporting receipt attachment is required before submitting an expense.")

            expense.sudo().with_context(_projectops_workflow_transition=True).write({
                'status': 'submitted',
                'approval_state': 'submitted',
            })

    def _review_expenses(self, decision, comment=False):
        self._check_projectops_expense_mutation()
        self.check_access('write')
        approval_log = self.env['projectops.approval.log']
        target_approval_state = 'approved' if decision == 'approved' else 'refused'
        for expense in self:
            approval_log._check_reviewer_authorized(expense.project_id)
            if expense.status != 'submitted':
                raise UserError(f"Only submitted expenses can be {decision}.")
            submitter = expense.submitter_user_id or expense.employee_id.user_id
            if submitter == self.env.user:
                raise UserError("Users cannot approve or reject their own expenses.")

            expense.sudo().with_context(_projectops_workflow_transition=True).write({
                'status': decision,
                'approval_state': target_approval_state,
            })
            approval_log.sudo().create({
                'approver_user_id': self.env.user.id,
                'expense_id': expense.id,
                'decision': decision,
                'comment': comment or False,
            })

    def action_approve(self, comment=False):
        """Approve submitted expenses and record approval history."""
        self._review_expenses('approved', comment=comment)

    def action_reject(self, comment=False):
        """Reject submitted expenses and record rejection history."""
        self._review_expenses('rejected', comment=comment)

    def action_reset_to_draft(self):
        """Reset rejected expenses back to draft for editing and resubmission."""
        self._check_projectops_expense_mutation()
        self.check_access('read')
        approval_log = self.env['projectops.approval.log']
        for expense in self:
            if expense.status == 'approved':
                raise UserError("Approved expenses are permanently locked and cannot be reset to draft.")
            if expense.status != 'rejected':
                raise UserError("Only rejected expenses can be reset to draft.")
            submitter = expense.submitter_user_id or expense.employee_id.user_id
            if submitter != self.env.user:
                approval_log._check_reviewer_authorized(expense.project_id)

            expense.sudo().with_context(_projectops_workflow_transition=True).write({
                'status': 'draft',
                'approval_state': False,
            })

    # Native hr.expense entry points that can mutate an expense or start a
    # mutation wizard. Guard these as well because some paths use sudo or
    # defer the actual write to a transient model.
    def action_refuse(self):
        self._check_projectops_expense_mutation()
        return super().action_refuse()

    def action_post(self):
        self._check_projectops_expense_mutation()
        return super().action_post()

    def action_pay(self):
        self._check_projectops_expense_mutation()
        return super().action_pay()

    def action_reset(self):
        self._check_projectops_expense_mutation()
        return super().action_reset()

    def attach_document(self, **kwargs):
        self._check_projectops_expense_mutation()
        return super().attach_document(**kwargs)

    def action_approve_duplicates(self):
        self._check_projectops_expense_mutation()
        return super().action_approve_duplicates()

    def action_split_wizard(self):
        self._check_projectops_expense_mutation()
        return super().action_split_wizard()

    def _do_approve(self, check=True):
        self._check_projectops_expense_mutation()
        return super()._do_approve(check=check)

    def _do_refuse(self, reason):
        self._check_projectops_expense_mutation()
        return super()._do_refuse(reason)

    def _do_reset_approval(self):
        self._check_projectops_expense_mutation()
        return super()._do_reset_approval()

    def message_post(self, *args, **kwargs):
        self._check_projectops_expense_mutation()
        return super().message_post(*args, **kwargs)

    def _get_effective_amount_and_currency(self):
        """Return (amount, currency) for the expense, preferring transaction currency if set."""
        self.ensure_one()
        if self.total_amount_currency:
            return self.total_amount_currency, (self.currency_id or self.company_id.currency_id)
        return (self.total_amount or 0.0), (self.company_id.currency_id or self.currency_id)

    @api.depends('project_id', 'status', 'total_amount', 'total_amount_currency', 'currency_id', 'company_id')
    def _compute_recorded_cost(self):
        for expense in self:
            if expense.project_id and expense.status == 'approved':
                amount, currency = expense._get_effective_amount_and_currency()
                expense.recorded_cost = currency.round(amount) if currency else amount
            else:
                expense.recorded_cost = 0.0

    def _get_recorded_cost_in_currency(self, target_currency):
        """Return approved expense cost converted to target_currency (0.0 if not approved)."""
        self.ensure_one()
        if not self.project_id or self.status != 'approved':
            return 0.0
        amount, source_currency = self._get_effective_amount_and_currency()
        if source_currency and target_currency and source_currency != target_currency:
            company = self.company_id or self.project_id.company_id or self.env.company
            expense_date = self.date or fields.Date.context_today(self)
            return source_currency._convert(amount, target_currency, company, expense_date)
        return target_currency.round(amount) if target_currency else amount
