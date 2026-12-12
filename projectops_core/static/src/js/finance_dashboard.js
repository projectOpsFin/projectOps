/** @odoo-module **/

import { Component, onWillStart, useState } from "@odoo/owl";
import { formatCurrency } from "@web/core/currency";
import { useService } from "@web/core/utils/hooks";

const STATUS_META = {
    paid: { label: "Paid", color: "#22a06b", pillClass: "is-green" },
    partially_paid: { label: "Partially Paid", color: "#f59e0b", pillClass: "is-amber" },
    unpaid: { label: "Unpaid", color: "#3b82f6", pillClass: "is-blue" },
    issued: { label: "Unpaid", color: "#3b82f6", pillClass: "is-blue" },
    overdue: { label: "Overdue", color: "#ef4444", pillClass: "is-red" },
};

const PERIOD_OPTIONS = [
    { key: "this_month", label: "This Month" },
    { key: "this_quarter", label: "This Quarter" },
    { key: "this_year", label: "This Year" },
    { key: "all", label: "All Time" },
];

export class FinanceDashboard extends Component {
    static template = "projectops_core.FinanceDashboard";
    static props = {};

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.periodOptions = PERIOD_OPTIONS;
        this.state = useState({
            loading: true,
            error: null,
            period: "this_month",
            data: null,
        });

        onWillStart(async () => {
            await this.loadData();
        });
    }

    async loadData() {
        this.state.loading = true;
        this.state.error = null;
        try {
            this.state.data = await this.orm.call(
                "project.project",
                "get_finance_dashboard_data",
                [this.state.period]
            );
        } catch (err) {
            this.state.error = err?.data?.message || err?.message || "Unable to load Finance Dashboard.";
        } finally {
            this.state.loading = false;
        }
    }

    async onPeriodChange(ev) {
        this.state.period = ev.target.value;
        await this.loadData();
    }

    get greetingPrefix() {
        const hour = new Date().getHours();
        return hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
    }

    get firstName() {
        return (this.state.data?.user_name || "there").trim().split(/\s+/)[0];
    }

    formatMoney(amount, currencyId = null) {
        const value = Number(amount || 0);
        const cid = currencyId || this.state.data?.currency_id;
        if (cid) {
            return formatCurrency(value, cid, { digits: [69, 0] });
        }
        return value.toLocaleString(undefined, { maximumFractionDigits: 0 });
    }

    get statusItems() {
        const data = this.state.data;
        if (!data) {
            return [];
        }
        const total = data.total_invoices_count || 0;
        const counts = data.status_counts || {};
        return ["paid", "partially_paid", "unpaid", "overdue"].map((key) => {
            const count = counts[key] || 0;
            const pct = total ? ((count / total) * 100).toFixed(1) : "0.0";
            return {
                key,
                label: STATUS_META[key].label,
                color: STATUS_META[key].color,
                count,
                pct,
            };
        });
    }

    get statusDonutStyle() {
        const total = this.state.data?.total_invoices_count || 0;
        if (!total) {
            return "background: conic-gradient(#e2e8f0 0% 100%);";
        }
        let cursor = 0;
        const stops = [];
        for (const item of this.statusItems) {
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

    get recentInvoicesRows() {
        const rows = this.state.data?.recent_invoices || [];
        return rows.map((inv) => {
            const meta = STATUS_META[inv.status] || STATUS_META.unpaid;
            return {
                ...inv,
                statusLabel: meta.label,
                statusPillClass: meta.pillClass,
            };
        });
    }

    createInvoice() {
        this.action.doAction({
            type: "ir.actions.act_window",
            name: "Create Invoice",
            res_model: "projectops.invoice",
            views: [[false, "form"]],
            target: "current",
        });
    }

    registerPayment() {
        this.action.doAction({
            type: "ir.actions.act_window",
            name: "Register Payment",
            res_model: "projectops.payment",
            views: [[false, "form"]],
            target: "current",
        });
    }

    openPayments() {
        this.action.doAction("projectops_core.action_projectops_payments");
    }

    openAllInvoices() {
        this.action.doAction("projectops_core.action_projectops_invoices");
    }

    openOverdueInvoices() {
        this.action.doAction({
            type: "ir.actions.act_window",
            name: "Overdue Invoices",
            res_model: "projectops.invoice",
            views: [[false, "list"], [false, "form"]],
            domain: [["is_overdue", "=", true]],
            target: "current",
        });
    }

    openProjectFinancials() {
        this.action.doAction("projectops_core.action_projectops_project_reports");
    }

    openInvoice(invoiceId) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "projectops.invoice",
            res_id: invoiceId,
            views: [[false, "form"]],
            target: "current",
        });
    }

    openPayment(paymentId) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "projectops.payment",
            res_id: paymentId,
            views: [[false, "form"]],
            target: "current",
        });
    }
}
