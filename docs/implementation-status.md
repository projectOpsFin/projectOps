# ProjectOps Implementation Status

**Last reviewed:** 5 December 2026
**Repository:** Odoo 19 module `projectops_core`
**Status:** The planned core feature set through Billing, Payments, Dashboard, and Reporting is implemented in source. Installation, upgrade, and complete role-based acceptance remain separate verification tasks.

This document distinguishes source implementation from runtime verification. The presence of Python/XML and tests does not prove that the current database has been upgraded or that every scenario has passed in a live Odoo environment.

## Implemented backend

| Area | Current implementation | Main source |
|---|---|---|
| Customers | Extends `res.partner` with ProjectOps customer classification and project relationships | `models/res_partner.py` |
| Projects | Extends native `project.project` with ProjectOps identity, lifecycle, ownership, dates, financial calculations, health, dashboard data, and related-record links | `models/project_project.py` |
| Tasks | Extends native `project.task` with ProjectOps status/progress, assignee, deadlines, overdue behavior, and milestone integration | `models/project_task.py` |
| Milestones | Custom `projectops.milestone` model linked to projects and tasks | `models/project_milestone.py` |
| Assignments | Custom `projectops.assignment` model with role/date/active fields, uniqueness, and assignment behavior | `models/project_assignment.py` |
| Worklogs | Extends `account.analytic.line` with submission/review workflow, cost snapshots, and recorded-cost behavior | `models/account_analytic_line.py` |
| Expenses | Extends `hr.expense` with project fields, receipt requirements, workflow, recorded-cost behavior, and Finance-only mutation guard | `models/hr_expense.py` |
| Approval history | Immutable shared `projectops.approval.log` records for Worklog and Expense reviews; common reviewer authorization | `models/projectops_approval_log.py` |
| Invoices | Custom `projectops.invoice` model with guarded lifecycle, project-currency enforcement, payment totals/balance, overdue state, and reassignment protection after payment | `models/projectops_invoice.py` |
| Payments | Custom `projectops.payment` model linked to invoices, with validation and parent invoice recalculation after changes | `models/projectops_payment.py` |
| Security | ProjectOps groups, ACLs, record rules, reviewer checks, field restrictions, and server-side mutation protection | `security/`, model methods |
| Project indicators | Recorded cost, budgets, contribution, progress, health and portfolio data methods | `models/project_project.py` |

ProjectOps invoices and payments are operational billing records, not native Odoo Accounting documents. They do not provide accounting reconciliation or payment gateway integration.

## Implemented UI and navigation

| Area | Current UI |
|---|---|
| Customers | Dedicated partner list/search/action and menu; native partner form behavior is reused |
| Projects | ProjectOps list/search views inherit native Project views; the ProjectOps form inherits `project.edit_project` |
| Project workspace | Overview; Milestones & Tasks; Team; Worklogs; Expenses; Billing; Financial Summary; native Description and Settings remain available |
| Billing workspace | Project-level invoice list and billing totals, with invoice creation/opening through the existing `invoice_ids` relationship |
| Financial Summary | Existing computed costs, budget position, over-budget indicator, and estimated contribution; no duplicated view calculations |
| Delivery | Milestone, task, and assignment views embedded in project workspace and available through project-management navigation |
| Worklogs | List/search/form/action, submit/reset workflow, review wizard controls, read-only approval history, and Pending Worklogs queue |
| Expenses | List/search/form/action, review wizard, approval history, Pending Expenses queue, and Finance read-only presentation/guard |
| Billing and Payments | Invoice and Payment list/search/form views and actions; Billing and Payments menus under Financial Management; invoice form includes payment history |
| Reporting | Portfolio Dashboard (kanban/graph/pivot/list), Project Reports action, health and reporting filters, and printable Project Summary QWeb report |
| Navigation | Customer/Project management, Time & Expense, Financial Management, Approval Management, and Reporting menus |

The Financial Summary menu under Financial Management remains unconnected/deferred. The project-specific Financial Summary tab is implemented. Financial summary and commercial metrics use role restrictions in the model and views; source rules remain authoritative.

## Dashboard and reporting

The reporting views are defined in `views/reporting_views.xml`, and their actions and menu entries are included in the manifest/menu architecture. Dashboard and report views reuse project model data and calculations rather than introducing separate calculations in the UI. The printable report is defined by `report/project_summary_report.py` and `report/project_summary_report.xml` and is bound to `project.project`.

The current interface includes project/portfolio monitoring, project health indicators with explanations, analytical graph/pivot views, and the PDF Project Summary. Runtime rendering, data accuracy, and role-specific presentation still require acceptance in the target Odoo database.

## Security and role behavior

- Operations Managers retain cross-project operational and review access according to the configured groups and backend checks.
- Project Managers are scoped to projects they own or actively manage for reviewer and financial-record access, as implemented in record rules and shared reviewer authorization.
- Team Members retain operational access permitted by their role but do not receive invoice/payment access or financial summary field access solely by inheriting general membership.
- Finance Officers can manage project billing and payment records according to the billing ACLs, while expense mutation and review restrictions remain enforced by backend controls.
- Queue menu visibility is supplementary. Record rules, ACLs, and model methods remain the authorization boundary.

See `security/projectops_security.xml`, `security/ir.model.access.csv`, and the relevant model methods for exact behavior. Do not treat a hidden menu or readonly field as server-side authorization.

## Tests and verification status

Automated Odoo tests are present under `projectops_core/tests/`, including model, workflow, access-control, billing/payment, and reporting/health coverage. Historical test runs have occurred during individual implementation steps, but this status update did not execute the suite and does not assert a current integrated pass.

| Verification level | Current status |
|---|---|
| Source implementation | Core feature areas listed above are present in the repository |
| Static checks | Performed for individual implementation changes at the time; repeat against the current integrated branch before release |
| Module upgrade | No upgrade was performed as part of this documentation update; current integrated database state is not asserted here |
| End-to-end acceptance | Still needed across role types, menus, project workspace tabs, billing/payment flows, dashboard, and report rendering |

## Remaining delivery work

1. Verify a clean module installation and upgrade against the intended Odoo 19 environment/database.
2. Run the full automated test suite and record the exact command and results.
3. Perform role-based acceptance for Team Member, Project Manager, Finance Officer, and Operations Manager, including record visibility and mutation boundaries.
4. Exercise project setup through delivery, approvals, costs, invoicing, partial payment, dashboard monitoring, and report rendering.
5. Prepare reproducible environment/setup guidance, user guidance, demo data, and handover material.
6. Decide whether the Financial Summary menu has a distinct portfolio-level destination; it remains intentionally unconnected while the project form tab exists.

## Repository notes

The addon includes `models/`, `security/`, `views/`, `wizard/`, `report/`, `tests/`, `upgrades/`, and `static/src/js/`. The manifest declares Odoo dependencies, XML load order, and the assignment date field asset. The `data/` directory exists but currently has no listed tracked data files. Verify `__manifest__.py` for authoritative load order.

## Maintenance rule

Update this page when source functionality or verification status changes. State separately whether behavior is implemented, statically checked, module-upgraded, and exercised at runtime.

[Back to documentation index](README.md)
