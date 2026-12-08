# -*- coding: utf-8 -*-

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError


class AccountAnalyticLine(models.Model):
    _inherit = 'account.analytic.line'

    hourly_rate_snapshot = fields.Monetary(
        string='Hourly Rate Snapshot',
        currency_field='currency_id',
        readonly=True,
        copy=False,
        default=0.0,
        groups='projectops_core.group_projectops_project_manager,projectops_core.group_projectops_finance',
        help='Historical hourly cost rate captured at creation/submission.',
    )
    recorded_cost = fields.Monetary(
        string='Recorded Labour Cost',
        currency_field='currency_id',
        compute='_compute_recorded_cost',
        store=True,
        compute_sudo=True,
        readonly=True,
        groups='projectops_core.group_projectops_project_manager,projectops_core.group_projectops_finance',
        help='Approved worklog labour cost (approved hours * hourly rate snapshot). Zero until approved.',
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
        index=True,
        help='Current submission and approval status of the worklog.',
    )
    approval_log_ids = fields.One2many(
        'projectops.approval.log',
        'worklog_id',
        string='Approval History',
        readonly=True,
        help='Chronological record of approval and rejection decisions for this worklog.',
    )
    projectops_can_review = fields.Boolean(
        string='Can Review ProjectOps Worklog',
        compute='_compute_projectops_can_review',
        readonly=True,
    )

    @api.depends_context('uid')
    @api.depends(
        'status', 'user_id', 'employee_id', 'employee_id.user_id',
        'project_id', 'project_id.owner_user_id', 'project_id.assignment_ids',
        'project_id.assignment_ids.user_id', 'project_id.assignment_ids.project_role',
        'project_id.assignment_ids.active',
    )
    def _compute_projectops_can_review(self):
        user = self.env.user
        for worklog in self:
            can_review = False
            submitter = worklog.user_id or worklog.employee_id.user_id
            if (
                worklog.status == 'submitted'
                and worklog.project_id
                and submitter != user
                and worklog.has_access('write')
            ):
                try:
                    self.env['projectops.approval.log']._check_reviewer_authorized(worklog.project_id)
                    can_review = True
                except AccessError:
                    pass
            worklog.projectops_can_review = can_review

    def action_open_review_wizard(self, decision=None):
        self.ensure_one()
        decision = decision or self.env.context.get('decision')
        if decision not in ('approved', 'rejected'):
            raise UserError("The review decision must be approved or rejected.")
        if not self.projectops_can_review:
            raise AccessError("You are not authorized to review this worklog.")
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Review Worklog"),
            'res_model': 'projectops.worklog.review.wizard',
            'view_mode': 'form',
            'view_id': self.env.ref('projectops_core.worklog_review_wizard_view_form').id,
            'target': 'new',
            'context': {
                **self.env.context,
                'default_worklog_id': self.id,
                'default_decision': decision,
            },
        }

    @api.constrains('unit_amount', 'project_id')
    def _check_worklog_hours_positive(self):
        for line in self:
            if line.project_id and line.unit_amount <= 0.0:
                raise ValidationError("Worklog hours must be strictly positive.")

    @api.constrains('name', 'project_id')
    def _check_worklog_description_not_empty(self):
        for line in self:
            if line.project_id and (not line.name or not line.name.strip()):
                raise ValidationError("Worklog description cannot be empty.")

    @api.constrains('project_id', 'task_id')
    def _check_worklog_task_same_project(self):
        for line in self:
            if line.project_id and line.task_id and line.task_id.project_id != line.project_id:
                raise ValidationError("The selected task must belong to the same project as the worklog.")

    @api.constrains('project_id', 'user_id')
    def _check_worklog_submitter_authorized(self):
        for line in self:
            if not line.project_id or not line.user_id:
                continue
            line._validate_submitter_on_project(line.user_id, line.project_id)

    def _validate_submitter_on_project(self, user, project):
        project_sudo = project.sudo()
        is_owner = project_sudo.owner_user_id == user
        is_assigned = user in project_sudo.assigned_user_ids
        is_pm = user.has_group('projectops_core.group_projectops_project_manager')
        if not (is_owner or is_assigned or is_pm):
            raise ValidationError("The submitter must be assigned to or authorized on the selected project.")

    @api.model
    def default_get(self, fields_list):
        defaults = super().default_get(fields_list)
        if 'employee_id' in fields_list and not defaults.get('employee_id'):
            employee = self.env['hr.expense']._ensure_employee_for_user(self.env.user)
            defaults['employee_id'] = employee.id
        if 'user_id' in fields_list and not defaults.get('user_id'):
            defaults['user_id'] = self.env.user.id
        return defaults

    @api.model_create_multi
    def create(self, vals_list):
        allow_snapshot = self.env.context.get('_projectops_allow_snapshot_write')
        allow_transition = self.env.context.get('_projectops_workflow_transition')
        is_manager = self.env.user.has_group('projectops_core.group_projectops_project_manager')
        cleaned_vals_list = []
        for vals in vals_list:
            vals_copy = dict(vals)
            if vals_copy.get('project_id'):
                if not allow_snapshot and 'hourly_rate_snapshot' in vals_copy:
                    raise UserError("Hourly rate snapshot is captured automatically and cannot be set manually.")
                if not allow_transition and vals_copy.get('status') not in (None, 'draft'):
                    raise UserError("New worklogs must start in Draft status.")
                if 'unit_amount' in vals_copy and (vals_copy['unit_amount'] is False or vals_copy['unit_amount'] <= 0.0):
                    raise ValidationError("Worklog hours must be strictly positive.")
                if 'name' in vals_copy and (not vals_copy['name'] or not str(vals_copy['name']).strip()):
                    raise ValidationError("Worklog description cannot be empty.")
                if not self.env.su and not is_manager:
                    project = self.env['project.project'].sudo().browse(vals_copy['project_id'])
                    if project.owner_user_id != self.env.user and self.env.user not in project.assigned_user_ids:
                        raise AccessError("You can only create worklogs on projects you are assigned to.")
                if 'user_id' not in vals_copy and not vals_copy.get('employee_id'):
                    vals_copy['user_id'] = self.env.user.id
                if not vals_copy.get('employee_id'):
                    submitter_id = vals_copy.get('user_id') or self.env.user.id
                    submitter = self.env['res.users'].sudo().browse(submitter_id)
                    vals_copy['employee_id'] = self.env['hr.expense']._ensure_employee_for_user(submitter).id
                    vals_copy.setdefault('user_id', submitter_id)
            cleaned_vals_list.append(vals_copy)

        records = super().create(cleaned_vals_list)
        if not allow_snapshot:
            for record in records.filtered('project_id'):
                submitter = record.user_id or record.employee_id.user_id
                rate = submitter._get_effective_hourly_cost() if submitter else (record.employee_id.sudo().hourly_cost or 0.0)
                record.sudo().with_context(_projectops_allow_snapshot_write=True).write({
                    'hourly_rate_snapshot': rate,
                })
        return records

    def write(self, vals):
        if not self.env.su:
            self.check_access('write')
        allow_snapshot = self.env.context.get('_projectops_allow_snapshot_write')
        allow_transition = self.env.context.get('_projectops_workflow_transition')

        project_lines = self.filtered('project_id')
        if project_lines:
            if not allow_snapshot and 'hourly_rate_snapshot' in vals:
                raise UserError("Hourly rate snapshot cannot be modified manually.")
            if 'unit_amount' in vals and (vals['unit_amount'] is False or vals['unit_amount'] <= 0.0):
                raise ValidationError("Worklog hours must be strictly positive.")
            if 'name' in vals and (not vals['name'] or not str(vals['name']).strip()):
                raise ValidationError("Worklog description cannot be empty.")
            if not allow_transition:
                if 'status' in vals:
                    raise UserError("Worklog status must be changed through workflow actions.")
                for record in project_lines:
                    if record.status != 'draft':
                        raise UserError("Only draft worklogs can be modified.")

        res = super().write(vals)
        if not allow_snapshot and ('user_id' in vals or 'employee_id' in vals):
            for record in project_lines:
                if record.status == 'draft':
                    submitter = record.user_id or record.employee_id.user_id
                    rate = submitter._get_effective_hourly_cost() if submitter else (record.employee_id.sudo().hourly_cost or 0.0)
                    record.sudo().with_context(_projectops_allow_snapshot_write=True).write({
                        'hourly_rate_snapshot': rate,
                    })
        return res

    @api.ondelete(at_uninstall=False)
    def _unlink_only_draft_worklogs(self):
        if not self.env.su:
            self.check_access('unlink')
        for record in self.filtered('project_id'):
            if record.status != 'draft':
                raise UserError("Only draft worklogs can be deleted.")

    def action_submit(self):
        self.check_access('write')
        is_manager = self.env.user.has_group('projectops_core.group_projectops_project_manager')
        for worklog in self:
            if not worklog.project_id:
                raise ValidationError("A project is required to submit a worklog.")
            if worklog.status != 'draft':
                raise UserError("Only draft worklogs can be submitted.")
            submitter = worklog.user_id or worklog.employee_id.user_id
            if not is_manager and submitter != self.env.user:
                raise AccessError("You can only submit your own worklogs.")
            if worklog.unit_amount <= 0.0:
                raise ValidationError("Worklog hours must be strictly positive.")
            if not worklog.name or not worklog.name.strip():
                raise ValidationError("Worklog description cannot be empty.")
            if not worklog.task_id:
                raise ValidationError("A task is required to submit a worklog.")
            if worklog.task_id and worklog.task_id.project_id != worklog.project_id:
                raise ValidationError("The selected task must belong to the same project as the worklog.")
            if submitter:
                worklog._validate_submitter_on_project(submitter, worklog.project_id)

            rate = submitter._get_effective_hourly_cost() if submitter else (worklog.employee_id.sudo().hourly_cost or 0.0)
            worklog.sudo().with_context(
                _projectops_workflow_transition=True,
                _projectops_allow_snapshot_write=True,
            ).write({
                'status': 'submitted',
                'hourly_rate_snapshot': rate,
            })

    def _review_worklogs(self, decision, comment=False):
        self.check_access('write')
        approval_log = self.env['projectops.approval.log']
        for worklog in self:
            if not worklog.project_id:
                raise ValidationError("A project is required to review a worklog.")
            approval_log._check_reviewer_authorized(worklog.project_id)
            if worklog.status != 'submitted':
                raise UserError(f"Only submitted worklogs can be {decision}.")
            submitter = worklog.user_id or worklog.employee_id.user_id
            if submitter == self.env.user:
                raise UserError("Users cannot approve or reject their own worklogs.")

            worklog.sudo().with_context(_projectops_workflow_transition=True).write({
                'status': decision,
            })
            approval_log.sudo().create({
                'approver_user_id': self.env.user.id,
                'worklog_id': worklog.id,
                'decision': decision,
                'comment': comment or False,
            })

    def action_approve(self, comment=False):
        """Approve submitted worklogs and record approval history."""
        self._review_worklogs('approved', comment=comment)

    def action_reject(self, comment=False):
        """Reject submitted worklogs and record rejection history."""
        self._review_worklogs('rejected', comment=comment)

    def action_reset_to_draft(self):
        """Reset rejected worklogs back to draft for editing and resubmission."""
        self.check_access('read')
        approval_log = self.env['projectops.approval.log']
        for worklog in self:
            if not worklog.project_id:
                raise ValidationError("A project is required to reset a worklog.")
            if worklog.status == 'approved':
                raise UserError("Approved worklogs are permanently locked and cannot be reset to draft.")
            if worklog.status != 'rejected':
                raise UserError("Only rejected worklogs can be reset to draft.")
            submitter = worklog.user_id or worklog.employee_id.user_id
            if submitter != self.env.user:
                approval_log._check_reviewer_authorized(worklog.project_id)

            worklog.sudo().with_context(_projectops_workflow_transition=True).write({
                'status': 'draft',
            })

    @api.depends('project_id', 'unit_amount', 'hourly_rate_snapshot', 'status', 'currency_id', 'company_id')
    def _compute_recorded_cost(self):
        for line in self:
            if line.project_id and line.status == 'approved':
                raw_cost = (line.unit_amount or 0.0) * (line.hourly_rate_snapshot or 0.0)
                currency = line.currency_id or line.company_id.currency_id
                line.recorded_cost = currency.round(raw_cost) if currency else raw_cost
            else:
                line.recorded_cost = 0.0

    def _get_recorded_cost_in_currency(self, target_currency):
        """Return approved worklog cost converted to target_currency (0.0 if not approved)."""
        self.ensure_one()
        if not self.project_id or self.status != 'approved':
            return 0.0
        cost = self.recorded_cost
        source_currency = self.currency_id or self.company_id.currency_id
        if source_currency and target_currency and source_currency != target_currency:
            company = self.company_id or self.project_id.company_id or self.env.company
            cost_date = self.date or fields.Date.context_today(self)
            return source_currency._convert(cost, target_currency, company, cost_date)
        return target_currency.round(cost) if target_currency else cost
