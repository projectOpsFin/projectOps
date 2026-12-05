# ProjectOps Documentation

**Odoo 19 · Keradion Technology · module `projectops_core`**

This documentation set contains product requirements, business rules, architecture contracts, delivery guidance, and a source-based implementation tracker. Customer/project delivery, approvals, Financial Summary, Billing/Payments, Dashboard, and Reporting are implemented in source. Remaining runtime acceptance and handover are tracked separately.

## Documentation map

| Document | Use it for |
|---|---|
| [Implementation status](implementation-status.md) | Current implemented scope, remaining UI roadmap, verification caveats |
| [Project overview and requirements](project-overview-and-requirements.md) | Product goals, roles, scope, functional requirements |
| [Workflows and business rules](workflows-and-business-rules.md) | Workflow states, permissions, calculations and decisions |
| [System architecture and data design](system-architecture-and-data-design.md) | Implemented model mapping, relationships, security and integration contracts |
| [Project plan and team governance](project-plan-and-team-governance.md) | Delivery plan, owners, acceptance checks and next implementation steps |
| [Repository README](../README.md) | Repository entry point and developer context |

## Read in this order

1. Check [Implementation Status](implementation-status.md) to see what exists and what remains.
2. Read [Project Overview](project-overview-and-requirements.md) for intended product scope.
3. Use [Workflows and Business Rules](workflows-and-business-rules.md) for approved behavior.
4. Consult [System Architecture](system-architecture-and-data-design.md) for actual model and security contracts.
5. Follow [Project Plan](project-plan-and-team-governance.md) for the next delivery steps.

## Current implementation at a glance

The addon extends native Odoo Contacts, Project, Task, Timesheet, and Expense models, and defines custom milestone, assignment, approval-log, invoice, and payment models. It includes customer/project/delivery views, a Project workspace with Billing and Financial Summary tabs, worklog and expense workflows, reviewer queues, invoice/payment interfaces, portfolio dashboard and project reporting views, security, and a QWeb project summary report.

The custom invoice/payment records are ProjectOps models (`projectops.invoice` and `projectops.payment`); they do not use native accounting invoice/payment models. See the implementation tracker for feature detail and current runtime-validation caveats.

## Source-of-truth rule

Requirements describe intended product behavior. Architecture and workflow documents capture the agreed contract. The current Python/XML/security source establishes what is implemented; tests and actual Odoo runtime checks establish what has been verified. If documentation and code disagree, record the discrepancy and reconcile the docs rather than assuming proposed functionality exists.

## Documentation maintenance

Keep implementation status explicit: distinguish code present, static validation, module upgrade, and runtime-tested behavior. Update related technical contracts and this index when models, fields, permissions, workflows, views, or the roadmap change.

<sub>ProjectOps documentation · Keradion Technology</sub>
