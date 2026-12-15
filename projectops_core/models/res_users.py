# -*- coding: utf-8 -*-

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class ResUsers(models.Model):
    _inherit = 'res.users'

    hourly_cost_currency_id = fields.Many2one(
        'res.currency',
        string='Hourly Rate Currency',
        related='company_id.currency_id',
        readonly=True,
    )
    hourly_cost_rate = fields.Monetary(
        string='Hourly Cost Rate',
        currency_field='hourly_cost_currency_id',
        default=0.0,
        groups='projectops_core.group_projectops_project_manager,projectops_core.group_projectops_finance',
        help="User's applicable hourly cost rate synced with hr.employee.hourly_cost when an employee record exists.",
    )

    _check_hourly_cost_rate_non_negative = models.Constraint(
        'CHECK(hourly_cost_rate >= 0)',
        'Hourly cost rate must be non-negative.',
    )

    @api.constrains('hourly_cost_rate')
    def _check_hourly_cost_rate_value(self):
        for user in self:
            if user.hourly_cost_rate < 0.0:
                raise ValidationError("Hourly cost rate must be non-negative.")

    def _get_effective_hourly_cost(self):
        """Return hr.employee.hourly_cost if set, otherwise fallback to res.users.hourly_cost_rate."""
        self.ensure_one()
        user_sudo = self.sudo()
        if user_sudo.employee_id and user_sudo.employee_id.hourly_cost:
            return user_sudo.employee_id.hourly_cost
        return user_sudo.hourly_cost_rate or 0.0

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('hourly_cost_rate', 0.0) < 0.0:
                raise ValidationError("Hourly cost rate must be non-negative.")
        records = super().create(vals_list)
        for user in records:
            if user.hourly_cost_rate and user.sudo().employee_id:
                user.sudo().employee_id.hourly_cost = user.hourly_cost_rate
        records._ensure_projectops_home_action()
        return records

    def write(self, vals):
        if 'hourly_cost_rate' in vals and vals.get('hourly_cost_rate', 0.0) < 0.0:
            raise ValidationError("Hourly cost rate must be non-negative.")
        res = super().write(vals)
        if 'hourly_cost_rate' in vals and not self.env.context.get('_projectops_syncing_hourly_cost'):
            for user in self:
                if user.sudo().employee_id:
                    user.sudo().employee_id.with_context(_projectops_syncing_hourly_cost=True).hourly_cost = user.hourly_cost_rate
        if any(k in vals for k in ('group_ids', 'groups_id', 'share')) and not self.env.context.get('_projectops_assigning_home_action'):
            self._ensure_projectops_home_action()
        return res

    def _ensure_projectops_home_action(self):
        """Set Apps as Home Action for Odoo admins and ProjectOps Home for ProjectOps users."""
        home_action = self.env.ref('projectops_core.action_projectops_home', raise_if_not_found=False)
        apps_action = self.env.ref('base.open_module_tree', raise_if_not_found=False)
        member_group = self.env.ref('projectops_core.group_projectops_team_member', raise_if_not_found=False)
        system_group = self.env.ref('base.group_system', raise_if_not_found=False)
        discuss_action = self.env.ref('mail.action_discuss', raise_if_not_found=False)
        if not home_action or not member_group:
            return

        users_sudo = self.sudo()
        if system_group and apps_action:
            admin_targets = users_sudo.filtered(
                lambda u: not u.share
                and system_group in u.all_group_ids
                and (
                    not u.action_id
                    or u.action_id.id == home_action.id
                    or (discuss_action and u.action_id.id == discuss_action.id)
                )
            )
            if admin_targets:
                admin_targets.with_context(_projectops_assigning_home_action=True).write({'action_id': apps_action.id})

        targets = users_sudo.filtered(
            lambda u: (not u.action_id or (discuss_action and u.action_id.id == discuss_action.id))
            and not u.share
            and member_group in u.all_group_ids
            and (not system_group or system_group not in u.all_group_ids)
        )
        if targets:
            targets.with_context(_projectops_assigning_home_action=True).write({'action_id': home_action.id})

    @api.model
    def _assign_projectops_home_action(self):
        """Data-hook helper to assign Home Actions to existing ProjectOps and admin users."""
        home_action = self.env.ref('projectops_core.action_projectops_home', raise_if_not_found=False)
        member_group = self.env.ref('projectops_core.group_projectops_team_member', raise_if_not_found=False)
        if not home_action or not member_group:
            return
        discuss_action = self.env.ref('mail.action_discuss', raise_if_not_found=False)
        domain = [('share', '=', False), '|', ('action_id', '=', False), ('action_id', '=', home_action.id)]
        if discuss_action:
            domain = [('share', '=', False), '|', ('action_id', '=', False), '|', ('action_id', '=', home_action.id), ('action_id', '=', discuss_action.id)]
        users = self.sudo().search(domain)
        users._ensure_projectops_home_action()


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    @api.constrains('hourly_cost')
    def _check_hourly_cost_non_negative(self):
        for employee in self:
            if employee.hourly_cost < 0.0:
                raise ValidationError("Hourly cost rate must be non-negative.")

    def write(self, vals):
        if 'hourly_cost' in vals and vals.get('hourly_cost', 0.0) < 0.0:
            raise ValidationError("Hourly cost rate must be non-negative.")
        res = super().write(vals)
        if 'hourly_cost' in vals and not self.env.context.get('_projectops_syncing_hourly_cost'):
            for employee in self:
                if employee.user_id:
                    employee.user_id.sudo().with_context(_projectops_syncing_hourly_cost=True).hourly_cost_rate = employee.hourly_cost
        return res
