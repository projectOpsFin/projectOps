# ProjectOps Implementation Status

**Last reviewed:** 4 December 2026
**Repository:** Odoo 19 module `projectops_core`
**Status:** Core backend is implemented; operational UI is in progress. This page reflects source inspection, not a claim that every feature has been runtime-tested in the current database.

This document tracks implemented source separately from runtime verification and remaining UI work. Python/XML presence means implemented in the repository; it does not by itself prove successful installation, upgrade, or role-based runtime behavior.

## Implemented backend

| Area | Current implementation | Main source |
|---|---|---|
| Customers | Extends `res.partner`; ProjectOps customer classification and project links | `models/res_partner.py` |
| Projects | Extends native `project.project`; lifecycle, customer/owner, dates, financial inputs, computed progress/cost/budget/health values, and links to related records | `models/project_project.py` |
| Tasks | Extends native `project.task`; ProjectOps task status/progress, assignee, deadline/overdue and milestone integration | `models/project_task.py` |
| Milestones | Custom `projectops.milestone` model with project and task relationships | `models/project_milestone.py` |
| Assignments | Custom `projectops.assignment` model with project/user/role/date/active data and uniqueness enforcement | `models/project_assignment.py` |
| Worklogs | Extends `account.analytic.line`; submission/review states, hourly-rate snapshot and recorded cost | `models/account_analytic_line.py` |
| Expenses | Extends `hr.expense`; ProjectOps project/category/receipt/status, review and recorded cost behavior | `models/hr_expense.py` |
| Approval history | Shared immutable `projectops.approval.log` records for worklog and expense decisions | `models/projectops_approval_log.py` |
| Billing and payments | Custom `projectops.invoice` and `projectops.payment` models; these are not native accounting invoices/payments | `models/projectops_invoice.py`, `models/projectops_payment.py` |
| Security | Groups, ACLs, record rules, field restrictions, reviewer checks, and Finance-only expense mutation guard | `security/`, model methods |
| Reporting data | Project and portfolio dashboard data methods and health indicators | `models/project_project.py` |
| Printable report | Project summary QWeb report | `report/project_summary_report.py`, `report/project_summary_report.xml` |

The shared reviewer policy allows Operations Managers to review across projects and Project Managers to review projects they own or actively manage. Self-review is blocked; review methods accept submitted records only. Finance expense read-only behavior is enforced server-side.

## Implemented UI and navigation

| Area | Current UI |
|---|---|
| Customers | Dedicated partner list/search, action, and menu; native partner form is reused |
| Projects | ProjectOps list/search inherits native Project views; ProjectOps form inherits native `project.edit_project` |
| Project workspace | Overview, Milestones & Tasks, Team, Worklogs, Expenses, and Financial Summary pages; native Description and Settings remain available |
| Project cost and budget summary | Financial Summary tab reads the existing computed cost, budget, utilization, over-budget, and contribution fields; no view-side calculations |
| Milestones, tasks, assignments | Dedicated ProjectOps list/form views embedded in the project workspace and available through their project-management menus |
| Worklogs | List/search/form/action, submit/reset controls, review wizard interaction, approval history, and Pending Worklogs reviewer queue |
| Expenses | List/search/form/action, submit/review/reset interaction through the expense review wizard, approval history, and Pending Expenses reviewer queue |
| Approval navigation | Approval Management contains separate Worklogs and Expenses queues; queue menus are restricted to reviewer groups |
| General navigation | Project Management, Customer Management, Time & Expense, Financial Management, and Reporting menus exist |

Menu placeholders currently remain for Workflow, Billing, Payments, Financial Summary, Dashboard, and Project Reports (the report action exists separately). The Financial Summary menu is still a placeholder; the project-specific Financial Summary tab is implemented. No invoice/payment screens or interactive dashboard UI are present.

## Remaining UI roadmap

| Priority | Work | Scope |
|---|---|---|
| Complete | Project Cost & Budget Summary | Project form Financial Summary tab displays existing computed fields with field-level access respected and no duplicated calculations |
| Next | Billing and Payment UI | Inspect backend fields, methods, ACLs and record rules; then add views/actions for `projectops.invoice` and `projectops.payment` and connect existing Billing and Payments menu placeholders |
| Following | Project/Portfolio monitoring | Expose existing dashboard and health data through an agreed UI; keep sensitive metrics restricted |
| Later | End-to-end acceptance and handover | Runtime role testing, demo data/scenario, user/setup guidance, and verified release notes |

Detailed implementation steps and acceptance checks are in [Project Plan and Team Governance](project-plan-and-team-governance.md).

## Runtime verification note

- **Frontend UI tech stack:** The interface primarily uses standard Odoo XML views (`list`, `form`, and `search`), alongside QWeb XML for printable reports. The module also includes a JavaScript field widget for assignment end-date behavior.
- The addon currently includes `models/`, `security/`, `views/`, `wizard/`, `report/`, `tests/`, `upgrades/`, and `static/` directories. Other directories should be documented when they are actually introduced.

The Financial Summary XML has been statically inspected and committed, but no module upgrade or runtime role check has been reported for it. Approval queue and menu integrations likewise require runtime verification in the intended Odoo database. Do not infer runtime success from source presence or static XML validation. Test counts from earlier runs are historical and are not a current execution result.

The Financial Summary XML has been statically inspected and committed, but no module upgrade or runtime role check has been reported for it. Approval queue and menu integrations likewise require runtime verification in the intended Odoo database. Do not infer runtime success from source presence or static XML validation. Test counts from earlier runs are historical and are not a current execution result.

## Repository notes

The addon currently includes `models/`, `security/`, `views/`, `wizard/`, `report/`, `tests/`, and `upgrades/`. There are no current `data/`, `controllers/`, `static/`, or `i18n/` directories. The manifest and source should be checked before relying on optional directories or current data-file load order.

## Maintenance rule

Update this page when source functionality changes. State separately whether behavior is present in code, statically checked, module-upgraded, and tested at runtime.

[Back to documentation index](README.md)
