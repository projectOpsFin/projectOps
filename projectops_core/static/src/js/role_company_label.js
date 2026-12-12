/** @odoo-module **/

import { onWillStart, useState } from "@odoo/owl";
import { user } from "@web/core/user";
import { patch } from "@web/core/utils/patch";
import { SwitchCompanyMenu } from "@web/webclient/switch_company_menu/switch_company_menu";

patch(SwitchCompanyMenu.prototype, {
    setup() {
        super.setup(...arguments);
        this.projectOpsRole = useState({ label: null });
        onWillStart(async () => {
            if (await user.hasGroup("projectops_core.group_projectops_manager")) {
                this.projectOpsRole.label = "Owner / Operations Manager";
            } else if (await user.hasGroup("projectops_core.group_projectops_finance")) {
                this.projectOpsRole.label = "Finance Officer";
            } else if (await user.hasGroup("projectops_core.group_projectops_project_manager")) {
                this.projectOpsRole.label = "Project Manager";
            } else if (await user.hasGroup("projectops_core.group_projectops_team_member")) {
                this.projectOpsRole.label = "Team Member";
            }
        });
    },
});
