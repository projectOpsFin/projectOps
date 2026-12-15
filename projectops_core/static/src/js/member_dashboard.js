/** @odoo-module **/

import { Component, onWillStart, useState } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";

const TASK_STATUS_CLASS = {
    todo: "is-todo",
    in_progress: "is-progress",
    done: "is-done",
    cancelled: "is-cancelled",
};

const SUBMISSION_STATUS_CLASS = {
    draft: "is-draft",
    submitted: "is-pending",
    approved: "is-approved",
    rejected: "is-rejected",
};

export class MemberDashboard extends Component {
    static template = "projectops_core.MemberDashboard";
    static props = {};

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({
            loading: true,
            error: null,
            data: null,
            submissionTab: "worklogs",
        });

        onWillStart(async () => {
            try {
                this.state.data = await this.orm.call(
                    "project.project",
                    "get_member_dashboard_data",
                    []
                );
            } catch (err) {
                this.state.error = err?.data?.message || err?.message || "Unable to load Team Member Dashboard.";
            } finally {
                this.state.loading = false;
            }
        });
    }

    get greetingLine() {
        const hour = new Date().getHours();
        const prefix = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
        const name = this.state.data?.user_name || "there";
        return `${prefix}, ${name}`;
    }

    get greetingPrefix() {
        const hour = new Date().getHours();
        return hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
    }

    get firstName() {
        return (this.state.data?.user_name || "there").trim().split(/\s+/)[0];
    }

    get userInitial() {
        const name = (this.state.data?.user_name || "U").trim();
        return name ? name[0].toUpperCase() : "U";
    }

    get dueSoonLabel() {
        const count = this.state.data?.due_soon_count || 0;
        if (!count) {
            return "No urgent tasks";
        }
        return count === 1 ? "1 due soon" : `${count} due soon`;
    }

    get taskRows() {
        return (this.state.data?.tasks || []).map((t) => ({
            ...t,
            statusClass: TASK_STATUS_CLASS[t.status] || "is-todo",
            progressClass: t.status === "done" ? "is-done" : "is-active",
        }));
    }

    get activeSubmissions() {
        const data = this.state.data;
        if (!data) {
            return [];
        }
        const rows = this.state.submissionTab === "worklogs"
            ? (data.worklog_submissions || [])
            : (data.expense_submissions || []);
        return rows.map((r) => ({
            ...r,
            statusClass: SUBMISSION_STATUS_CLASS[r.status] || "is-draft",
        }));
    }

    setSubmissionTab(tab) {
        this.state.submissionTab = tab;
    }

    openAllTasks() {
        this.action.doAction("projectops_core.action_projectops_tasks");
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

    logHours() {
        this.action.doAction({
            type: "ir.actions.act_window",
            name: "Log Hours",
            res_model: "account.analytic.line",
            views: [[false, "form"]],
            target: "current",
        });
    }

    submitExpense() {
        this.action.doAction({
            type: "ir.actions.act_window",
            name: "Submit Expense",
            res_model: "hr.expense",
            views: [[false, "form"]],
            target: "current",
        });
    }

    openRecord(resModel, resId) {
        if (!resModel || !resId) {
            return;
        }
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: resModel,
            res_id: resId,
            views: [[false, "form"]],
            target: "current",
        });
    }
}
