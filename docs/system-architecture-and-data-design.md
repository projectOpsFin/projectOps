# DevProjectOps — System Architecture and Data Design

**Organization:** Keradion Technology  
**Project:** DevProjectOps — Odoo-based Software Development Project Operations Platform
**Document status:** Implementation-aligned technical reference; verify details against source before changing contracts
**Version:** 0.2
**Last updated:** 5 December 2026

## 1. Architecture Overview

DevProjectOps is implemented as the Odoo 19 Community add-on `projectops_core` for planning, coordinating, and monitoring software development projects delivered for clients. It extends native Contacts (`res.partner`), Project (`project.project`), Task (`project.task`), Timesheet (`account.analytic.line`), and Expense (`hr.expense`) models. It also defines custom milestone, assignment, approval-log, invoice, and payment models. The repository implementation is authoritative for exact fields, methods, and access behavior; this document summarizes the current architectural contract. The product is methodology-neutral and does not require Scrum, Agile, or mandatory sprints.

The implementation must remain within the custom add-on; Odoo core files should not be modified.

```text
                         Users
        Owner / Operations Manager | Project Manager
          Finance Officer          | Team Member
                          |
                          v
                 Odoo Web Interface
                 Menus, Views, Reports
                          |
                          v
                 DevProjectOps Add-on
                     projectops_core
                          |
             +------------+-------------+
             |            |             |
             v            v             v
        Business       Security      Reporting
        Models         and Rules     and QWeb
             |            |             |
             +------------+-------------+
                          |
                          v
                   Odoo ORM Layer
                          |
                          v
                     PostgreSQL
```

The diagram shows the current logical application layers. User-facing screens include customers, projects, delivery, worklogs, expenses, approval queues, invoices, payments, project/portfolio reporting, and the project workspace. See [implementation-status.md](implementation-status.md) for runtime verification caveats.

## 2. Repository and Module Structure

The repository contains the custom add-on and project documentation. The Odoo source/framework is maintained separately and added to the local add-ons path during development.

```text
projectops/
│
├── projectops_core/
│   ├── __init__.py
│   ├── __manifest__.py
│   │
│   ├── models/
│   │   ├── __init__.py
│   │   └── ...                 # Business models and model extensions
│   │
│   ├── security/
│   │   ├── projectops_security.xml # Security groups and rules
│   │   └── ir.model.access.csv     # Model-level access rights
│   │
│   ├── views/
│   │   ├── ...                 # Form, list, search views and menus
│   │
│   ├── wizard/                 # Expense and Worklog review transient models/views
│   │
│   ├── report/
│   │   ├── ...                 # QWeb report templates and actions
│   ├── static/src/
│   │   ├── js/                  # Role dashboards and field behavior
│   │   ├── xml/                 # OWL dashboard templates and UI extensions
│   │   └── scss/                # Dashboard styling
│   │
│   ├── tests/
│   │   ├── __init__.py
│   │   └── ...                 # Model, workflow and access tests
│   │
│   ├── upgrades/               # Versioned upgrade scripts
│
├── docs/
│   ├── project-overview-and-requirements.md
│   ├── system-architecture-and-data-design.md
│   ├── workflows-and-business-rules.md
│   ├── project-plan-and-team-governance.md
│   └── implementation-status.md
│
├── README.md
└── .gitignore
```

This reflects the functional areas in the current repository. The addon includes JavaScript, XML templates, and SCSS for role-based landing dashboards, as well as a JavaScript assignment date widget. No controllers or i18n files are currently part of the implementation. Check the manifest for actual XML load order; do not infer load order from this tree.

### Main module files

| File or directory | Responsibility |
|---|---|
| `__manifest__.py` | Module name, version, dependencies, and data files loaded by Odoo |
| `__init__.py` | Initializes the Python packages |
| `models/` | DevProjectOps business models, fields, constraints, computed values and workflow methods |
| `security/` | Security groups, record rules and model access definitions |
| `views/` | Menus and Odoo user-interface views |
| `report/` | Printable project reports using QWeb |
| `tests/` | Automated tests for business logic, workflows and access restrictions |
| `wizard/` | Transient review dialogs for Worklog and Expense approval decisions |
| `upgrades/` | Versioned module migration scripts |

### Frontend UI tech stack (current convention)

- **Odoo XML views:** Standard list, form, search, graph, pivot, and kanban views are defined in `views/*.xml` and registered in `__manifest__.py` under `'data'`.
- **Role-based landing dashboards:** Owner/Operations Manager, Project Manager, Finance Officer, and Team Member dashboards use the Odoo web client assets under `static/src/js/`, `static/src/xml/`, and `static/src/scss/`. These are present in source; runtime acceptance remains subject to the verification caveat in §7.
- **Printable reports:** Use Odoo QWeb XML templates in `report/*.xml`.
- **Assignment date behavior:** `static/src/js/assignment_end_date_field.js` is registered in `web.assets_backend` for assignment end-date behavior.

## 3. Data Model

The diagram below summarizes the implemented entity relationships. Exact field declarations and constraints must be checked in the corresponding model source and integration contracts.

```text
Client organization (`res.partner` customer record)
   |
   | 1
   |----------------------< Project
                              |
                              | 1
             +----------------+----------------+
             |                |                |
             v                v                v
         Milestone          Task          Assignment >------ User
             |                |                |
             +----------------+                |
                              |                 |
                              v                 |
                           Worklog              |
                              |                 |
                              v                 |
                         Approval Log <---------+
                              ^
                              |
                           Expense

Project --------------------< Invoice
                                 |
                                 v
                              Payment
```

This is a high-level relationship view, not a replacement for model definitions. In the implementation, DevProjectOps milestones use `projectops.milestone`; their task relation is `task_ids` and the task-side link is `projectops_milestone_id` (native `milestone_id` targets Odoo's separate `project.milestone`). Worklog and expense approval entries link to exactly one target record.

### 3.1 Entity and Odoo model mapping

DevProjectOps is a custom add-on that extends and integrates with Odoo 19 Community using the Odoo framework, ORM, security mechanisms, views, and reporting capabilities for software development project operations.

#### 3.1.1 Reuse, extend and custom development

The implementation uses three approaches:

#### A. Reuse

Use existing Odoo models, applications and functionality without unnecessarily recreating them.

Examples:

- Reuse Odoo Contacts for customer records.
- Reuse Odoo users and security groups.
- Reuse native project, task, timesheet, expense and accounting functionality where suitable.

#### B. Extend

Inherit or configure existing Odoo functionality to support DevProjectOps-specific requirements.

Examples:

- Add DevProjectOps budget and financial fields to native project records.
- Add approval and historical cost information to native timesheet records.
- Connect project-related expenses to the appropriate project.
Extend native views to display DevProjectOps information.

#### C. Custom development

Develop new models, workflows, calculations or interfaces when native Odoo functionality does not adequately satisfy the requirements.

Examples:

- DevProjectOps approval history.
- Project-specific assignment information where native project membership is insufficient.
- project health indicators.
- Portfolio-level monitoring and reporting.

The guiding principle remains:

Reuse existing Odoo capabilities first, extend them where DevProjectOps requires additional functionality, and create custom components only for requirements that cannot be adequately supported by the existing platform.

The module dependencies declared in `projectops_core/__manifest__.py` are `base`, `mail`, `project`, `hr_hourly_cost`, `hr_timesheet`, and `hr_expense`. The custom invoice/payment implementation is distinct from Odoo Accounting: do not describe it as native `account.move`/`account.payment` integration.

| Functional Area | Odoo Starting Point | Approach | DevProjectOps Responsibility |
|----------------|--------------------|----------|--------------------------|
| Customer management | `res.partner` | Reuse | Use native customer records for client organizations. |
| User management | `res.users` | Reuse | Use native Odoo users and groups. |
| Employee information | `hr.employee`, `res.users` | Reuse + Extend | Use native employee/user records and implemented hourly cost information. |
| Project management | `project.project` | Reuse + Extend | Add DevProjectOps-specific project and financial information. |
| Task management | `project.task` | Reuse + Configure + Extend | Use native tasks and add required DevProjectOps relationships or fields. |
| Project assignments | `projectops.assignment` | Custom | Store project/user role, assignment dates, and active/inactive state; uniqueness is per project and user. |
| Milestones | `projectops.milestone` | Custom | Store software delivery milestone data and expose related native tasks through the DevProjectOps task link. |
| Worklogs / Timesheets | `account.analytic.line` | Reuse + Extend | Add DevProjectOps approval and historical cost information. |
| Expenses | `hr.expense` | Reuse + Configure + Extend | Use native expense records and connect them to DevProjectOps projects. |
| Approval history | No directly equivalent DevProjectOps approval register | Custom | Maintain traceable worklog and expense approval decisions. |
| Recorded project cost | DevProjectOps calculation logic | Custom | Calculate cost from approved worklogs and approved expenses. |
| Budget and financial indicators | `project.project` and DevProjectOps calculations | Extend + Custom | Maintain project budgets and calculate utilization and contribution indicators. |
| Client invoices | `projectops.invoice` | Custom | DevProjectOps billing records with their own lifecycle and project relationship; no native accounting invoice integration is implemented. |
| Client payments | `projectops.payment` | Custom | DevProjectOps payment records linked to DevProjectOps invoices; no native accounting reconciliation integration is implemented. |
| Individual project monitoring | Computed fields and project dashboard data method | Implemented | Project workspace and reporting views present existing project metrics. |
| Portfolio dashboard | `get_portfolio_dashboard_data()` and project dashboard data | Implemented | Portfolio kanban, graph, pivot, list and search interfaces use existing metrics. |
| Role landing dashboards | Odoo web client assets (`static/src/js/`, `static/src/xml/`, `static/src/scss/`) | Implemented in source | Role-specific landing dashboards for Owner/Operations Manager, Project Manager, Finance Officer, and Team Member. |
| Project health | DevProjectOps calculation logic | Implemented | Health indicator and explanation are shown in dashboard/reporting surfaces. |
| Printable project report | Odoo QWeb reporting | Implemented | DevProjectOps project summary PDF report. |
| Security | Odoo access groups and record rules | Reuse + Configure + Extend | Define DevProjectOps-specific roles and record-level restrictions. |

### 3.2 Key data relationships

- A customer can be associated with multiple projects; each project refers to its customer.
- A project has milestones, tasks and team assignments.
- An assignment links an Odoo user to a project and records the user's project role.
- Worklogs and expenses are submitted by users and linked to the relevant project; a worklog may also refer to a task.
- Invoice and payment records are associated with a project.
- Approval actions must be traceable through the approval history.

The final relationship definitions and field specifications must remain consistent with the approved ERD and shared technical contracts.

### 3.3 Field definitions

The following tables describe the shared field contract. The source code remains authoritative if a table and model declaration differ.

The field types are Odoo ORM types. Native models are extended where indicated; DevProjectOps-specific entities use the custom model names shown. The project assignment, milestone, and approval-history models exist in current source. Their field tables retain the original proposed contract details; this status note does not approve fields or decisions beyond the source implementation.

#### 3.3.1 Customer

**Model:** `res.partner` (Reuse + Extend)

| Field | Odoo field type | Required | Description |
|---|---|---|---|
| `name` | Char | Yes | Customer name |
| `email` | Char | No | Customer email |
| `phone` | Char | No | Customer phone |
| `billing_address` | Text | No | Customer billing address |
| `created_at` | Datetime | Automatic | Record creation timestamp |

#### 3.3.2 Project

**Model:** `project.project` (Reuse + Extend)

| Field | Odoo field type | Required | Description |
|---|---|---|---|
| `project_code` | Char | Yes | Unique project code |
| `customer_id` | Many2one | Yes | Related customer |
| `owner_user_id` | Many2one | Yes | Project owner; relates to `res.users` |
| `name` | Char | Yes | Project name |
| `start_date` | Date | Yes | Project start date |
| `end_date` | Date | No | Planned project end date |
| `contract_value` | Monetary | Yes | Agreed contract value |
| `cost_budget` | Monetary | Yes | Project cost budget |
| `currency_id` | Many2one | Yes | Currency reference |
| `state` | Selection | Yes | Project lifecycle status |
| `approved_hours` | Float | No (Computed) | Total hours from approved worklogs |
| `recorded_labour_cost` | Monetary | No (Computed) | Approved labour cost in `currency_id` (restricted to PM/Finance/Ops Manager) |
| `recorded_expense_cost` | Monetary | No (Computed) | Approved expense cost in `currency_id` (restricted to PM/Finance/Ops Manager) |
| `recorded_project_cost` | Monetary | No (Computed) | `recorded_labour_cost + recorded_expense_cost` (restricted to PM/Finance/Ops Manager) |
| `remaining_budget` | Monetary | No (Computed) | `cost_budget - recorded_project_cost` (restricted to PM/Finance/Ops Manager) |
| `budget_utilization` | Float | No (Computed) | `(recorded_project_cost / cost_budget) * 100`, or `0.0` if `cost_budget <= 0` (restricted to PM/Finance/Ops Manager) |
| `is_over_budget` | Boolean | No (Computed) | `True` when `cost_budget > 0` and `recorded_project_cost > cost_budget` (restricted to PM/Finance/Ops Manager) |
| `estimated_contribution` | Monetary | No (Computed) | `contract_value - recorded_project_cost` (restricted to PM/Finance/Ops Manager) |

Constraints:
- `project_code` must be unique.
- `end_date` must not be earlier than `start_date`.
- Contract value and cost budget must follow the agreed non-negative validation rules.

#### 3.3.3 User & Employee Hourly Rate

**Native models:** `res.users` & `hr.employee` (`hr_hourly_cost`) — Reuse + Extend

| Field | Model | Odoo field type | Description |
|---|---|---|---|
| `name` | `res.users` | Native Char | User name |
| `login` / `email` | `res.users` | Native fields | User login and contact information |
| `hourly_cost` | `hr.employee` | Native Monetary (`hr_hourly_cost`) | Employee's applicable hourly cost rate |
| `hourly_cost_rate` | `res.users` | Monetary (DevProjectOps) | User's hourly cost rate, bidirectionally synced with `hr.employee.hourly_cost` |
| `active` | `res.users` | Native Boolean | Whether the user is active |

The ERD shows a role/security group attribute. In Odoo, role permissions are assigned through security groups rather than a text role field. Hourly cost rates are maintained by Operations Managers, Project Managers, and Finance Officers, and are hidden from Team Members (`BR-12`). Worklogs capture the applicable rate as an immutable historical snapshot (`hourly_rate_snapshot`).

#### 3.3.4 Project Assignment

**Source model exists; field contract originally proposed:** `projectops.assignment`

| Field | Odoo field type | Required | Description |
|---|---|---|---|
| `project_id` | Many2one | Yes | Related project |
| `user_id` | Many2one | Yes | Assigned Odoo user |
| `project_role` | Selection | Yes | User's responsibility in this project |
| `start_date` | Date | No | Assignment start |
| `end_date` | Date | No | Assignment end |
| `active` | Boolean | Yes | Whether assignment is active |

Constraint: A user should not have duplicate assignment records for the same project. The ERD specifies a unique combination of project and user.

#### 3.3.5 Milestone

**Source model exists; field contract originally proposed:** `projectops.milestone`

| Field | Odoo field type | Required | Description |
|---|---|---|---|
| `project_id` | Many2one | Yes | Related project |
| `title` | Char | Yes | Milestone title |
| `description` | Text | No | Milestone details |
| `due_date` | Date | No | Target completion date |
| `status` | Selection | Yes | Milestone status |
| `sequence` | Integer | Yes | Display order |

#### 3.3.6 Task

**Model:** `project.task` (Reuse + Extend)

| Field | Odoo field type | Required | Description |
|---|---|---|---|
| `project_id` | Many2one | Yes | Related project |
| `projectops_milestone_id` | Many2one | No | Related `projectops.milestone` (named `projectops_milestone_id` to avoid conflicting with native `project.task.milestone_id` which targets `project.milestone`) |
| `assignee_user_id` | Many2one | Yes | Assigned user (synced with native `user_ids`) |
| `title` | Char | Yes | Task title (synced with native `name`) |
| `description` | Html | No | Task details (native `project.task.description`) |
| `deadline` | Date | No | Task deadline (synced with native `date_deadline`) |
| `status` | Selection | Yes | Task status (`todo`, `in_progress`, `done`, `cancelled`; synced with native `state`) |
| `progress` | Float | Yes | Task progress percentage (`0`–`100`) |

Validation: Progress must remain between 0 and 100. Calling `action_mark_done()` (or setting `status` to `done`) automatically sets `progress` to `100.0`.

#### 3.3.7 Worklog

**Model:** `account.analytic.line` (`hr_timesheet` — Reuse + Extend)

| Field | Odoo field type | Required | Description |
|---|---|---|---|
| `project_id` | Many2one | Yes | Related `project.project` (native `hr_timesheet`) |
| `task_id` | Many2one | No | Related `project.task` within the same project (native `hr_timesheet`) |
| `user_id` | Many2one | Yes | Submitting `res.users` (native `analytic`) |
| `employee_id` | Many2one | Yes | Related `hr.employee`, auto-resolved/created for the user if needed (native `hr_timesheet`) |
| `date` | Date | Yes | Date the work was performed (native `analytic`) |
| `unit_amount` | Float | Yes | Number of hours worked; must be strictly positive (native `analytic`) |
| `name` | Char | Yes | Work performed description; cannot be empty (native `analytic`) |
| `currency_id` | Many2one | Yes | Currency reference (native `analytic`) |
| `hourly_rate_snapshot` | Monetary | Yes | Immutable historical hourly cost rate captured at creation/submission (restricted to PM/Finance/Ops Manager) |
| `recorded_cost` | Monetary | No (Computed) | Approved worklog cost (`unit_amount * hourly_rate_snapshot`, `0.0` if not `approved`; restricted to PM/Finance/Ops Manager) |
| `status` | Selection | Yes | Submission status (`draft`, `submitted`, `approved`, `rejected`) |

`project.project` and `project.task` expose `worklog_ids` (`One2many('account.analytic.line', ...)`) and `worklog_count`. A later change to `hr.employee.hourly_cost` or `res.users.hourly_cost_rate` does not alter `hourly_rate_snapshot` on existing worklogs.

#### 3.3.8 Expense

**Model:** `hr.expense` (`hr_expense` — Reuse + Extend)

| Field | Odoo field type | Required | Description |
|---|---|---|---|
| `project_id` | Many2one | Yes | Related `project.project` |
| `employee_id` | Many2one | Yes | Related `hr.employee`, auto-resolved/created for the submitter if needed (native `hr_expense`) |
| `submitter_user_id` | Many2one | Yes | Submitting `res.users`, synced with `employee_id.user_id` |
| `date` | Date | Yes | Expense date (native `hr_expense`) |
| `category` | Selection | Yes | Standardized DevProjectOps category (`travel`, `accommodation`, `meals`, `software`, `hardware`, `materials`, `other`) |
| `total_amount` / `total_amount_currency` | Monetary | Yes | Expense amount; must be strictly positive (native `hr_expense`) |
| `currency_id` | Many2one | Yes | Currency reference (native `hr_expense`) |
| `name` | Char | Yes | Expense description/summary; cannot be empty (native `hr_expense`) |
| `description` | Text | No | Additional internal notes (native `hr_expense`) |
| `receipt_file` / `receipt_filename` | Binary / Char | Conditional | Optional direct receipt upload alongside native `attachment_ids` / `message_main_attachment_id`; at least one receipt attachment is required on `action_submit()` |
| `recorded_cost` | Monetary | No (Computed) | Approved expense cost in expense currency (`0.0` if not `approved`; restricted to PM/Finance/Ops Manager) |
| `status` | Selection | Yes | DevProjectOps submission status (`draft`, `submitted`, `approved`, `rejected`), synced with `hr.expense.approval_state` |

`project.project` exposes `expense_ids` (`One2many('hr.expense', 'project_id')`) and `expense_count`.

#### 3.3.9 Invoice

**Model:** `projectops.invoice` (`mail.thread` — Custom Model, Step 6 Implemented)

| Field | Odoo field type | Required | Description |
|---|---|---|---|
| `project_id` | Many2one | Yes | Related `project.project` |
| `customer_id` | Many2one | No (Related) | Related `res.partner` from `project_id.customer_id` |
| `invoice_number` | Char | Yes | Unique invoice reference (`UNIQUE(invoice_number)`) |
| `amount` | Monetary | Yes | Invoice amount (`> 0`) |
| `currency_id` | Many2one | Yes | Currency reference (defaults to `project_id.currency_id`) |
| `issue_date` | Date | Yes | Issue date |
| `due_date` | Date | Yes | Payment due date (`>= issue_date`) |
| `status` | Selection | Yes | Lifecycle status (`draft`, `issued`, `partially_paid`, `paid`, `cancelled`) |
| `paid_amount` | Monetary | No (Computed) | Sum of recorded payments |
| `outstanding_balance` | Monetary | No (Computed) | `amount - paid_amount` |
| `is_overdue` | Boolean | No (Computed) | Searchable boolean; `True` when `status` is `issued`/`partially_paid`, `due_date < today`, and `outstanding_balance > 0` |
| `payment_ids` | One2many | No | Related `projectops.payment` records |

`project.project` exposes `invoice_ids`, `invoice_count`, `total_billed_amount`, `total_paid_amount`, `outstanding_billing_balance`, `overdue_invoice_count`, and `has_overdue_billing` (restricted to Project Manager, Finance Officer, and Operations Manager).

#### 3.3.10 Payment

**Model:** `projectops.payment` (Custom Model, Step 6 Implemented)

| Field | Odoo field type | Required | Description |
|---|---|---|---|
| `invoice_id` | Many2one | Yes | Related `projectops.invoice` |
| `project_id` | Many2one | No (Related) | Related `project.project` from `invoice_id.project_id` |
| `amount` | Monetary | Yes | Payment amount (`> 0`, total payments cannot exceed `invoice_id.amount`) |
| `currency_id` | Many2one | No (Related) | Currency reference from `invoice_id.currency_id` |
| `payment_date` | Date | Yes | Payment date |
| `payment_reference` | Char | No | Payment reference |
| `recorded_by_user_id` | Many2one | Yes | User who recorded the payment |

Full and partial payments are supported; overpayments are blocked, and `create`/`write`/`unlink` automatically recalculate parent invoice `status` (`issued` / `partially_paid` / `paid`).

#### 3.3.11 Approval Log

**Source model exists; field contract originally proposed:** `projectops.approval.log`

| Field | Odoo field type | Required | Description |
|---|---|---|---|
| `approver_user_id` | Many2one | Yes | User making the decision |
| `worklog_id` | Many2one | Conditional | Related worklog |
| `expense_id` | Many2one | Conditional | Related expense |
| `decision` | Selection | Yes | Approval decision |
| `decided_at` | Datetime | Yes | Decision timestamp |
| `comment` | Text | No | Approval or rejection comment |

Constraint: Each approval log entry must refer to exactly one worklog or one expense, not both.

Approval records must preserve the identity of the approver and the decision made.

### 3.4 Model relationships

The following relationships are based on the supplied ERD.

| Parent model | Related model | Relationship | Odoo field on child |
|---|---|---|---|
| Customer | Project | One-to-many | `customer_id` |
| User | Project | One-to-many | `owner_user_id` |
| Project | Project Assignment | One-to-many | `project_id` |
| User | Project Assignment | One-to-many | `user_id` |
| Project | Milestone | One-to-many | `project_id` |
| Project | Task | One-to-many | `project_id` |
| Milestone | Task | One-to-many | `milestone_id` |
| User | Task | One-to-many | `assignee_user_id` |
| Project | Worklog | One-to-many | `project_id` |
| Task | Worklog | One-to-many | `task_id` |
| User | Worklog | One-to-many | `user_id` |
| Project | Expense | One-to-many | `project_id` |
| User | Expense | One-to-many | `submitter_user_id` |
| Project | Invoice | One-to-many | `project_id` |
| Invoice | Payment | One-to-many | `invoice_id` |
| User | Approval Log | One-to-many | `approver_user_id` |
| Worklog | Approval Log | One-to-many | `worklog_id` |
| Expense | Approval Log | One-to-many | `expense_id` |

#### Relationship rules

1. Every project must belong to one customer.
2. Every project must have one designated owner.
3. A project may have multiple assignments, milestones, tasks, worklogs, expenses and invoices.
4. A task may optionally belong to a milestone.
5. A worklog may optionally reference a task.
6. An invoice may have multiple payment records.
7. Approval history must identify the user who made each decision.
8. Project assignments must prevent duplicate assignments for the same project and user (`UNIQUE(project_id, user_id)`).

## 4. Data Integrity and Business Constraints

The following requirements affect the data model and must be enforced in server-side model logic and, where appropriate, database constraints:

- Project codes must be unique.
- A project's end date must not be earlier than its start date.
- Project contract value and cost budget must follow the agreed non-negative validation rules.
- A user should not have duplicate assignments to the same project.
- Task progress must remain between 0 and 100.
- A worklog must retain the hourly cost rate applicable when it was recorded. Later changes to a user's rate must not change historical worklog cost.
- Only approved worklogs and approved expenses contribute to recorded project cost.
- A user must not approve their own worklog or expense.
- Approval actions must record the responsible approver and action history.
- Each approval log entry must refer to exactly one worklog or one expense, not both.
- Invoice numbers must be unique.
- Monetary calculations must use the project's agreed currency and precision rules.

Workflow states, reviewer policy, cost calculation rules, billing/payment constraints, project completion guards, and health thresholds are recorded in [workflows-and-business-rules.md](workflows-and-business-rules.md). Treat a rule as implemented only where source and tests support it.

## 5. Security Architecture

Access control will use Odoo security groups, model access rights and record rules. Sensitive operations, including approval and financial calculations, must also be checked on the server side. Hiding a menu or button is not sufficient protection.

The four internal roles are:

- **Owner / Operations Manager** — portfolio oversight and management-level project and financial visibility. Explicitly implies `base.group_partner_manager` (Contact Creation) in `projectops_security.xml` so the role can create and manage customer (`res.partner`) records out of the box.
- **Project Manager** — project delivery, milestones, tasks and review of submitted work, subject to agreed approval authority.
- **Finance Officer** — billing records, payment tracking and relevant financial information.
- **Team Member** — assigned work, task updates and submission of worklogs and expenses; no access to commercial data.

The implementation defines role groups and server-side access controls. Operations Managers may review across projects; Project Managers may review projects they own or actively manage; Team Members and Finance have no review authority. Finance has read-only Expense access, with a model-level mutation guard protecting against additive ACL inheritance. Customer login access is not implemented.

## 6. Shared Interfaces and Methods

These implemented method names are important integration points; inspect source for exact signatures and guards.

| Model | Method | Expected behavior |
|---|---|---|
| Worklog | `action_submit()` | Validate and submit a worklog |
| Worklog | `action_approve()` | Approve an eligible submitted worklog |
| Worklog | `action_reject()` | Reject a submitted worklog |
| Expense | `action_submit()` | Validate and submit an expense |
| Expense | `action_approve()` | Approve an eligible submitted expense |
| Expense | `action_reject()` | Reject a submitted expense |
| Task | `action_mark_done()` | Mark a task as completed after validation |
| Project | `action_activate()` | Activate an eligible project |
| Project | `action_complete()` | Complete a project according to agreed completion rules |
| Invoice | `action_register_payment()` | Register a payment against an invoice |

### 6.1 Interface expectations

**Worklog and expense components**
- Create records using the agreed field names.
- Submit records through the agreed submission methods.
- Expose the agreed status and approval information.

**Approval component**
- Read submitted records.
- Apply authorization and no-self-approval checks.
- Record the approver, decision, timestamp and comment.
- Update the submission status.

**Calculation component (Step 5 implemented)**
- Read approved worklogs and expenses only (`status == 'approved'`) when calculating `recorded_labour_cost`, `recorded_expense_cost`, and `recorded_project_cost`.
- Use the agreed `hourly_rate_snapshot` on `account.analytic.line` and `_get_recorded_cost_in_currency(target_currency)` on both worklogs and expenses.
- Compute `remaining_budget`, `budget_utilization`, `is_over_budget`, and `estimated_contribution` on `project.project` using `BR-24` and `BR-26`.

**Dashboard and reporting component**
- Read the agreed project, task, cost, billing and payment fields.
- Use the agreed calculation methods or computed fields rather than implementing separate conflicting formulas.

## 7. Current Contracts and UI Integration

Backend contracts and the principal DevProjectOps user interfaces below are implemented in source. Confirm any proposed contract change with the model owner before implementation. Source presence does not certify a current database upgrade or complete runtime acceptance.

1. **Project workspace:** Overview, Milestones & Tasks, Team, Worklogs, Expenses, Billing, and Financial Summary pages are integrated in the existing inherited Project form. Billing uses project invoice records and existing billing totals.
2. **Billing and payments:** Dedicated list/search/form views and actions exist for `projectops.invoice` and `projectops.payment`; Billing and Payments menus are under Financial Management. These custom models are not native Accounting integration.
3. **Dashboard and reporting:** Role-based landing dashboards for all four internal roles, portfolio monitoring, health indicators, analytical views, and the printable Project Summary report use existing model data and calculations.
4. **Next verification:** Perform a clean install/module upgrade and role-based end-to-end acceptance for the combined workspace, invoice/payment lifecycle, dashboard access, and report rendering. Static checks alone do not confirm runtime behavior.

Changes to shared models, fields, status values or method interfaces should be reviewed by affected team members and recorded in the shared technical contracts before implementation is changed.

## 8. Related Project Documents

- `project-overview-and-requirements.md` — project scope, actors and requirements.
- `workflows-and-business-rules.md` — business workflows, status transitions and calculations.
- `project-plan-and-team-governance.md` — implementation roadmap, responsibilities and team practices.
- `implementation-status.md` — current repository implementation baseline and test coverage.

Keep this document aligned with current source, the requirements, workflow decisions, and shared technical contracts. For current implementation and runtime status, see [implementation-status.md](implementation-status.md). Requirements in the overview remain product goals and do not imply that every UI is complete.
