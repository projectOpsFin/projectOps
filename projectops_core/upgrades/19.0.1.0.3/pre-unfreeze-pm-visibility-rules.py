"""Allow the revised Project Manager visibility record rules to update during this upgrade."""


def migrate(cr, version):
    cr.execute(
        """
        UPDATE ir_model_data
           SET noupdate = FALSE
         WHERE module = 'projectops_core'
           AND name IN (
               'rule_projectops_project_project_manager',
               'rule_projectops_assignment_manager',
               'rule_projectops_milestone_manager',
               'rule_projectops_task_manager'
           )
        """
    )
