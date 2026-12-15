# -*- coding: utf-8 -*-

from odoo import fields, models
from odoo.exceptions import UserError


class ProjectopsExpenseReviewWizard(models.TransientModel):
    _name = 'projectops.expense.review.wizard'
    _description = 'ProjectOps Expense Review'

    expense_id = fields.Many2one(
        'hr.expense',
        string='Expense',
        required=True,
        readonly=True,
    )
    decision = fields.Selection(
        selection=[('approved', 'Approve'), ('rejected', 'Reject')],
        required=True,
        readonly=True,
    )
    comment = fields.Text(string='Comment')

    def action_confirm(self):
        self.ensure_one()
        if not self.expense_id:
            raise UserError(self.env._("Select an expense to review."))
        if self.decision == 'approved':
            self.expense_id.action_approve(comment=self.comment)
        elif self.decision == 'rejected':
            self.expense_id.action_reject(comment=self.comment)
        else:
            raise UserError(self.env._("Select an approval or rejection decision."))
        return {'type': 'ir.actions.act_window_close'}
