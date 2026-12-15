/** @odoo-module **/

import { Component, onWillStart, useState } from "@odoo/owl";
import { formatCurrency } from "@web/core/currency";
import { useService } from "@web/core/utils/hooks";

const HEALTH_META = {
    green: { label: "Green", pillLabel: "Healthy", color: "#22a06b", pillClass: "is-green" },
    amber: { label: "Amber", pillLabel: "Monitor", color: "#f59e0b", pillClass: "is-amber" },
    red: { label: "Red", pillLabel: "At Risk", color: "#ef4444", pillClass: "is-red" },
    grey: { label: "Grey", pillLabel: "Inactive", color: "#cbd5e1", pillClass: "is-grey" },
};

const HEALTH_ORDER = ["red", "amber", "green", "grey"];

export class OwnerDashboard extends Component {
    static template = "projectops_core.OwnerDashboard";
    static props = {};

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({
            loading: true,
            error: null,
            data: null,
        });

        onWillStart(async () => {
            try {
                this.state.data = await this.orm.call(
                    "project.project",
                    "get_owner_dashboard_data",
                    []
                );
            } catch (err) {
                this.state.error = err?.data?.message || err?.message || "Unable to load Owner Dashboard.";
            } finally {
                this.state.loading = false;
            }
        });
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

    formatMoney(amount) {
        const value = Number(amount || 0);
        const currencyId = this.state.data?.currency_id;
        if (currencyId) {
            return formatCurrency(value, currencyId, { digits: [69, 0] });
        }
        return value.toLocaleString(undefined, { maximumFractionDigits: 0 });
    }

    formatPercent(value) {
        return `${Math.round(Number(value || 0))}%`;
    }

    get overdueTasksText() {
        const count = this.state.data?.overdue_tasks_count || 0;
        return count === 1
            ? "1 task is past its deadline."
            : `${count} tasks are past their deadlines.`;
    }

    get attentionProjectsText() {
        const count = this.state.data?.attention_projects_count || 0;
        return count === 1
            ? "1 project has warning indicators."
            : `${count} projects have warning indicators.`;
    }

    get unpaidInvoicesText() {
        const count = this.state.data?.unpaid_invoices_count || 0;
        const amount = this.formatMoney(this.state.data?.total_outstanding_balance);
        return count === 1
            ? `1 invoice with ${amount} outstanding.`
            : `${count} invoices with ${amount} outstanding.`;
    }

    get healthItems() {
        const data = this.state.data;
        if (!data) {
            return [];
        }
        const total = data.total_projects || 0;
        const byHealth = data.by_health || {};
        return ["green", "amber", "red", "grey"].map((key) => {
            const count = byHealth[key] || 0;
            const pct = total ? Math.round((count / total) * 100) : 0;
            return {
                key,
                label: HEALTH_META[key].label,
                color: HEALTH_META[key].color,
                count,
                pct,
            };
        });
    }

    get healthDonutStyle() {
        const data = this.state.data;
        const total = data?.total_projects || 0;
        if (!total) {
            return "background: conic-gradient(#e2e8f0 0% 100%);";
        }
        let cursor = 0;
        const stops = [];
        for (const item of this.healthItems) {
            if (!item.count) {
                continue;
            }
            const share = (item.count / total) * 100;
            const next = cursor + share;
            stops.push(`${item.color} ${cursor.toFixed(2)}% ${next.toFixed(2)}%`);
            cursor = next;
        }
        return `background: conic-gradient(${stops.join(", ")});`;
    }

    get portfolioRows() {
        const projects = this.state.data?.projects || [];
        return [...projects]
            .sort((a, b) => HEALTH_ORDER.indexOf(a.project_health) - HEALTH_ORDER.indexOf(b.project_health))
            .map((p) => {
                const meta = HEALTH_META[p.project_health] || HEALTH_META.grey;
                const progress = Math.max(0, Math.min(100, Math.round(p.progress || 0)));
                let progressClass = "bg-primary";
                if (p.project_health === "green") {
                    progressClass = "bg-success";
                } else if (p.project_health === "red") {
                    progressClass = "bg-danger";
                } else if (p.project_health === "amber") {
                    progressClass = "bg-warning";
                }
                return {
                    ...p,
                    progressInt: progress,
                    progressClass,
                    budgetUsageInt: Math.round(p.budget_utilization || 0),
                    healthLabel: meta.pillLabel,
                    healthPillClass: meta.pillClass,
                };
            });
    }

    get financialBars() {
        const data = this.state.data;
        if (!data) {
            return [];
        }
        const items = [
            {
                key: "costs",
                label: "Costs",
                value: data.total_recorded_project_cost || 0,
                barClass: "is-costs",
            },
            {
                key: "budget",
                label: "Budget",
                value: data.total_cost_budget || 0,
                barClass: "is-budget",
            },
            {
                key: "contribution",
                label: "Contribution",
                value: data.total_estimated_contribution || 0,
                barClass: "is-contribution",
            },
            {
                key: "balance_due",
                label: "Balance Due",
                value: data.total_outstanding_balance || 0,
                barClass: "is-balance",
            },
        ];
        const maxVal = Math.max(...items.map((i) => Math.max(0, i.value)), 1);
        return items.map((item) => {
            const positive = Math.max(0, item.value);
            const heightPct = positive > 0 ? Math.max(12, Math.round((positive / maxVal) * 100)) : 4;
            return {
                ...item,
                formattedCompact: this.formatMoney(item.value),
                heightStyle: `height: ${heightPct}%;`,
            };
        });
    }

    openPortfolioDashboard() {
        this.action.doAction("projectops_core.action_projectops_dashboard");
    }

    openAllProjects() {
        this.action.doAction("projectops_core.action_projectops_projects");
    }

    openOverdueTasks() {
        this.action.doAction({
            type: "ir.actions.act_window",
            name: "Overdue Tasks",
            res_model: "project.task",
            views: [[false, "list"], [false, "form"]],
            domain: [["project_id", "!=", false], ["is_overdue", "=", true]],
            target: "current",
        });
    }

    openAttentionProjects() {
        this.action.doAction({
            type: "ir.actions.act_window",
            name: "Projects Requiring Attention",
            res_model: "project.project",
            views: [[false, "list"], [false, "form"]],
            domain: [["project_health", "in", ["red", "amber"]]],
            target: "current",
        });
    }

    openUnpaidInvoices() {
        this.action.doAction({
            type: "ir.actions.act_window",
            name: "Unpaid Invoices",
            res_model: "projectops.invoice",
            views: [[false, "list"], [false, "form"]],
            domain: [["status", "in", ["issued", "partially_paid"]], ["outstanding_balance", ">", 0]],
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
}
