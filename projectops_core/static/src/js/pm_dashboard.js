/** @odoo-module **/

import { Component, onWillStart, useState } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";

const PM_HEALTH_META = {
    green: { label: "On Track", pillClass: "is-green" },
    amber: { label: "At Risk", pillClass: "is-amber" },
    red: { label: "Critical", pillClass: "is-red" },
    grey: { label: "Inactive", pillClass: "is-grey" },
};

const FILTER_CYCLE = ["all", "green", "amber", "red"];
const SORT_CYCLE = ["deadline", "progress", "name"];

export class PmDashboard extends Component {
    static template = "projectops_core.PmDashboard";
    static props = {};

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({
            loading: true,
            error: null,
            data: null,
            searchQuery: "",
            healthFilter: "all",
            sortBy: "deadline",
            approvalTab: "worklogs",
        });

        onWillStart(async () => {
            await this.loadData();
        });
    }

    async loadData() {
        try {
            this.state.data = await this.orm.call(
                "project.project",
                "get_pm_dashboard_data",
                []
            );
        } catch (err) {
            this.state.error = err?.data?.message || err?.message || "Unable to load Project Manager Dashboard.";
        } finally {
            this.state.loading = false;
        }
    }

    get greetingPrefix() {
        const hour = new Date().getHours();
        if (hour < 12) {
            return "Good morning";
        }
        if (hour < 18) {
            return "Good afternoon";
        }
        return "Good evening";
    }

    get firstName() {
        return (this.state.data?.user_name || "there").trim().split(/\s+/)[0];
    }

    get filterLabel() {
        if (this.state.healthFilter === "all") {
            return "Filters";
        }
        return `Filter: ${PM_HEALTH_META[this.state.healthFilter]?.label || this.state.healthFilter}`;
    }

    get sortLabel() {
        if (this.state.sortBy === "deadline") {
            return "Sort: Deadline";
        }
        if (this.state.sortBy === "progress") {
            return "Sort: Progress";
        }
        return "Sort: Name";
    }

    cycleFilter() {
        const idx = FILTER_CYCLE.indexOf(this.state.healthFilter);
        this.state.healthFilter = FILTER_CYCLE[(idx + 1) % FILTER_CYCLE.length];
    }

    cycleSort() {
        const idx = SORT_CYCLE.indexOf(this.state.sortBy);
        this.state.sortBy = SORT_CYCLE[(idx + 1) % SORT_CYCLE.length];
    }

    onSearchInput(ev) {
        this.state.searchQuery = ev.target.value || "";
    }

    setApprovalTab(tab) {
        this.state.approvalTab = tab;
    }

    formatShortDate(isoDate) {
        if (!isoDate) {
            return "-";
        }
        const parts = String(isoDate).split("-");
        if (parts.length !== 3) {
            return isoDate;
        }
        const dt = new Date(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]));
        return dt.toLocaleDateString("en-US", { month: "short", day: "2-digit" });
    }

    get filteredProjects() {
        const projects = this.state.data?.projects || [];
        const query = this.state.searchQuery.trim().toLowerCase();
        const healthFilter = this.state.healthFilter;
        const sortBy = this.state.sortBy;

        return projects
            .filter((p) => {
                if (healthFilter !== "all" && p.project_health !== healthFilter) {
                    return false;
                }
                if (query) {
                    const hay = `${p.project_code || ""} ${p.name || ""} ${p.customer_name || ""}`.toLowerCase();
                    if (!hay.includes(query)) {
                        return false;
                    }
                }
                return true;
            })
            .sort((a, b) => {
                if (sortBy === "progress") {
                    return (b.progress || 0) - (a.progress || 0);
                }
                if (sortBy === "name") {
                    return (a.name || "").localeCompare(b.name || "");
                }
                const da = a.end_date || "9999-12-31";
                const db = b.end_date || "9999-12-31";
                return da.localeCompare(db);
            })
            .map((p) => {
                const meta = PM_HEALTH_META[p.project_health] || PM_HEALTH_META.grey;
                const progressInt = Math.max(0, Math.min(100, Math.round(p.progress || 0)));
                return {
                    ...p,
                    progressInt,
                    deadlineLabel: this.formatShortDate(p.end_date),
                    healthLabel: meta.label,
                    healthPillClass: meta.pillClass,
                };
            });
    }

    get workloadBars() {
        const items = this.state.data?.weekly_workload || [];
        const maxHours = Math.max(...items.map((i) => i.hours || 0), 1);
        return items.map((item) => {
            const hrs = Number(item.hours || 0);
            const heightPct = hrs > 0 ? Math.max(10, Math.round((hrs / maxHours) * 100)) : 4;
            return {
                ...item,
                heightStyle: `height: ${heightPct}%;`,
            };
        });
    }

    get workloadYAxis() {
        const items = this.state.data?.weekly_workload || [];
        const maxHours = Math.max(...items.map((i) => i.hours || 0), 0);
        const top = maxHours > 0 ? Math.ceil(maxHours / 5) * 5 : 15;
        return [top, Math.round((top * 2) / 3), Math.round(top / 3), 0];
    }

    get activeApprovals() {
        if (!this.state.data) {
            return [];
        }
        return this.state.approvalTab === "expenses"
            ? this.state.data.pending_expenses || []
            : this.state.data.pending_worklogs || [];
    }

    newProject() {
        this.action.doAction({
            type: "ir.actions.act_window",
            name: "New Project",
            res_model: "project.project",
            views: [[false, "form"]],
            target: "current",
        });
    }

    newTask() {
        this.action.doAction({
            type: "ir.actions.act_window",
            name: "Create Task",
            res_model: "project.task",
            views: [[false, "form"]],
            target: "current",
        });
    }

    openProject(projectId) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "project.project",
            res_id: projectId,
            views: [[false, "form"]],
            target: "current",
        });
    }

    openAllMilestones() {
        const ids = this.state.data?.managed_project_ids || [];
        this.action.doAction({
            type: "ir.actions.act_window",
            name: "Upcoming Milestones",
            res_model: "projectops.milestone",
            views: [[false, "list"], [false, "form"]],
            domain: [["project_id", "in", ids]],
            target: "current",
        });
    }

    openMilestone(milestoneId) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "projectops.milestone",
            res_id: milestoneId,
            views: [[false, "form"]],
            target: "current",
        });
    }

    openAttentionTasks() {
        const ids = this.state.data?.managed_project_ids || [];
        this.action.doAction({
            type: "ir.actions.act_window",
            name: "Tasks Requiring Attention",
            res_model: "project.task",
            views: [[false, "list"], [false, "form"]],
            domain: [["project_id", "in", ids], ["status", "not in", ["done", "cancelled"]]],
            target: "current",
        });
    }

    openTask(taskId) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "project.task",
            res_id: taskId,
            views: [[false, "form"]],
            target: "current",
        });
    }

    async reviewApproval(recordId) {
        const model = this.state.approvalTab === "expenses"
            ? "hr.expense"
            : "account.analytic.line";
        const wizardAction = await this.orm.call(model, "action_open_review_wizard", [[recordId]]);
        if (wizardAction) {
            await this.action.doAction(wizardAction, {
                onClose: async () => {
                    await this.loadData();
                },
            });
        }
    }
}
