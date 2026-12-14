# DevProjectOps --- Project Overview and Requirements

> **Implementation note:** This document records product requirements; it does not assert that every capability or screen is complete. For the current source-based implementation and the next delivery step, see [implementation-status.md](implementation-status.md) and [project-plan-and-team-governance.md](project-plan-and-team-governance.md).

The current implementation has progressed through the Project workspace, Worklog and Expense approval management, Recorded Costs and Budget Summary, Billing and Payment interfaces, and Dashboard/Reporting. These features are present in addon source; their presence does not certify an integrated database upgrade or end-to-end acceptance. This requirements document remains the product baseline, while [implementation-status.md](implementation-status.md) tracks current implementation and verification separately.

## 1. Project Overview

### 1.1 Project Background

Keradion Technology's software development work involves connected
information about client organizations, software projects, planned
deliveries, team contributions, project costs, and client billing. When
these details are spread across spreadsheets, conversations, notes, and
standalone tools, it can be difficult to maintain a consistent view of
delivery progress, responsibilities, budget use, recorded costs, and
outstanding payments.

DevProjectOps is an Odoo-based project operations platform designed for
software development companies and teams delivering software projects
for clients. It brings project planning, coordination, delivery
monitoring, team contributions, worklogs, expenses, approvals, project
costs, operational client billing, payments, dashboards, and reporting
together in one application. Its initial use is internal to Keradion
Technology. The approved product direction is methodology-neutral; it
does not require Scrum or Agile.

### 1.2 Project Purpose

The purpose of DevProjectOps is to support the planning and coordination
of software delivery while connecting delivery information with
project-level financial visibility. It gives management a consolidated
view of project progress, milestones, team effort, and relevant project
financial information, while enabling team members to manage assigned
development work and submit worklogs and expenses through the existing
approval process.

DevProjectOps is a focused project operations system, not a claim to
provide a complete software development lifecycle toolset. It is not
intended to replace a full accounting, payroll, human resources,
procurement, or inventory system.

### 1.3 Project Aim

To develop a focused project operations platform that helps Keradion
Technology plan, coordinate, and monitor client software projects and
their project-level financial information, with a product direction
suited to software development companies and teams delivering software
for clients.

## 2. Project Objectives

DevProjectOps aims to:

1.  Maintain client records and a structured software project register
    containing project ownership, assigned team, dates, contract value,
    and cost budget.
2.  Coordinate software delivery through milestones, development tasks,
    assignments, progress tracking, and overdue detection. Tasks may
    represent work such as frontend implementation, backend services,
    testing, or delivery preparation; these are examples, not new task
    categories or roles.
3.  Record developer and team-member work hours and project-related
    expenses through the existing submission and approval capabilities.
4.  Track client billing records for software projects, partial payments,
    outstanding balances, and overdue billing status.
5.  Provide project-level and portfolio-level dashboards for monitoring
    software delivery and relevant project measures using documented
    calculation rules.
6.  Protect information through role-appropriate access and maintain
    traceability of approval actions.
7.  Provide printable project summaries, user documentation, and
    acceptance tests for the main system capabilities.

## 3. Target Users and Roles

### 3.1 Intended Users

The initial users of DevProjectOps are Keradion Technology staff
involved in overseeing client software projects, coordinating delivery,
managing project finances, and completing assigned project work. The
existing role structure is retained for this context. Any additional
role or permission model requires a separate decision.

### 3.2 System Roles

| Role | Primary responsibilities |
|---|---|
| **Owner / Operations Manager** | Oversees the software project portfolio; monitors delivery progress, project budgets, delays, unpaid client balances, and project reports. |
| **Project Manager** | Coordinates software project delivery; organizes development tasks and milestones, monitors progress, and reviews submitted worklogs and expenses where authorized. |
| **Finance Officer** | Manages project-related financial records, including operational client billing and payment tracking; records full or partial client payments and monitors outstanding balances. |
| **Team Member** | Performs assigned software project work, views assigned tasks, updates task progress, and submits worklogs and project-related expenses for review. |

A client organization is represented through customer records and related
project and billing information. The current project scope does not
define a customer-facing login role.

## 4. Project Scope

### 4.1 In Scope --- Minimum Viable Product

The DevProjectOps MVP includes the following capabilities for software
development projects:

-   **Client and project register:** Maintain client records and
    software projects, including a unique project code, owner, assigned
    team, dates, contract value, and cost budget.
-   **Tasks and milestones:** Define software delivery milestones and
    project tasks, assign team members, track progress, and identify
    overdue work. Examples include implementation, testing, and delivery
    checkpoints; the MVP does not prescribe a development methodology.
-   **Worklogs and expenses:** Allow developers and other team members
    to submit hours worked on projects and project-related expenses,
    including supporting receipt attachments.
-   **Review and approval:** Support the review, approval, and rejection
    of submitted worklogs and expenses, with prevention of
    self-approval.
-   **Project cost tracking:** Record project costs using approved work
    hours and approved expenses.
-   **Billing and payments:** Maintain project-related billing records,
    record partial payments, calculate remaining balances, and identify
    overdue billing.
-   **Dashboards and metrics:** Present project-level and
    portfolio-level information, including recorded project cost, budget
    utilization, estimated project contribution, and outstanding
    billing.
-   **Project health indicators:** Display transparent Red, Amber,
    Green, or Grey indicators with the rule or trigger shown. These
    indicators provide early warnings for management attention.
-   **Security and auditability:** Enforce role-appropriate access on
    the server and maintain traceability of approval actions.
-   **Project reporting:** Provide a printable project summary report.
-   **Project handover materials:** Include fictional software-project
    demonstration data, application setup and user documentation, and
    acceptance tests covering the main workflow and role permissions.

### 4.2 Out of Scope for the MVP

The following capabilities are outside the MVP scope:

-   Full accounting and tax-compliance functionality.
-   Payroll and human resources management.
-   Procurement and inventory management.
-   Payment gateway integration.
-   A separate React or mobile front end.
-   AI functionality that approves submissions or makes operational
    decisions.

Potential later enhancements such as quotation links, reminders, CSV
exports, portals, and AI-assisted risk summaries are not part of the MVP
unless the project scope is formally revised.

Source-code repository integration, CI/CD pipelines, automated
deployment, sprint management, and a dedicated software issue tracker
are not approved MVP requirements in this document. Whether any of these
should be considered later remains a decision for the internship lead;
their common use in software teams does not make them part of DevProjectOps.

## 5. Functional Requirements

The following functional requirements describe the capabilities the MVP
must provide.

| ID | Requirement | Description |
|---|---|---|
| **FR-01** | Customer management | The system must allow authorized users to register and manage client organization records. |
| **FR-02** | Project management | The system must allow authorized users to create and manage client software projects linked to registered customer records. |
| **FR-03** | Task and milestone management | The system must support defining software-project tasks and delivery milestones, assigning work, and tracking progress. Examples may include frontend, backend, testing, and delivery work. |
| **FR-04** | Worklog submission | Team Members must be able to submit worklogs for software project work performed. |
| **FR-05** | Worklog approval | Authorized users must be able to review and approve or reject submitted worklogs. |
| **FR-06** | Expense submission | Team Members must be able to submit expenses related to software project delivery. |
| **FR-07** | Expense approval | Authorized users must be able to review and approve or reject submitted expenses. |
| **FR-08** | Project cost tracking | The system must record software project costs based on approved worklogs and approved expenses. |
| **FR-09** | Billing management | The system must support operational client billing and invoice records for software projects. |
| **FR-10** | Payment tracking | The system must allow Finance Officers to record full and partial client payments against project invoices. |
| **FR-11** | Project monitoring | The system must display software project delivery and relevant financial metrics. |
| **FR-12** | Project health indicators | The system must use transparent, rule-based indicators to flag potentially at-risk projects for management attention. |
| **FR-13** | Reporting | The system must support dashboards and printable project reports. |
| **FR-14** | Access and audit support | The system must support role-appropriate access and traceability of relevant actions. |

## 6. Non-Functional Requirements

The following non-functional requirements describe the expected quality
and operational characteristics of DevProjectOps.

| ID | Requirement | Description |
|---|---|---|
| **NFR-01** | Security | Users must only access information and perform actions they are authorized to access or perform. |
| **NFR-02** | Reliability | Project and financial calculations must be consistent and dependable. |
| **NFR-03** | Usability | Users should be able to understand relevant project information, assigned tasks, and record statuses without unnecessary difficulty. |
| **NFR-04** | Maintainability | The custom DevProjectOps functionality should be organized so that it can be maintained and extended without modifying Odoo core code. |
| **NFR-05** | Performance | Dashboards and ordinary system operations should respond within an acceptable time. |

## 7. Project Boundaries

DevProjectOps focuses on planning, coordinating, and monitoring client
software project delivery, with project-level financial visibility. It
provides operational billing and payment tracking, but it is not a
complete accounting solution or a complete software development
lifecycle platform. Its project health indicators inform management by
displaying transparent warnings; they do not make operational decisions
automatically. The product does not require Scrum or Agile.

The MVP is intended to deliver a complete, secure, documented, and
tested core workflow rather than a full ERP suite.
