# DevProjectOps

<div align="center">

**Software Development Project Operations Platform**

<sub>Odoo 19 Community · Python · PostgreSQL · XML · QWeb</sub>

<br/>

[Overview](#overview) · [Implementation status](#implementation-status) · [Architecture](#architecture) · [Getting started](#getting-started) · [Documentation](#documentation) · [Roadmap](#roadmap)

<br/>

![Status](https://img.shields.io/badge/status-implementation%20complete%20pending%20acceptance-blue)
![Platform](https://img.shields.io/badge/platform-Odoo%2019-purple)
![Database](https://img.shields.io/badge/database-PostgreSQL-336791)
![License](https://img.shields.io/badge/license-LGPL--3-blue)

</div>

> [!NOTE]
> **Core DevProjectOps functionality is implemented in the addon source.**
>
> Customer and project management, delivery workflows, approvals, project financial summaries, billing and payment screens, dashboards, and project reports are present. This reflects repository source; it does not by itself certify installation, database upgrade, or end-to-end acceptance.

---

## Overview

DevProjectOps is an Odoo-based project operations platform designed for software development companies and teams delivering software projects for clients. It supports project planning, coordination, delivery monitoring, team contributions, worklogs, expenses, approvals, project costs, operational client billing, payments, dashboards, and reporting. The platform is methodology-neutral and does not require Scrum or Agile.

It connects delivery information with project-level financial visibility:

```mermaid
flowchart LR
    C[Customer] --> P[Project]
    P --> D[Delivery]
    D --> W[Worklogs]
    D --> E[Expenses]
    W --> A[Approval]
    E --> A
    A --> COST[Recorded cost]
    P --> B[Billing]
    B --> PAY[Payments]
    COST --> VIEW[Budgets and health]
    PAY --> VIEW
```

The initial scope is Keradion Technology's software project operations, with an architecture intended for software development teams delivering projects for clients.

DevProjectOps is **not** a complete accounting, payroll, HR, procurement, or inventory system.

---

## Implementation status

The repository contains a substantial Odoo 19 implementation. Feature presence below reflects current source; runtime installation and role-based acceptance are tracked separately.

| Component | Status | What exists |
|:--|:--:|:--|
| Odoo add-on metadata | ![Implemented](https://img.shields.io/badge/implemented-brightgreen) | Odoo 19 manifest, dependencies, data loading and backend asset registration |
| DevProjectOps navigation | ![Implemented](https://img.shields.io/badge/implemented-brightgreen) | Customer, project, time/expense, financial management, approval and reporting menus |
| Custom and extended models | ![Implemented](https://img.shields.io/badge/implemented-brightgreen) | Native model extensions plus DevProjectOps milestone, assignment, approval, invoice and payment models |
| XML views | ![Implemented](https://img.shields.io/badge/implemented-brightgreen) | Customer, project workspace, delivery, worklog, expense, billing, payment and reporting views |
| Security groups and record rules | ![Implemented](https://img.shields.io/badge/implemented-brightgreen) | Role groups, model access, scoped project/financial rules and backend workflow guards |
| Access control CSV | ![Implemented](https://img.shields.io/badge/implemented-brightgreen) | Model ACLs, including reviewer wizard access |
| Customer and project management | ![Implemented](https://img.shields.io/badge/implemented-brightgreen) | Customer views and DevProjectOps project list/form/workspace |
| Tasks, milestones and assignments | ![Implemented](https://img.shields.io/badge/implemented-brightgreen) | Delivery models and project workspace interfaces |
| Worklogs and approvals | ![Implemented](https://img.shields.io/badge/implemented-brightgreen) | Submission, review, history, reviewer queue and recorded-cost integration |
| Expenses and approvals | ![Implemented](https://img.shields.io/badge/implemented-brightgreen) | Receipt workflow, review wizard, history, reviewer queue and Finance read-only guard |
| Costs and budget utilization | ![Implemented](https://img.shields.io/badge/implemented-brightgreen) | Approved costs and project Financial Summary tab |
| Billing and payments | ![Implemented](https://img.shields.io/badge/implemented-brightgreen) | Custom invoice/payment screens, menus and project Billing tab |
| Dashboards and health | ![Implemented](https://img.shields.io/badge/implemented-brightgreen) | Portfolio dashboard, project health, graph/pivot reporting views |
| PDF reports | ![Implemented](https://img.shields.io/badge/implemented-brightgreen) | QWeb project summary report |
| Automated tests | ![Implemented](https://img.shields.io/badge/implemented-brightgreen) | Odoo tests cover models, workflows, security, billing/payment and reporting; consult current execution evidence before claiming suite success |

### Current module boundary

```mermaid
flowchart TD
    U[Odoo user] --> W[Odoo web interface]
    W --> M[ProjectOps root menu]
    M --> MOD[projectops_core]
    MOD --> MAN[Manifest and menu XML]
    MOD --> MODELS[Business models]
    MOD --> SEC[Security]
    MOD --> VIEWS[Views, actions and menus]
    MOD --> RPT[QWeb reports]
    MOD --> TEST[Automated tests]
```

The diagram summarizes implemented source components. Database upgrade and end-to-end acceptance status should be recorded separately.

---

## Target MVP

The following is the approved product surface. The implementation snapshot above records which parts are present in source.

| Delivery | Financial operations | Management visibility |
|:--|:--|:--|
| Customers and projects | Approved labour costs | Project cost summary |
| Project ownership | Approved expense costs | Budget utilization |
| Milestones and tasks | Historical hourly-rate snapshots | Outstanding balances |
| Team assignments | Invoice records | Transparent project health |
| Worklog submission | Partial customer payments | Portfolio monitoring |
| Approval traceability | Estimated project contribution | Printable project reports |

### Intended roles

```mermaid
flowchart LR
    TM[Team Member] -->|submits| WL[Worklogs]
    TM -->|submits| EX[Expenses]
    PM[Project Manager] -->|approves| WL
    PM -->|approves| EX
    FO[Finance Officer] -->|manages| INV[Billing and payments]
    OP[Operations Owner] -->|monitors| DASH[Portfolio and reports]
```

| Role | Intended responsibility |
|:--|:--|
| Owner / Operations Manager | Portfolio oversight, progress, budgets, and outstanding balances |
| Project Manager | Delivery management, assignments, and authorized submission review |
| Finance Officer | Billing, payment tracking, and financial record management |
| Team Member | Assigned work and worklog or expense submission |

Customer-facing portal access is outside the current scope.

---

## Core business rules

These are the business rules guiding implementation. Consult the implementation tracker and source for current technical realization and verification status.

| Rule | Required interpretation |
|:--|:--|
| Approved labour only | Pending and rejected worklogs must not contribute to recorded cost |
| Approved expenses only | Pending and rejected expenses must not contribute to recorded cost |
| No self-approval | A user must not approve their own worklog or expense |
| Historical cost integrity | Worklogs must preserve the applicable hourly-rate snapshot |
| Partial payments | Multiple payments may apply to an invoice |
| Outstanding balance | Invoice amount minus payments received |
| Independent completion | Project completion must not depend on full invoice settlement |
| Explainable health | Every health indicator must expose its triggering rule |
| Contribution terminology | Use estimated project contribution, never net profit |
| Sensitive access | Protect financial records with server-side authorization |

Unresolved workflow, reversal, rounding, refund, threshold, and role-authority decisions are tracked in the project documentation.

---

## Architecture

### Implemented repository architecture

```mermaid
flowchart TD
    U[Odoo user] --> O[Odoo web interface]
    O --> M[ProjectOps menu]
    M --> C[projectops_core]
    C --> BASE[Odoo base module]
    C --> ORM[Odoo ORM]
    ORM --> PG[(PostgreSQL)]
```

The module currently contains:

```text
projectops_core/
├── __manifest__.py
├── models/       # Native model extensions and ProjectOps models
├── security/     # Groups, ACLs and record rules
├── views/        # Project, delivery, worklog, expense, billing and reporting UI
├── wizard/       # Worklog and expense review dialogs
├── report/       # QWeb project summary report
├── tests/        # Odoo model, workflow, security and reporting tests
├── upgrades/     # Versioned upgrade scripts
└── static/       # Assignment date field JavaScript asset
```

The addon extends native Odoo partner, project, task, timesheet and expense models and also defines DevProjectOps milestone, assignment, approval, invoice and payment models. Billing is DevProjectOps operational tracking; it is not an integration with native Odoo Accounting invoices or payments.

### Intended platform

| Technology | Role |
|:--|:--|
| Odoo 19 Community | ERP framework and native web interface |
| PostgreSQL | Persistent application database |
| Python | Custom Odoo models and server-side logic |
| XML | Menus and native Odoo views |
| QWeb | Printable Project Summary report |
| Odoo ORM | Model relationships, validation, access enforcement and business logic |

The module reuses `res.partner`, `project.project`, `project.task`, `account.analytic.line`, and `hr.expense`. DevProjectOps billing uses its own `projectops.invoice` and `projectops.payment` models; it does not provide accounting reconciliation.

---

## Repository structure

```text
projectops/
├── README.md
├── CONTRIBUTING.md
├── docs/
│   ├── README.md
│   ├── implementation-status.md
│   ├── project-overview-and-requirements.md
│   ├── project-plan-and-team-governance.md
│   ├── system-architecture-and-data-design.md
│   └── workflows-and-business-rules.md
└── projectops_core/
    ├── __manifest__.py
    ├── models/
    ├── security/
    ├── views/
    ├── wizard/
    ├── report/
    ├── tests/
    ├── upgrades/
    └── static/src/js/
```

This compact tree highlights current functional areas; consult `projectops_core/__manifest__.py` and the filesystem for exact files and load order.

---

## Getting started

> [!NOTE]
> The source implementation is present. A complete, verified installation and upgrade guide is still needed.

The project targets **Odoo 19 Community** and **PostgreSQL**, but the repository has not yet documented or validated the exact supported Python version, PostgreSQL version, addons path, server configuration, database initialization, or test command.

### Generic prerequisites

- Odoo 19 Community
- PostgreSQL
- Python compatible with the selected Odoo 19 environment
- A local Odoo addons directory

Exact versions and operating-system setup remain to be confirmed.

### Generic installation concept

The module must be discoverable through the Odoo server's configured addons path:

1. Place `projectops_core` in a discoverable addons directory.
2. Add that directory to the Odoo `addons-path` configuration.
3. Restart the Odoo server.
4. Update the Apps list.
5. Install **DevProjectOps**.

These are standard Odoo procedure steps, not commands already verified by this repository.

---

## Testing

An Odoo test suite exists under `projectops_core/tests/`. It covers model behavior, workflows, security, billing/payment and reporting. A test suite in source is not evidence that it passed in the current environment; consult current execution records before relying on runtime results.

Coverage includes scenarios such as:

- Server-side role and record authorization
- Worklog submission, approval, rejection, and correction
- Expense submission, approval, rejection, and correction
- Prevention of self-approval
- Approved-cost calculations
- Historical hourly-rate snapshots
- Budget utilization and zero or missing budgets
- Partial payments and outstanding balances
- Invoice and payment validation, lifecycle, and balance recalculation
- Project completion independently of invoice settlement

CI and coverage badges should be added when those systems are configured and their results can be verified.

---

## Documentation

| Product and scope | Architecture and workflow |
|:--|:--|
| [Project overview and requirements](docs/project-overview-and-requirements.md) | [System architecture and data design](docs/system-architecture-and-data-design.md) |
| [Project plan and team governance](docs/project-plan-and-team-governance.md) | [Workflows and business rules](docs/workflows-and-business-rules.md) |

The documentation combines requirements, agreed technical contracts, workflow rules, and implementation status. The source establishes implementation; actual test and Odoo runtime results establish verification.

Future documentation should include:

- Verified installation and configuration
- Developer environment setup
- Implemented data model and field reference
- Security and role-permission matrix
- User workflows
- Test plan and test execution
- Deployment and upgrade procedures
- Demo data and acceptance evidence

---

## Roadmap

```mermaid
flowchart LR
    F[1. Foundation] --> GAP[2. Fit-gap]
    GAP --> SEC[3. Security design]
    SEC --> CORE[4. Core models]
    CORE --> WORK[5. Workflows]
    WORK --> FIN[6. Billing and costs]
    FIN --> UI[7. Dashboards and reports]
    UI --> TEST[8. Tests and documentation]
```

| Phase | Priority |
|:--|:--|
| Foundation | Core Odoo 19 addon and dependencies implemented; environment guidance remains |
| Fit-gap | Native reuse and DevProjectOps custom model boundaries implemented |
| Security | Groups, access rules and workflow guards implemented; continue role-based verification |
| Core | Customer, project, task, milestone and assignment functionality implemented |
| Workflows | Worklog/expense submission, approval queues and history implemented |
| Financial | Recorded costs, budgets, custom invoices/payments and project workspace pages implemented |
| Visibility | Dashboard, project health, analytical views and QWeb report implemented |
| Quality | Installation/upgrade acceptance, repeatable role tests, demo data, user guidance and CI remain follow-up work |

---

## Scope boundaries

The current scope does not include:

- Full accounting or tax management
- Payroll or full HR management
- Procurement or inventory management
- Payment gateway integration
- A separate React or mobile frontend
- AI-driven approval or operational decisions
- Customer-facing portal access

---

## Screenshots

No application screenshots are available yet.

Real interface screenshots should be added only after stable DevProjectOps views exist. They will show:

- Project overview
- Delivery and assignments
- Approval workflow
- Financial summary
- Role-restricted records

No mock or AI-generated product screen should be presented as the implementation.

---

## Contributing

DevProjectOps is a Keradion Technology team project. Coordinate shared model, security, workflow, and documentation changes through review rather than working in isolation.

The repository includes `CONTRIBUTING.md`. It does not yet include:

- A code of conduct
- Issue or pull-request templates
- CI checks
- A release process
- A security reporting policy

---

## License

The module manifest declares **LGPL-3**, but a canonical repository-level `LICENSE` file is not currently present. Licensing should be confirmed before the repository is treated as formally published.

---

<div align="center">

**DevProjectOps** — *Keradion Technology*

<sub>Core implementation complete in source · Runtime acceptance and handover ongoing</sub>

</div>
