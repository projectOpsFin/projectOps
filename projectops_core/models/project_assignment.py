# -*- coding: utf-8 -*-

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class ProjectopsAssignment(models.Model):
    _name = 'projectops.assignment'
    _description = 'ProjectOps Team Assignment'
    _inherit = ['mail.thread']
    _order = 'project_id, user_id'

    def _domain_user_id(self):
        group = self.env.ref('projectops_core.group_projectops_team_member', raise_if_not_found=False)
        if group:
            return [('share', '=', False), ('active', '=', True), ('all_group_ids', 'in', [group.id])]
        return [('share', '=', False), ('active', '=', True)]

    project_id = fields.Many2one(
        'project.project',
        string='Project',
        required=True,
        ondelete='cascade',
        index=True,
    )
    user_id = fields.Many2one(
        'res.users',
        string='Assigned User',
        required=True,
        domain=_domain_user_id,
        index=True,
        tracking=True,
    )
    project_role = fields.Selection(
        selection=[
            ('manager', 'Project Manager'),
            ('lead', 'Technical Lead'),
            ('member', 'Team Member'),
            ('consultant', 'Consultant'),
            ('qa', 'QA Specialist'),
        ],
        string='Project Role',
        required=True,
        default='member',
        tracking=True,
    )
    start_date = fields.Date(
        string='Assignment Start',
        tracking=True,
    )
    end_date = fields.Date(
        string='Assignment End',
        tracking=True,
    )
    project_start_date = fields.Date(
        related='project_id.start_date',
        string='Project Start Date',
    )
    project_end_date = fields.Date(
        related='project_id.end_date',
        string='Project End Date',
    )
    active = fields.Boolean(
        string='Active',
        default=True,
        tracking=True,
    )
    excluded_user_ids = fields.Many2many(
        'res.users',
        compute='_compute_excluded_user_ids',
        help='Users already assigned to the same project, excluded from selection.',
    )
    required_group_id = fields.Many2one(
        'res.groups',
        compute='_compute_required_group_id',
        help='Security group required for the selected project role.',
    )

    _unique_project_user = models.Constraint(
        'UNIQUE(project_id, user_id)',
        'A user cannot have duplicate assignment records for the same project.',
    )

    @api.depends('project_id', 'project_id.assignment_ids.user_id')
    def _compute_excluded_user_ids(self):
        """Exclude users already assigned (persisted or unsaved) to the same project."""
        Assignment = self.env['projectops.assignment'].sudo().with_context(active_test=False)
        for record in self:
            if not record.project_id:
                record.excluded_user_ids = False
                continue
            other_lines = record.project_id.sudo().with_context(active_test=False).assignment_ids.filtered(
                lambda a: a != record and a.user_id
            )
            persisted = Assignment.search([
                ('project_id', '=', record.project_id.id),
                ('id', 'not in', record.ids),
            ])
            record.excluded_user_ids = (other_lines | persisted).mapped('user_id')

    @api.depends('project_role')
    def _compute_required_group_id(self):
        pm_group = self.env.ref('projectops_core.group_projectops_project_manager', raise_if_not_found=False)
        member_group = self.env.ref('projectops_core.group_projectops_team_member', raise_if_not_found=False)
        for record in self:
            record.required_group_id = pm_group if record.project_role == 'manager' else member_group

    @api.onchange('project_role')
    def _onchange_project_role_clear_invalid_user(self):
        if (
            self.user_id
            and self.project_role == 'manager'
            and not self.user_id.sudo().has_group('projectops_core.group_projectops_project_manager')
        ):
            self.user_id = False

    @api.model
    def _validate_assignment_user_role(self, user, project_role):
        if not user:
            return
        user_sudo = user.sudo()
        if user_sudo.share or not user_sudo.active:
            raise ValidationError("Assigned user must be an active internal user.")
        if project_role == 'manager':
            if not user_sudo.has_group('projectops_core.group_projectops_project_manager'):
                raise ValidationError(
                    "Only users belonging to the Project Manager security group can be assigned as Project Manager."
                )
        elif not user_sudo.has_group('projectops_core.group_projectops_team_member'):
            raise ValidationError(
                "Only users belonging to the Team Member security group can be assigned to a project."
            )

    @api.constrains('user_id', 'project_role')
    def _check_assignment_user_role(self):
        for record in self:
            self._validate_assignment_user_role(record.user_id, record.project_role)

    @api.constrains('project_id', 'start_date', 'end_date')
    def _check_assignment_dates(self):
        for record in self:
            if record.project_id.start_date and record.start_date and record.start_date < record.project_id.start_date:
                raise ValidationError("The assignment start date cannot be earlier than the project start date.")
            if record.project_id.end_date and record.end_date and record.end_date > record.project_id.end_date:
                raise ValidationError("The assignment end date cannot be later than the project end date.")
            if record.start_date and record.end_date and record.end_date < record.start_date:
                raise ValidationError("The assignment end date cannot be earlier than its start date.")

    @api.constrains('project_id', 'user_id')
    def _check_duplicate_assignment(self):
        for record in self:
            duplicates = self.with_context(active_test=False).search([
                ('project_id', '=', record.project_id.id),
                ('user_id', '=', record.user_id.id),
                ('id', '!=', record.id),
            ])
            if duplicates:
                raise ValidationError("A user cannot have duplicate assignment records for the same project.")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('user_id'):
                user = self.env['res.users'].browse(vals['user_id'])
                self._validate_assignment_user_role(user, vals.get('project_role', 'member'))
            if vals.get('project_id') and vals.get('user_id'):
                existing = self.with_context(active_test=False).search([
                    ('project_id', '=', vals['project_id']),
                    ('user_id', '=', vals['user_id']),
                ])
                if existing:
                    raise ValidationError("A user cannot have duplicate assignment records for the same project.")
        records = super().create(vals_list)
        for record in records:
            if record.user_id and record.project_id and record.active:
                record.project_id.message_subscribe(partner_ids=[record.user_id.partner_id.id])
        records.mapped('project_id').sudo().flush_recordset(['assigned_user_ids', 'manager_user_ids'])
        return records

    def write(self, vals):
        if 'user_id' in vals or 'project_role' in vals:
            for record in self:
                u_id = vals.get('user_id', record.user_id.id)
                role = vals.get('project_role', record.project_role)
                if u_id:
                    self._validate_assignment_user_role(self.env['res.users'].browse(u_id), role)
        if vals.get('project_id') or vals.get('user_id'):
            for record in self:
                p_id = vals.get('project_id', record.project_id.id)
                u_id = vals.get('user_id', record.user_id.id)
                existing = self.with_context(active_test=False).search([
                    ('project_id', '=', p_id),
                    ('user_id', '=', u_id),
                    ('id', '!=', record.id),
                ])
                if existing:
                    raise ValidationError("A user cannot have duplicate assignment records for the same project.")
        affected_projects = self.mapped('project_id')
        res = super().write(vals)
        affected_projects |= self.mapped('project_id') #pyright: ignore[reportOperatorIssue]
        if 'active' in vals or 'user_id' in vals or 'project_id' in vals:
            for record in self:
                if not record.project_id or not record.user_id:
                    continue
                if record.active:
                    record.project_id.message_subscribe(partner_ids=[record.user_id.partner_id.id])
                elif record.user_id != record.project_id.owner_user_id:
                    record.project_id.message_unsubscribe(partner_ids=[record.user_id.partner_id.id])
        affected_projects.sudo().flush_recordset(['assigned_user_ids', 'manager_user_ids'])
        return res

    def unlink(self):
        affected_projects = self.mapped('project_id')
        to_unsubscribe = [
            (rec.project_id, rec.user_id.partner_id)
            for rec in self
            if rec.project_id and rec.user_id and rec.user_id != rec.project_id.owner_user_id
        ]
        res = super().unlink()
        for project, partner in to_unsubscribe:
            project.message_unsubscribe(partner_ids=[partner.id])
        affected_projects.sudo().flush_recordset(['assigned_user_ids', 'manager_user_ids'])
        return res
