"""Allow the revised ProjectOps access rules to update during this upgrade."""


def migrate(cr, version):
    cr.execute(
        """
        UPDATE ir_model_data
           SET noupdate = FALSE
         WHERE module = 'projectops_core'
           AND name IN (
               'rule_projectops_worklog_manager_finance_read',
               'rule_projectops_worklog_manager_write',
               'rule_projectops_expense_manager_finance_read',
               'rule_projectops_expense_manager_write',
               'rule_projectops_approval_log_manager_finance'
           )
        """
    )
