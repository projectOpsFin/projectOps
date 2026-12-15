# DevProjectOps — Workflows and Business Rules

## 1. Purpose

This document defines the agreed business workflows, rules, validations, and decisions governing DevProjectOps, an Odoo-based platform for planning, coordinating, and monitoring software development projects delivered for clients. It describes business behavior; the current source code is authoritative for implementation details. See [implementation-status.md](implementation-status.md) for the implemented UI and remaining work.

The workflows cover client and project management, software delivery coordination, worklog and expense approvals, operational billing, payments, and project monitoring. DevProjectOps is methodology-neutral: it does not require Scrum, Agile, or mandatory sprints. Source-code management, CI/CD, automated deployment, and dedicated issue tracking are not approved MVP capabilities.

## 2. System Actors

| Actor | Main responsibilities |
|---|---|
| Owner / Operations Manager | Monitors software project delivery, budgets, delays, reports, and outstanding client balances. |
| Project Manager | Coordinates software project delivery, development tasks, milestones, progress, and reviews submissions where authorized. |
| Finance Officer | Manages project costs, operational billing records, and client payments. |
| Team Member | Views assigned development tasks, updates progress, and submits worklogs and project expenses. |
| Customer / Client | External client organization represented through customer records and billing; no customer login role is currently defined. |

Server-side permissions and approval authority follow the security implementation summarized in this document; view visibility is supplementary and never replaces model authorization.

## 3. Overall Business Workflow

The main DevProjectOps lifecycle is:

**Client → Software Project → Milestones and Development Tasks → Worklog and Expense Submission → Approval → Recorded Project Costs → Billing and Payments → Dashboards and Reports → Project Completion**

Each stage contributes information to the next. Only approved worklogs and expenses contribute to recorded project costs.

## 4. Customer and Project Workflow

1. An authorized user registers a client organization as a customer record.
2. A software development project is created and linked to that registered client.
3. The project receives a unique project code, designated owner, assigned team, dates, contract value, and cost budget.
4. The project begins in Draft.
5. An authorized user activates the project.
6. Software delivery activities are organized through milestones and tasks. Examples may include frontend or backend implementation, testing, and delivery checkpoints; no particular methodology or sprint structure is required.

**Business rules**

- Every project must reference a registered customer.
- Every project must have a designated owner.
- A project may contain multiple assignments, milestones, tasks, worklogs, expenses, and invoices.
- Project records must retain their customer and ownership relationships.

## 5. Milestone and Task Workflow

1. A software project is organized into delivery milestones and development tasks.
2. Tasks such as implementing an interface, developing a service, or testing a feature are assigned to team members as appropriate.
3. Team members update task progress.
4. Managers monitor progress and identify overdue work.
5. Project progress is summarized for project monitoring.

**Business rules**

- Every milestone and task must belong to a valid project.
- A task may optionally belong to a milestone.
- Tasks support assignment, progress tracking, and overdue detection.
- The system provides a simple project progress measure.

**Current backend baseline rules (Step 2)**

- **Milestone statuses:** `planned` → `in_progress` → `completed` (or `cancelled`; `completed`/`cancelled` can be reopened to `planned`).
- **Task statuses:** `todo`, `in_progress`, `done`, `cancelled`.
- **Task completion behavior:** Marking a task `done` (`action_mark_done()` or writing `status='done'`) sets `state='1_done'` and `progress=100.0`. Setting `progress=100.0` manually does **not** auto-complete the task (so review/sign-off can still occur before marking `done`).
- **Project progress formula:** `Project Delivery Progress (%) = (Completed Tasks / Total Tasks) × 100` across active, non-cancelled tasks (`0.0` if no active non-cancelled tasks), rounded to 2 decimal places. This assumes equal weight per task.
- **Overdue detection:** A task is overdue when its `deadline` (or `date_deadline`) is strictly earlier than today (`< today`) and its status is neither `done` nor `cancelled` (and `not is_closed`). Tasks due today are not yet overdue.
- **Reassignment & assignment history:** `projectops.assignment` enforces `UNIQUE(project_id, user_id)` and uses `active` toggling for deactivation/reactivation, with `mail.thread` field tracking (`user_id`, `project_role`, `start_date`, `end_date`, `active`) providing an audit trail of changes.

## 6. Worklog Submission and Approval

1. A Team Member records time spent on software project work.
2. The worklog is associated with the relevant project and, where applicable, task.
3. The Team Member submits the worklog.
4. An authorized approver reviews it.
5. The approver approves or rejects the submission.
6. An approved worklog contributes to recorded labour cost.

**Business rules**

- Submitted worklogs require an approval decision.
- Users cannot approve their own worklogs.
- Pending and rejected worklogs are excluded from recorded project cost.
- Approval history must identify the approver.
- The applicable hourly cost rate must be saved as a snapshot on each worklog (`hourly_rate_snapshot` on `account.analytic.line`) so later rate changes do not alter historical costs.

**Implemented Step 3–4 baseline rules (Worklogs)**

- **Hourly rate source & visibility:** Hourly cost rates are stored on `hr.employee.hourly_cost` (`hr_hourly_cost`) and bidirectionally synced with `res.users.hourly_cost_rate`. Only Operations Managers, Project Managers, and Finance Officers can view or maintain hourly cost rates and `hourly_rate_snapshot`; Team Members cannot access cost rates (`BR-12`).
- **Submission & locking:** Worklogs start in `draft` and transition to `submitted` via `action_submit()`. Hours (`unit_amount`) must be strictly positive, description (`name`) non-empty, `task_id` (if set) must belong to `project_id`, and the submitter must be the project owner, an active project assignee, or a Project/Operations Manager. Once submitted, worklogs are locked against edits or deletion.
- **Approval, rejection & resubmission:** Submitted worklogs transition to `approved` via `action_approve(comment=False)` or `rejected` via `action_reject(comment=False)`. Operations Managers can review any project's worklogs; Project Managers can review only worklogs on projects they own (`owner_user_id`) or actively manage (`projectops.assignment` with `project_role = 'manager'`). Finance Officers are read-only. Self-approval and self-rejection are prevented (`BR-05`). Rejection comments are optional. Every decision creates an immutable `projectops.approval.log` entry. Rejected worklogs (`status = 'rejected'`) may be reset to `draft` via `action_reset_to_draft()` only by the original submitter or an authorized Project/Operations Manager for editing and resubmission; `approved` worklogs remain permanently locked.

## 7. Expense Submission and Approval

1. A Team Member records a project-related expense.
2. The expense is associated with the relevant project.
3. Supporting receipt information is attached.
4. The Team Member submits the expense.
5. An authorized approver reviews and approves or rejects it.
6. Approved expenses contribute to recorded project cost.

**Business rules**

- Expense submissions support receipt attachments.
- Users cannot approve their own expenses.
- Pending and rejected expenses are excluded from recorded project cost.
- Approval actions must be traceable to the person who made the decision.

**Implemented Step 3–4 baseline rules (Expenses)**

- **Mandatory receipt on submission:** Every `hr.expense` submitted via `action_submit()` must have at least one supporting receipt (`receipt_file`, `message_main_attachment_id`, or `ir.attachment` in `attachment_ids`). Draft expenses may be saved without a receipt while being prepared.
- **Expense categories & validation:** Expenses use a standardized DevProjectOps `category` (`travel`, `accommodation`, `meals`, `software`, `hardware`, `materials`, `other`), require a valid `project_id`, strictly positive amount (`total_amount` / `total_amount_currency`), non-empty description (`name`), and an authorized submitter on the project. Once submitted (`draft` → `submitted`), expenses are locked against edits or deletion.
- **Approval, rejection & resubmission:** Submitted expenses transition to `approved` (`approval_state = 'approved'`) via `action_approve(comment=False)` or `rejected` (`approval_state = 'refused'`) via `action_reject(comment=False)`. Operations Managers can review any project's expenses; Project Managers can review only expenses on projects they own (`owner_user_id`) or actively manage (`projectops.assignment` with `project_role = 'manager'`). Finance Officers remain read-only for segregation of duties. Self-approval and self-rejection are prevented (`BR-05`). Rejection comments are optional. Every decision creates an immutable `projectops.approval.log` entry. Rejected expenses (`status = 'rejected'`) may be reset to `draft` (`approval_state = False`) via `action_reset_to_draft()` only by the original submitter or an authorized Project/Operations Manager for editing and resubmission; `approved` expenses remain permanently locked.

## 8. Billing and Payment Workflow

1. A project-related client billing record is created.
2. The Finance Officer manages invoice information.
3. Client payments are recorded against the relevant invoice.
4. Full and partial payments are supported.
5. The system calculates the outstanding balance.
6. The system identifies overdue billing records.

**Business rules**

- An invoice may have multiple payment records.
- Outstanding balance = Invoice amount − Payments received.
- Overdue status is calculated using the agreed due-date rules.
- Payment tracking is separate from project delivery status.
- DevProjectOps provides project-level client billing visibility; it does not replace a full accounting system.

The invoice and payment rules are captured in the implemented model behavior and the Step 6 decision entry in §13, and are implemented by custom `projectops.invoice` and `projectops.payment` models. Dedicated invoice/payment list, search, and form interfaces are available under Financial Management, and the Project form Billing page presents project invoices and billing totals. These records are not native Odoo accounting invoices/payments. Refunds, reversals, and accounting reconciliation are outside the current implementation unless separately approved. **Pending decision:** whether a later phase should add refund/reversal handling or accounting reconciliation remains undecided.

## 9. Project Monitoring and Completion

Project and portfolio dashboards use project delivery and financial information.

The system supports monitoring of software project delivery and:

- Project progress and overdue work.
- Approved labour cost and approved expenses.
- Recorded project cost and budget utilization.
- Billing amounts and outstanding balances.
- Estimated project contribution.
- Project health indicators.

**Business rules**

- Project health uses transparent Red, Amber, Green, or Grey indicators.
- The exact rule or trigger must be displayed.
- Health indicators are warnings for management attention, not automated decisions.
- A health indicator must not automatically stop a project or change its budget.
- The financial measure is called **estimated project contribution**, not net profit.
- A project may be operationally completed while an invoice remains unpaid.

The agreed health thresholds and completion conditions are recorded in BR-27 and BR-28. Backend data/calculation methods are presented through the Portfolio Dashboard and Project Reports interfaces, including health reasons and analytical views. The printable Project Summary is provided through QWeb. Runtime access, data accuracy, and report rendering still require acceptance in the target Odoo environment.

## 10. Core Business Rules

| ID | Business rule |
|---|---|
| BR-01 | Every project must belong to a registered customer. |
| BR-02 | Every project must have a designated owner. |
| BR-03 | Tasks and milestones must belong to a valid project. |
| BR-04 | Worklogs and expenses must be approved before contributing to recorded project cost. |
| BR-05 | Users cannot approve their own worklogs or expenses. |
| BR-06 | Approval actions must be attributable to a named approver. |
| BR-07 | Historical worklog costs use the hourly-rate snapshot recorded on the worklog. |
| BR-08 | Partial customer payments are supported. |
| BR-09 | Outstanding balance is calculated from invoice amounts and payments received. |
| BR-10 | Project completion is independent of invoice settlement. |
| BR-11 | Project health indicators must explain their triggering rules. |
| BR-12 | Team Members must not access restricted commercial data, including project billing information and other members' costs. |
| BR-13 | Completing a task (`done`) sets progress to 100%, while manually setting progress to 100% does not auto-complete the task. |
| BR-14 | A task is overdue only when its deadline is strictly earlier than today (`< today`) and it is not `done`, `cancelled`, or closed. |
| BR-15 | Each user may have at most one assignment record per project (`UNIQUE(project_id, user_id)`); reassignments toggle `active` and are audited via chatter tracking. |
| BR-16 | Project Managers can manage all projects, assignments, milestones, and tasks (without project unlink rights), while Operations Managers retain full portfolio and delete authority. |
| BR-17 | Worklogs (`account.analytic.line`) and expenses (`hr.expense`) must have strictly positive hours/amounts, non-empty descriptions, and a submitter assigned or authorized on the target project; worklog tasks must belong to the same project. |
| BR-18 | Worklogs and expenses are locked against edits and deletion once submitted (`status != 'draft'`). |
| BR-19 | Every expense requires at least one supporting receipt attachment (`receipt_file` or `ir.attachment`) before submission (`action_submit()`). |
| BR-20 | Hourly cost rates (`hr.employee.hourly_cost` / `res.users.hourly_cost_rate`) and `hourly_rate_snapshot` are hidden from Team Members and maintained only by authorized management/finance roles. |
| BR-21 | Operations Managers can approve or reject submitted worklogs and expenses across all projects; Project Managers can approve or reject only on projects they own (`owner_user_id`) or actively manage (`projectops.assignment` with `project_role = 'manager'`). Finance Officers remain read-only on worklogs, expenses, and approval logs. |
| BR-22 | Every approval or rejection decision creates an immutable `projectops.approval.log` record linked to exactly one worklog or one expense, recording `approver_user_id`, `decision`, `decided_at`, and optional `comment` (rejection reason is not mandatory). |
| BR-23 | Rejected worklogs and expenses (`status = 'rejected'`) may be reset to `draft` (`action_reset_to_draft()`) only by the original submitter or an authorized Project/Operations Manager for editing and resubmission; `approved` records remain permanently locked. |
| BR-24 | When `cost_budget <= 0`, `budget_utilization` evaluates to `0.0` (no division-by-zero) and `is_over_budget` evaluates to `False`; `remaining_budget` still reflects `cost_budget - recorded_project_cost` (negative for unbudgeted spend). |
| BR-25 | Approved worklogs and expenses are permanently immutable (`BR-23`); post-approval corrections are never made by editing or unapproving historical records, and any future adjustment/reversal must be modeled as an explicit compensating entry. |
| BR-26 | Project cost metrics are aggregated in `project.currency_id`, rounded via `currency.round()`, with foreign-currency worklogs/expenses converted via `res.currency._convert()` on the record `date` (or today if unset); `budget_utilization` is rounded to 2 decimal places. |
| BR-27 | Only Operations Managers (`group_projectops_manager`) or Project Managers who own (`owner_user_id`) or actively manage (`project_role = 'manager'`) the project may mark an `in_progress` project as `completed` (`action_complete()`), and only when there are no open active tasks (`status not in ('done', 'cancelled')`) and no pending (`submitted`) worklogs or expenses. Operational completion remains independent of invoice settlement (`BR-10`). |
| BR-28 | Advisory `project_health` (`green`, `amber`, `red`, `grey`) is computed as: **Grey** for `draft` or `completed` projects; **Red** for `in_progress` projects with `is_over_budget`, `overdue_task_count >= 3`, `overdue_milestone_count > 0`, or `has_overdue_billing`; **Amber** for `in_progress` projects (not Red) with `budget_utilization >= 80.0%` (and `cost_budget > 0`), `1–2` overdue tasks, or `cost_budget <= 0`; **Green** otherwise. Commercial triggers in `health_reason` are hidden from Team Members (`BR-12`). |

## 11. Validation and Security Rules

- Validate that project-related records reference existing projects.
- Validate that worklog and expense approval actions are performed by authorized users.
- Reject attempts to approve one's own submissions.
- Exclude unapproved records from project-cost calculations.
- Enforce access restrictions on the server, not only by hiding menus or buttons.
- Record approval decisions and approver identity.
- Test permissions using separate accounts for all four internal roles.
- Reject direct requests that attempt to access restricted records or perform unauthorized actions.
- Restrict Team Members on `project.task` to updating only `progress`, `status`, `state`, and `description` on tasks assigned to them.
- Restrict Finance Officers to read-only access on projects, assignments, milestones, and tasks.

## 12. Project Calculation Formulas

| Metric | Formula |
|---|---|
| Recorded Labour Cost (RLC) | Approved Hours × Hourly Cost Rate Snapshot |
| Recorded Project Cost (RPC) | Recorded Labour Cost + Approved Project Expenses |
| Budget Utilization (%) | (RPC ÷ Project Cost Budget) × 100 |
| Outstanding Billing Balance | Billed Amount − Payments Received |
| Estimated Project Contribution | Contract Value − RPC |
| Project Delivery Progress (%) | (Completed Tasks ÷ Total Tasks) × 100 |

### 12.1 Recorded Labour Cost (RLC)

Recorded labour cost is the total cost of approved worklogs:

$$\text{RLC} = \sum_{i=1}^{n} (H_i \times R_i)$$

Where:
- $H_i$ = approved hours of worklog $i$
- $R_i$ = hourly cost rate snapshot of worklog $i$
- $n$ = number of approved worklogs

Only approved worklogs contribute to this calculation.

### 12.2 Recorded Project Cost (RPC)

Recorded project cost is the total approved labour cost plus approved project expenses:

$$\text{RPC} = \sum_{i=1}^{n} (H_i \times R_i) + \sum_{j=1}^{m} E_j$$

Where:
- $H_i$ = approved hours
- $R_i$ = hourly cost rate snapshot
- $E_j$ = amount of approved expense $j$
- $m$ = number of approved expenses

### 12.3 Budget Utilization (%)

Budget utilization shows how much of the project's cost budget has been used:

$$\text{Budget Utilization (\%)} = \frac{\text{RPC}}{\text{Project Cost Budget}} \times 100$$

**Example:** If recorded project cost is ETB 98,500 and cost budget is ETB 300,000, $\frac{98,500}{300,000} \times 100 = 32.83\%$. A utilization percentage greater than 100% means the recorded project cost has exceeded the budget.

### 12.4 Outstanding Billing Balance

This represents the amount the client has not yet paid:

$$\text{Outstanding Billing Balance} = \text{Billed Amount} - \text{Payments Received}$$

**Example:** If the client has been billed ETB 100,000 and has paid ETB 60,000, outstanding balance = $100,000 - 60,000 = \text{ETB } 40,000$.

### 12.5 Estimated Project Contribution

This represents the estimated contribution remaining after recorded project costs are deducted from the contract value:

$$\text{Estimated Project Contribution} = \text{Contract Value} - \text{RPC}$$

**Example:** If contract value is ETB 400,000 and recorded project cost is ETB 98,500, estimated project contribution = $400,000 - 98,500 = \text{ETB } 301,500$. This is an estimated project contribution, not net profit, because DevProjectOps does not include all company accounting expenses.

### 12.6 Project Delivery Progress (%)

This measures the proportion of project tasks that have been completed:

$$\text{Project Delivery Progress (\%)} = \frac{\text{Completed Tasks}}{\text{Total Tasks}} \times 100$$

**Example:** If 8 out of 10 tasks are completed, $\frac{8}{10} \times 100 = 80\%$. This formula assumes that every task has equal weight (evaluated across active, non-cancelled tasks). If the team later agrees that tasks should have different weights, the formula would need to be revised.

Financial cost calculations (Step 5) use `project.currency_id`, `currency.round()`, `res.currency._convert()` on the record `date`, 2-decimal rounding for `budget_utilization`, and `0.0` / `False` fallback when `cost_budget <= 0` (`BR-24`, `BR-26`). Billing and payment rules were finalized in Step 6 (`projectops.invoice`, `projectops.payment`).

## 13. Decision Log and Implemented Business Contract

The following decisions were previously open and are now the current agreed backend contract. Check the named model methods and tests before changing a decision:

| Area | Current agreed rule |
|---|---|
| Customer and project access | **Resolved (Step 1–2):** Project Managers and Operations Managers can create and edit customers and projects (Project Managers without project delete rights; Operations Managers with full delete authority). Finance Officers and Team Members are read-only on customers and projects (`BR-16`). |
| Project lifecycle | **Resolved (Step 1–2):** Project Managers and Operations Managers may activate (`draft` → `in_progress`) and complete (`in_progress` → `completed`) projects; only Operations Managers may reopen a `completed` project back to `draft` (`action_reset_draft()`). |
| Worklog approvals | **Resolved (Step 4):** Operations Managers approve/reject across all projects; Project Managers approve/reject only on projects they own or actively manage; Finance Officers are read-only; self-approval is blocked; rejection comments are optional; rejected worklogs may be reset to `draft` by the submitter or an authorized manager. |
| Expense approvals | **Resolved (Step 3–4):** Same approval authority, self-approval prevention, optional rejection comment, and `rejected` → `draft` resubmission rules as worklogs; receipts are mandatory on `action_submit()`. |
| Approved records | **Resolved (Step 4–5):** Approved worklogs and expenses are permanently locked (`BR-23`, `BR-25`); historical records are never mutated or unapproved, and any future adjustments must use explicit compensating entries. |
| Billing | **Resolved (Step 6):** `projectops.invoice` uses `draft`, `issued`, `partially_paid`, `paid`, and `cancelled` statuses with a dynamic computed/searchable `is_overdue` flag (`due_date < today` and `outstanding_balance > 0` for `issued`/`partially_paid` invoices); `due_date >= issue_date` and `amount > 0` are enforced. |
| Payments | **Resolved (Step 6):** Payments (`projectops.payment`) require `amount > 0` against `issued` or `partially_paid` invoices; overpayments (`total_paid > invoice.amount`) are blocked; Finance Officers and Operations Managers can adjust/remove payments with automatic invoice status recalculation. |
| Project completion | **Resolved (Step 7):** Operations Managers or Project Managers who own/actively manage the project may confirm completion (`action_complete()`), provided the project is `in_progress`, all active tasks are closed (`done`/`cancelled`), and no submitted worklogs or expenses await approval (`BR-27`). Invoice settlement is not required (`BR-10`). |
| Project health | **Resolved (Step 7):** Advisory `project_health` (`green`, `amber`, `red`, `grey`) and `health_reason` follow `BR-28`: Grey for `draft`/`completed`; Red for over-budget, `>= 3` overdue tasks, `>= 1` overdue milestone, or `>= 1` overdue invoice; Amber for `>= 80%` budget utilization, `1–2` overdue tasks, or `cost_budget <= 0`; Green otherwise. |
| Financial calculations | **Resolved (Step 5):** Cost totals use `project.currency_id` and `currency.round()`, foreign currencies convert via `res.currency._convert()` on record `date`, `budget_utilization` rounds to 2 decimals, and `cost_budget <= 0` yields `0.0` utilization and `is_over_budget = False` (`BR-24`, `BR-26`). |

The above decisions are not open questions. New changes must be recorded and agreed before dependent implementation. The user interface should invoke existing methods and show existing computed values; it must not duplicate backend rules or calculations.

## 14. Document Maintenance

Update this document whenever the team approves a change to a workflow or business rule. Keep it consistent with the project requirements, system architecture, data model, technical contracts, and role-permission matrix. Current UI completion and remaining screens are tracked in [implementation-status.md](implementation-status.md).

**Document status:** Business-rule baseline aligned to implemented backend; verify source for current implementation details.
