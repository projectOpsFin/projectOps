/** @odoo-module **/

import { Component, onMounted, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { useService } from "@web/core/utils/hooks";

import { FinanceDashboard } from "./finance_dashboard";
import { MemberDashboard } from "./member_dashboard";
import { OwnerDashboard } from "./owner_dashboard";
import { PmDashboard } from "./pm_dashboard";

export class ProjectopsHome extends Component {
    static template = "projectops_core.ProjectopsHome";
    static components = { OwnerDashboard, PmDashboard, FinanceDashboard, MemberDashboard };
    static props = {
        action: { type: Object, optional: true },
        actionId: { type: Number, optional: true },
        className: { type: String, optional: true },
        updateActionState: { type: Function, optional: true },
        globalState: { type: Object, optional: true },
    };

    setup() {
        this.action = useService("action");
        this.state = useState({
            loading: true,
            role: null,
        });

        this._redirectAdminToProjects = false;

        onWillStart(async () => {
            if (await user.hasGroup("base.group_system")) {
                this._redirectAdminToProjects = true;
                return;
            }
            this.state.role = await this._resolveHighestRole();
            this.state.loading = false;
        });

        onMounted(() => {
            if (this._redirectAdminToProjects) {
                this.action.doAction("projectops_core.action_projectops_projects", {
                    clearBreadcrumbs: true,
                });
            }
        });
    }

    async _resolveHighestRole() {
        if (await user.hasGroup("projectops_core.group_projectops_manager")) {
            return "owner";
        }
        if (await user.hasGroup("projectops_core.group_projectops_finance")) {
            return "finance";
        }
        if (await user.hasGroup("projectops_core.group_projectops_project_manager")) {
            return "pm";
        }
        if (await user.hasGroup("projectops_core.group_projectops_team_member")) {
            return "member";
        }
        return "none";
    }

    openProjects() {
        this.action.doAction("projectops_core.action_projectops_projects");
    }
}

registry.category("actions").add("projectops_core.home", ProjectopsHome);
