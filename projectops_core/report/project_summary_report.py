# -*- coding: utf-8 -*-

from odoo import api, models
from odoo.exceptions import AccessError


class ProjectSummaryReport(models.AbstractModel):
    _name = 'report.projectops_core.report_project_summary'
    _description = 'ProjectOps Printable Project Summary Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        user = self.env.user
        is_authorized = (
            user.has_group('projectops_core.group_projectops_project_manager')
            or user.has_group('projectops_core.group_projectops_finance')
        )
        if not is_authorized:
            raise AccessError(
                "Only Project Managers, Finance Officers, and Operations Managers can access the Project Summary Report."
            )

        docs = self.env['project.project'].browse(docids)
        docs.check_access('read')
        summaries = {project.id: project.get_project_dashboard_data() for project in docs}
        return {
            'doc_ids': docs.ids,
            'doc_model': 'project.project',
            'docs': docs,
            'summaries': summaries,
        }
