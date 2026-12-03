# Implementation Status

**Audit baseline:** repository inspection updated after Phase 5 Steps 1–7 backend implementation.  
**Overall maturity:** All Phase 5 backend capabilities (Steps 1–7) are implemented: customer & project management, assignments, milestones, tasks, progress & overdue detection, hourly rates, worklogs & expenses with receipts, approval workflows & logs, project cost & budget utilization tracking, billing & payment tracking, project health indicators, project/portfolio dashboard data APIs, QWeb PDF project summary report, project completion guards, security, and automated tests. Frontend UI views, dashboards, and navigation remain deferred per project scope direction.

This document separates repository evidence from planned requirements. A feature should only be marked implemented after its code, access controls, and relevant tests have been reviewed.

## Confirmed implementation

| Component | Status | Evidence from repository audit |
|---|---|---|
| Odoo module metadata | Present | `projectops_core/__manifest__.py` |
| Python add-on package | Present | `projectops_core/__init__.py`, `projectops_core/models/__init__.py` |
| ProjectOps root menu | Present | `projectops_core/views/menu_views.xml` |
| Manifest dependencies | `base`, `mail`, `project`, `hr_hourly_cost`, `hr_timesheet`, `hr_expense` | `projectops_core/__manifest__.py` |
| Customer & Project models | Implemented (backend) | `projectops_core/models/res_partner.py`, `projectops_core/models/project_project.py` |
| Project assignments | Implemented (backend) | `projectops_core/models/project_assignment.py` (`projectops.assignment`) |
| Milestones | Implemented (backend) | `projectops_core/models/project_milestone.py` (`projectops.milestone`) |
| Tasks, progress & overdue | Implemented (backend) | `projectops_core/models/project_task.py` (`project.task`), `project_project.py` |
| Hourly rates & Worklogs | Implemented (backend) | `projectops_core/models/res_users.py` (`res.users`, `hr.employee`), `projectops_core/models/account_analytic_line.py` (`account.analytic.line`) |
| Expenses & Receipts | Implemented (backend) | `projectops_core/models/hr_expense.py` (`hr.expense`) |
| Approval workflows & history | Implemented (backend, Step 4) | `projectops_core/models/projectops_approval_log.py` (`projectops.approval.log`), `account_analytic_line.py`, `hr_expense.py` |
| Project cost & budget tracking | Implemented (backend, Step 5) | `project_project.py` (`approved_hours`, `recorded_labour_cost`, `recorded_expense_cost`, `recorded_project_cost`, `remaining_budget`, `budget_utilization`, `is_over_budget`, `estimated_contribution`), `account_analytic_line.py`, `hr_expense.py` (`recorded_cost`) |
| Billing & payment tracking | Implemented (backend, Step 6) | `projectops_core/models/projectops_invoice.py` (`projectops.invoice`), `projectops_core/models/projectops_payment.py` (`projectops.payment`), `project_project.py` (`invoice_ids`, `total_billed_amount`, `total_paid_amount`, `outstanding_billing_balance`, `overdue_invoice_count`, `has_overdue_billing`) |
| Security & access rules | Implemented (Step 1–7) | `projectops_core/security/projectops_security.xml`, `ir.model.access.csv`, field-level `groups=` restrictions, `BR-12` report/dashboard/health privacy |
| Project health & dashboard APIs | Implemented (backend, Step 7) | `project_project.py` (`project_health`, `health_reason`, `overdue_milestone_count`, `get_project_dashboard_data`, `get_portfolio_dashboard_data`) |
| Printable project summary report | Implemented (backend/QWeb, Step 7) | `projectops_core/report/project_summary_report.py`, `projectops_core/report/project_summary_report.xml` |
| Automated tests | Implemented (Step 1–7) | `projectops_core/tests/` (76 test methods / 112 tests in `projectops_dev`) |

## Feature status

| Feature area | Status | What is missing |
|---|---|---|
| Customer management | Backend implemented | Custom ProjectOps customer views/actions |
| Project management | Backend implemented | Custom ProjectOps project views/actions; financial/cost fields |
| Tasks and milestones | Backend implemented | Custom ProjectOps task/milestone views/actions |
| Team assignments | Backend implemented | Assignment views/UI integration |
| Worklogs | Backend implemented (Step 3) | Custom ProjectOps worklog views/actions |
| Worklog approvals | Backend implemented (Step 4) | Approval UI buttons / rejection wizard views |
| Expenses | Backend implemented (Step 3) | Custom ProjectOps expense views/actions |
| Expense approvals | Backend implemented (Step 4) | Approval UI buttons / rejection wizard views |
| Cost calculations | Backend implemented (Step 5) | Custom ProjectOps cost fields in project/worklog/expense UI views |
| Budget utilization | Backend implemented (Step 5) | Custom ProjectOps budget utilization & over-budget UI views |
| Billing records | Implemented (backend, Step 6) | — |
| Payment tracking | Implemented (backend, Step 6) | — |
| Dashboards (backend metrics) | Implemented (backend, Step 7) | Frontend dashboard UI views/menus (deferred) |
| Project health | Implemented (backend, Step 7) | Frontend health badge/UI display (deferred) |
| PDF reports | Implemented (Step 7) | — |
| Security and permissions | Implemented (Step 1–7) | — |
| Automated tests | Implemented (Step 1–7) | — |

## Repository components not found during the audit

- **Frontend UI tech stack:** frontend pages use **standard Odoo XML views only** (`list`, `form`, `search`), alongside QWeb XML for printable reports (`report/project_summary_report.xml`). No OWL/JavaScript/SCSS frontend code is used.
- The `data/`, `wizard/`, `controllers/`, `static/`, and `i18n/` directories are not yet present and will be added if needed.

The audit also found no repository-defined Docker setup, CI workflow, or Python dependency manifest (local Odoo 19 testing uses `odoo.conf` and `projectops_dev`).

## Important implementation rules for future updates

- Do not mark a feature implemented based only on a requirements or architecture document.
- Confirm both UI behavior and server-side model behavior.
- For sensitive records, verify access rights and record rules; hiding a menu or button is not sufficient.
- Add automated tests for approval authority, financial calculations, and access boundaries.
- Update this table when code and tests materially change.
- Keep planned model names and relationships labeled as proposals until fit-gap decisions are approved.

## Known open decisions

All Phase 5 backend decisions (approval authority, resubmission, zero-budget handling, post-approval immutability, currency/rounding rules, billing/payment rules, project completion conditions, and project-health thresholds) have been resolved in Steps 3–7. See [workflows-and-business-rules.md](workflows-and-business-rules.md) §13 for the full decision log.

[Back to documentation index](README.md)
