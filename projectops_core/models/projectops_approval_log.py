# -*- coding: utf-8 -*-

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError


class ProjectopsApprovalLog(models.Model):
    _name = 'projectops.approval.log'
    _description = 'ProjectOps Approval Log'
    _order = 'decided_at desc, id desc'

    approver_user_id = fields.Many2one(
        'res.users',
        string='Approver',
        required=True,
        ondelete='restrict',
        index=True,
        help='User who made the approval or rejection decision.',
    )
    worklog_id = fields.Many2one(
        'account.analytic.line',
        string='Worklog',
        ondelete='cascade',
        index=True,
        help='Related worklog (mutually exclusive with expense).',
    )
    expense_id = fields.Many2one(
        'hr.expense',
        string='Expense',
        ondelete='cascade',
        index=True,
        help='Related expense (mutually exclusive with worklog).',
    )
    project_id = fields.Many2one(
        'project.project',
        string='Project',
        compute='_compute_project_id',
        store=True,
        index=True,
        help='Project associated with the reviewed worklog or expense.',
    )
    decision = fields.Selection(
        selection=[
            ('approved', 'Approved'),
            ('rejected', 'Rejected'),
        ],
        string='Decision',
        required=True,
        index=True,
        help='Approval decision recorded for the submission.',
    )
    decided_at = fields.Datetime(
        string='Decided At',
        required=True,
        default=fields.Datetime.now,
        help='Timestamp when the decision was recorded.',
    )
    comment = fields.Text(
        string='Comment',
        help='Optional approval or rejection comment.',
    )

    _check_exactly_one_target = models.Constraint(
        'CHECK((worklog_id IS NOT NULL AND expense_id IS NULL) OR (worklog_id IS NULL AND expense_id IS NOT NULL))',
        'Each approval log entry must refer to exactly one worklog or one expense, not both.',
    )

    @api.depends('worklog_id.project_id', 'expense_id.project_id')
    def _compute_project_id(self):
        for log in self:
            if log.worklog_id:
                log.project_id = log.worklog_id.project_id
            elif log.expense_id:
                log.project_id = log.expense_id.project_id
            else:
                log.project_id = False

    @api.constrains('worklog_id', 'expense_id')
    def _check_single_target_record(self):
        for log in self:
            has_worklog = bool(log.worklog_id)
            has_expense = bool(log.expense_id)
            if has_worklog == has_expense:
                raise ValidationError(
                    "Each approval log entry must refer to exactly one worklog or one expense, not both."
                )
            if has_worklog and not log.worklog_id.project_id:
                raise ValidationError("Approval logs for worklogs require a project-linked worklog.")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            has_worklog = bool(vals.get('worklog_id'))
            has_expense = bool(vals.get('expense_id'))
            if has_worklog == has_expense:
                raise ValidationError(
                    "Each approval log entry must refer to exactly one worklog or one expense, not both."
                )
        return super().create(vals_list)

    def write(self, vals):
        raise UserError("Approval history records are immutable and cannot be modified.")

    @api.ondelete(at_uninstall=False)
    def _prevent_unlink(self):
        if not self.env.context.get('_projectops_allow_cascade_unlink'):
            raise UserError("Approval history records are immutable and cannot be deleted.")

    @api.model
    def _check_reviewer_authorized(self, project):
        """Ensure the current user can approve or reject submissions on the given project."""
        user = self.env.user
        if user.has_group('projectops_core.group_projectops_manager'):
            return
        if not user.has_group('projectops_core.group_projectops_project_manager'):
            raise AccessError("Only Project Managers or Operations Managers can review submissions.")
        if project.sudo().owner_user_id == user:
            return
        is_assigned_manager = bool(self.env['projectops.assignment'].sudo().search_count([
            ('project_id', '=', project.id),
            ('user_id', '=', user.id),
            ('project_role', '=', 'manager'),
            ('active', '=', True),
        ]))
        if not is_assigned_manager:
            raise AccessError("Project Managers can only review submissions on projects they own or manage.")
