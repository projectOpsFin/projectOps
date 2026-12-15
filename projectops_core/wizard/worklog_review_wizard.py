
# -*- coding: utf-8 -*-

from odoo import fields, models
from odoo.exceptions import UserError


class ProjectopsWorklogReviewWizard(models.TransientModel):
    _name = 'projectops.worklog.review.wizard'
    _description = 'ProjectOps Worklog Review'

    worklog_id = fields.Many2one(
        'account.analytic.line',
        string='Worklog',
        required=True,
        readonly=True,
    )

    decision = fields.Selection(
        selection=[
            ('approved', 'Approve'),
            ('rejected', 'Reject'),
        ],
        required=True,
        readonly=True,
    )

    comment = fields.Text(string='Comment')

    def action_confirm(self):
        self.ensure_one()

        if not self.worklog_id:
            raise UserError(self.env._("Select a worklog to review."))

        if self.decision == 'approved':
            self.worklog_id.action_approve(comment=self.comment)

        elif self.decision == 'rejected':
            self.worklog_id.action_reject(comment=self.comment)

        else:
            raise UserError(
                self.env._("Select an approval or rejection decision.")
            )

        return {'type': 'ir.actions.act_window_close'}
