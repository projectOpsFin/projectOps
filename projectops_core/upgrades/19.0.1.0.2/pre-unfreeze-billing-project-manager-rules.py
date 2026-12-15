"""Allow the revised billing record rules to update during this upgrade."""


def migrate(cr, version):
    cr.execute(
        """
        UPDATE ir_model_data
           SET noupdate = FALSE
         WHERE module = 'projectops_core'
           AND name IN (
               'rule_projectops_invoice_project_manager_read',
               'rule_projectops_payment_project_manager_read'
           )
        """
    )
