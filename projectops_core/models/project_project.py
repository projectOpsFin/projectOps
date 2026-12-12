# -*- coding: utf-8 -*-

from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import float_compare


class ProjectProject(models.Model):
    _inherit = 'project.project'

    project_code = fields.Char(
        string='Project Code',
        required=True,
        copy=False,
        readonly=True,
        default='New',
        index=True,
        tracking=True,
        help='Unique identifier for the project (auto-generated as PRJ-0001, PRJ-0002, ...).',
    )
    def _domain_owner_user_id(self):
        group = self.env.ref('projectops_core.group_projectops_project_manager', raise_if_not_found=False)
        if group:
            return [('share', '=', False), ('active', '=', True), ('all_group_ids', 'in', [group.id])]
        return [('share', '=', False), ('active', '=', True)]

    customer_id = fields.Many2one(
        'res.partner',
        string='Customer',
        required=True,
        tracking=True,
        domain="[('is_projectops_customer', '=', True), ('user_ids', 'not any', [('share', '=', False)]), '|', ('company_id', '=?', company_id), ('company_id', '=', False)]",
        help='Associated customer for this project.',
    )
    owner_user_id = fields.Many2one(
        'res.users',
        string='Project Owner',
        required=True,
        default=lambda self: self.env.user,
        domain=_domain_owner_user_id,
        tracking=True,
        help='Designated owner responsible for project oversight.',
    )
    start_date = fields.Date(
        string='Start Date',
        required=True,
        default=fields.Date.context_today,
        tracking=True,
        help='Project start date.',
    )
    end_date = fields.Date(
        string='Planned End Date',
        tracking=True,
        help='Planned completion date for the project.',
    )
    currency_id = fields.Many2one(
        'res.currency',
        string='Project Currency',
        compute='_compute_currency_id',
        store=True,
        readonly=False,
        default=lambda self: self.env.company.currency_id,
        help='Currency used for all project monetary calculations.',
    )
    contract_value = fields.Monetary(
        string='Contract Value',
        currency_field='currency_id',
        required=True,
        default=0.0,
        tracking=True,
        groups='projectops_core.group_projectops_project_manager,projectops_core.group_projectops_finance',
        help='Agreed total contract value for the project.',
    )
    cost_budget = fields.Monetary(
        string='Cost Budget',
        currency_field='currency_id',
        required=True,
        default=0.0,
        tracking=True,
        groups='projectops_core.group_projectops_project_manager,projectops_core.group_projectops_finance',
        help='Approved cost budget for labor and expenses.',
    )
    state = fields.Selection(
        selection=[
            ('draft', 'Draft'),
            ('in_progress', 'In Progress'),
            ('completed', 'Completed'),
        ],
        string='Project Status',
        default='draft',
        required=True,
        copy=False,
        tracking=True,
        index=True,
        help='Current lifecycle status of the project.',
    )
    assignment_ids = fields.One2many(
        'projectops.assignment',
        'project_id',
        string='Team Assignments',
        help='Team members assigned to this project and their designated roles.',
    )
    assigned_user_ids = fields.Many2many(
        'res.users',
        string='Assigned Team Members',
        compute='_compute_assigned_user_ids',
        store=True,
        help='All active users currently assigned to this project.',
    )
    manager_user_ids = fields.Many2many(
        'res.users',
        relation='project_project_manager_user_rel',
        column1='project_id',
        column2='user_id',
        string='Assigned Project Managers',
        compute='_compute_manager_user_ids',
        compute_sudo=True,
        store=True,
        help='Active users assigned with the Project Manager role on this project.',
    )
    projectops_milestone_ids = fields.One2many(
        'projectops.milestone',
        'project_id',
        string='ProjectOps Milestones',
        help='Milestones defined for this project.',
    )
    projectops_milestone_count = fields.Integer(
        string='ProjectOps Milestone Count',
        compute='_compute_projectops_milestone_count',
    )
    overdue_milestone_count = fields.Integer(
        string='Overdue Milestones',
        compute='_compute_overdue_milestones',
        help='Number of non-completed, non-cancelled milestones whose due date has passed.',
    )
    has_overdue_milestones = fields.Boolean(
        string='Has Overdue Milestones',
        compute='_compute_overdue_milestones',
        help='Indicates whether the project has at least one overdue milestone.',
    )
    task_count = fields.Integer(
        string='Active Task Count',
        compute='_compute_project_progress',
        store=True,
        help='Number of active non-cancelled tasks in this project.',
    )
    completed_task_count = fields.Integer(
        string='Completed Task Count',
        compute='_compute_project_progress',
        store=True,
        help='Number of active completed tasks in this project.',
    )
    progress = fields.Float(
        string='Progress (%)',
        compute='_compute_project_progress',
        store=True,
        help='Project delivery progress (%) = (Completed Tasks / Total Tasks) * 100 across active non-cancelled tasks.',
    )
    overdue_task_count = fields.Integer(
        string='Overdue Tasks',
        compute='_compute_overdue_tasks',
        help='Number of non-completed, non-cancelled tasks whose deadline has passed.',
    )
    has_overdue_tasks = fields.Boolean(
        string='Has Overdue Tasks',
        compute='_compute_overdue_tasks',
        search='_search_has_overdue_tasks',
        help='Indicates whether the project has at least one overdue task.',
    )
    worklog_ids = fields.One2many(
        'account.analytic.line',
        'project_id',
        string='Worklogs',
        help='Worklogs (timesheets) submitted for this project.',
    )
    worklog_count = fields.Integer(
        string='Worklog Count',
        compute='_compute_worklog_count',
    )
    expense_ids = fields.One2many(
        'hr.expense',
        'project_id',
        string='Expenses',
        help='Expenses submitted for this project.',
    )
    expense_count = fields.Integer(
        string='Expense Count',
        compute='_compute_expense_count',
    )
    approved_hours = fields.Float(
        string='Approved Hours',
        compute='_compute_project_costs',
        store=True,
        compute_sudo=True,
        digits=(16, 2),
        help='Total hours from approved worklogs on this project.',
    )
    recorded_labour_cost = fields.Monetary(
        string='Recorded Labour Cost',
        currency_field='currency_id',
        compute='_compute_project_costs',
        store=True,
        compute_sudo=True,
        groups='projectops_core.group_projectops_project_manager,projectops_core.group_projectops_finance',
        help='Total labour cost calculated strictly from approved worklogs.',
    )
    recorded_expense_cost = fields.Monetary(
        string='Recorded Expense Cost',
        currency_field='currency_id',
        compute='_compute_project_costs',
        store=True,
        compute_sudo=True,
        groups='projectops_core.group_projectops_project_manager,projectops_core.group_projectops_finance',
        help='Total expense cost calculated strictly from approved expenses.',
    )
    recorded_project_cost = fields.Monetary(
        string='Recorded Project Cost',
        currency_field='currency_id',
        compute='_compute_project_costs',
        store=True,
        compute_sudo=True,
        groups='projectops_core.group_projectops_project_manager,projectops_core.group_projectops_finance',
        help='Total recorded project cost (recorded labour cost + recorded expense cost).',
    )
    remaining_budget = fields.Monetary(
        string='Remaining Cost Budget',
        currency_field='currency_id',
        compute='_compute_budget_metrics',
        store=True,
        compute_sudo=True,
        groups='projectops_core.group_projectops_project_manager,projectops_core.group_projectops_finance',
        help='Remaining cost budget (cost budget - recorded project cost).',
    )
    budget_utilization = fields.Float(
        string='Budget Utilization (%)',
        compute='_compute_budget_metrics',
        store=True,
        compute_sudo=True,
        digits=(16, 2),
        groups='projectops_core.group_projectops_project_manager,projectops_core.group_projectops_finance',
        help='Percentage of cost budget utilized: (recorded project cost / cost budget) * 100.',
    )
    is_over_budget = fields.Boolean(
        string='Over Budget',
        compute='_compute_budget_metrics',
        store=True,
        compute_sudo=True,
        groups='projectops_core.group_projectops_project_manager,projectops_core.group_projectops_finance',
        help='True when cost budget is positive and recorded project cost exceeds cost budget.',
    )
    estimated_contribution = fields.Monetary(
        string='Estimated Project Contribution',
        currency_field='currency_id',
        compute='_compute_budget_metrics',
        store=True,
        compute_sudo=True,
        groups='projectops_core.group_projectops_project_manager,projectops_core.group_projectops_finance',
        help='Estimated project contribution (contract value - recorded project cost).',
    )
    invoice_ids = fields.One2many(
        'projectops.invoice',
        'project_id',
        string='Invoices',
        groups='projectops_core.group_projectops_project_manager,projectops_core.group_projectops_finance',
        help='Billing invoices associated with this project.',
    )
    invoice_count = fields.Integer(
        string='Invoice Count',
        compute='_compute_invoice_count',
        groups='projectops_core.group_projectops_project_manager,projectops_core.group_projectops_finance',
    )
    total_billed_amount = fields.Monetary(
        string='Total Billed Amount',
        currency_field='currency_id',
        compute='_compute_billing_metrics',
        store=True,
        compute_sudo=True,
        groups='projectops_core.group_projectops_project_manager,projectops_core.group_projectops_finance',
        help='Total amount across issued, partially paid, and paid project invoices.',
    )
    total_paid_amount = fields.Monetary(
        string='Total Paid Amount',
        currency_field='currency_id',
        compute='_compute_billing_metrics',
        store=True,
        compute_sudo=True,
        groups='projectops_core.group_projectops_project_manager,projectops_core.group_projectops_finance',
        help='Total customer payments received across active project invoices.',
    )
    invoice_creation_eligible = fields.Boolean(
        string='Eligible for Invoice Creation',
        compute='_compute_invoice_creation_eligible',
        compute_sudo=True,
        search='_search_invoice_creation_eligible',
        groups='projectops_core.group_projectops_project_manager,projectops_core.group_projectops_finance,projectops_core.group_projectops_manager',
        help='Whether the project has both billable contract capacity and an unpaid contract balance.',
    )
    outstanding_billing_balance = fields.Monetary(
        string='Outstanding Billing Balance',
        currency_field='currency_id',
        compute='_compute_billing_metrics',
        store=True,
        compute_sudo=True,
        groups='projectops_core.group_projectops_project_manager,projectops_core.group_projectops_finance',
        help='Remaining unpaid billing balance (Total Billed Amount - Total Paid Amount).',
    )
    overdue_invoice_count = fields.Integer(
        string='Overdue Invoices',
        compute='_compute_overdue_invoices',
        groups='projectops_core.group_projectops_project_manager,projectops_core.group_projectops_finance',
        help='Number of issued or partially paid invoices past their due date.',
    )
    has_overdue_billing = fields.Boolean(
        string='Has Overdue Billing',
        compute='_compute_overdue_invoices',
        search='_search_has_overdue_billing',
        groups='projectops_core.group_projectops_project_manager,projectops_core.group_projectops_finance',
        help='True when the project has at least one overdue invoice.',
    )
    project_health = fields.Selection(
        selection=[
            ('green', 'Green'),
            ('amber', 'Amber'),
            ('red', 'Red'),
            ('grey', 'Grey'),
        ],
        string='Project Health',
        compute='_compute_project_health',
        compute_sudo=True,
        search='_search_project_health',
        help='Advisory project health indicator (Green, Amber, Red, or Grey).',
    )
    health_reason = fields.Text(
        string='Health Reason',
        compute='_compute_project_health',
        compute_sudo=True,
        help='Transparent explanation of the rule(s) triggering the current project health indicator.',
    )

    privacy_visibility = fields.Selection(
        default='followers',
    )

    _unique_project_code = models.Constraint(
        'UNIQUE(project_code)',
        'The project code must be unique.',
    )
    _check_project_dates = models.Constraint(
        'CHECK(end_date IS NULL OR start_date IS NULL OR end_date >= start_date)',
        'The planned end date cannot be earlier than the start date.',
    )
    _check_contract_value = models.Constraint(
        'CHECK(contract_value >= 0)',
        'Contract value must be non-negative.',
    )
    _check_cost_budget = models.Constraint(
        'CHECK(cost_budget >= 0)',
        'Cost budget must be non-negative.',
    )

    def _validate_project_customer(self, customer):
        if not customer:
            raise ValidationError("Every project must have a customer.")
        customer_sudo = customer.sudo()
        if not customer_sudo.is_projectops_customer or any(not u.share for u in customer_sudo.user_ids):
            raise ValidationError(
                "The selected customer must be a registered ProjectOps customer and cannot be an internal user."
            )

    def _validate_project_owner(self, owner):
        if not owner:
            raise ValidationError("Every project must have a designated owner.")
        owner_sudo = owner.sudo()
        if (
            owner_sudo.share
            or (not owner_sudo.active and owner_sudo.id != 1)
            or not owner_sudo.has_group('projectops_core.group_projectops_project_manager')
        ):
            raise ValidationError(
                "The selected Project Manager must be an active internal user belonging to the Project Manager security group."
            )

    def _validate_project_vals(self, vals, is_create=True):
        if is_create and not vals.get('customer_id') and not vals.get('partner_id'):
            raise ValidationError("Every project must have a customer.")
        if is_create and not vals.get('owner_user_id') and not vals.get('user_id'):
            raise ValidationError("Every project must have a designated owner.")
        if 'customer_id' in vals or 'partner_id' in vals:
            partner_id = vals.get('customer_id') if 'customer_id' in vals else vals.get('partner_id')
            self._validate_project_customer(self.env['res.partner'].browse(partner_id) if partner_id else self.env['res.partner'])
        if 'owner_user_id' in vals or 'user_id' in vals:
            user_id = vals.get('owner_user_id') if 'owner_user_id' in vals else vals.get('user_id')
            self._validate_project_owner(self.env['res.users'].browse(user_id) if user_id else self.env['res.users'])
        if 'project_code' in vals:
            code = vals.get('project_code')
            if not code or not str(code).strip():
                raise ValidationError("Project code cannot be empty.")
            duplicate = self.search([
                ('project_code', '=', str(code).strip()),
                ('id', 'not in', self.ids),
            ])
            if duplicate:
                raise ValidationError(f"Project code '{code}' already exists. Project codes must be unique.")
        start_date = vals.get('start_date') or (self.start_date if not is_create else None)
        end_date = vals.get('end_date') or (self.end_date if not is_create else None)
        if start_date and end_date and str(end_date) < str(start_date):
            raise ValidationError("The planned end date cannot be earlier than the start date.")
        if 'contract_value' in vals and vals.get('contract_value', 0.0) < 0.0:
            raise ValidationError("Contract value must be non-negative.")
        if 'cost_budget' in vals and vals.get('cost_budget', 0.0) < 0.0:
            raise ValidationError("Cost budget must be non-negative.")

    @api.depends('company_id')
    def _compute_currency_id(self):
        default_currency = self.env.company.currency_id
        for project in self:
            if not project.currency_id:
                project.currency_id = project.company_id.currency_id or default_currency

    @api.depends('assignment_ids.user_id', 'assignment_ids.active')
    def _compute_assigned_user_ids(self):
        for project in self:
            active_assignments = project.assignment_ids.filtered('active')
            project.assigned_user_ids = active_assignments.mapped('user_id')

    @api.depends('assignment_ids.user_id', 'assignment_ids.project_role', 'assignment_ids.active')
    def _compute_manager_user_ids(self):
        for project in self:
            manager_assignments = project.assignment_ids.filtered(
                lambda a: a.active and a.project_role == 'manager'
            )
            project.manager_user_ids = manager_assignments.mapped('user_id')

    @api.depends('projectops_milestone_ids')
    def _compute_projectops_milestone_count(self):
        for project in self:
            project.projectops_milestone_count = len(project.projectops_milestone_ids)

    @api.depends('worklog_ids')
    def _compute_worklog_count(self):
        for project in self:
            project.worklog_count = len(project.worklog_ids)

    @api.depends('expense_ids')
    def _compute_expense_count(self):
        for project in self:
            project.expense_count = len(project.expense_ids)

    @api.depends('invoice_ids')
    def _compute_invoice_count(self):
        for project in self:
            project.invoice_count = len(project.sudo().invoice_ids)

    @api.depends(
        'currency_id',
        'company_id',
        'invoice_ids.status',
        'invoice_ids.amount',
        'invoice_ids.paid_amount',
        'invoice_ids.currency_id',
        'invoice_ids.issue_date',
        'invoice_ids.payment_ids.amount',
        'invoice_ids.payment_ids.currency_id',
    )
    def _compute_billing_metrics(self):
        today = fields.Date.context_today(self)
        for project in self:
            project_sudo = project.sudo()
            target_currency = project_sudo.currency_id or project_sudo.company_id.currency_id
            company = project_sudo.company_id or self.env.company
            active_invoices = project_sudo.invoice_ids.filtered(
                lambda inv: inv.status in ('issued', 'partially_paid', 'paid')
            )
            billed = 0.0
            paid = 0.0
            for inv in active_invoices:
                inv_currency = inv.currency_id or target_currency
                inv_amount = inv.amount or 0.0
                # Amount actually received is the sum of recorded payments;
                # derive it from the payments themselves so eligibility
                # always reflects current payment information.
                inv_paid = sum(inv.payment_ids.mapped('amount'))
                if target_currency and inv_currency and inv_currency != target_currency:
                    conv_date = inv.issue_date or today
                    inv_amount = inv_currency._convert(inv_amount, target_currency, company, conv_date)
                    inv_paid = inv_currency._convert(inv_paid, target_currency, company, conv_date)
                billed += inv_amount
                paid += inv_paid

            if target_currency:
                billed = target_currency.round(billed)
                paid = target_currency.round(paid)
                balance = target_currency.round(billed - paid)
            else:
                balance = billed - paid

            project.total_billed_amount = billed
            project.total_paid_amount = paid
            project.outstanding_billing_balance = balance

    @api.depends(
        'contract_value',
        'total_billed_amount',
        'total_paid_amount',
        'currency_id',
        'company_id',
        'invoice_ids.status',
        'invoice_ids.amount',
        'invoice_ids.currency_id',
    )
    def _compute_invoice_creation_eligible(self):
        for project in self:
            currency = project.currency_id or project.company_id.currency_id or self.env.company.currency_id
            precision = currency.rounding if currency else 0.01
            contract_value = project.contract_value or 0.0
            # Draft invoices reserve contract capacity (see invoice creation
            # validation), so remaining billable value must subtract them too.
            draft_reserved = sum( 
                project.sudo().invoice_ids.filtered(
                    lambda invoice: invoice.status == 'draft'
                ).mapped('amount')
            ) # pyright: ignore[reportCallIssue]
            if currency:
                draft_reserved = currency.round(draft_reserved)
            remaining_billable = contract_value - (project.total_billed_amount or 0.0) - draft_reserved
            if currency:
                remaining_billable = currency.round(remaining_billable)
            project.invoice_creation_eligible = bool(
                float_compare(contract_value, 0.0, precision_rounding=precision) > 0
                and float_compare(
                    project.total_billed_amount or 0.0,
                    contract_value,
                    precision_rounding=precision,
                ) < 0
                and float_compare(
                    project.total_paid_amount or 0.0,
                    contract_value,
                    precision_rounding=precision,
                ) < 0
                and float_compare(
                    remaining_billable,
                    0.0,
                    precision_rounding=precision,
                ) > 0
            )

    def _search_invoice_creation_eligible(self, operator, value):
        if operator not in ('=', '!=') or not isinstance(value, bool):
            raise UserError("Unsupported search operator for invoice eligibility.")
        want_eligible = (operator == '=' and value) or (operator == '!=' and not value)
        projects = self.sudo().search([])
        projects._compute_billing_metrics()
        projects.invalidate_recordset(['invoice_creation_eligible'])
        eligible_ids = projects.filtered(lambda project: project.invoice_creation_eligible).ids
        if want_eligible:
            return [('id', 'in', eligible_ids)]
        return [('id', 'not in', eligible_ids)]

    @api.depends('invoice_ids.due_date', 'invoice_ids.outstanding_balance', 'invoice_ids.status')
    def _compute_overdue_invoices(self):
        for project in self:
            overdue = project.sudo().invoice_ids.filtered('is_overdue')
            project.overdue_invoice_count = len(overdue)
            project.has_overdue_billing = bool(overdue)

    def _search_has_overdue_billing(self, operator, value):
        if operator not in ('=', '!=') or not isinstance(value, bool):
            raise UserError("Unsupported search operator for has_overdue_billing.")
        want_overdue = (operator == '=' and value) or (operator == '!=' and not value)
        overdue_invoices = self.env['projectops.invoice'].sudo().search([('is_overdue', '=', True)])
        project_ids = overdue_invoices.mapped('project_id').ids
        if want_overdue:
            return [('id', 'in', project_ids)]
        return [('id', 'not in', project_ids)]

    @api.depends(
        'currency_id',
        'company_id',
        'worklog_ids.status',
        'worklog_ids.unit_amount',
        'worklog_ids.hourly_rate_snapshot',
        'worklog_ids.recorded_cost',
        'worklog_ids.currency_id',
        'worklog_ids.date',
        'expense_ids.status',
        'expense_ids.total_amount',
        'expense_ids.total_amount_currency',
        'expense_ids.recorded_cost',
        'expense_ids.currency_id',
        'expense_ids.date',
    )
    def _compute_project_costs(self):
        for project in self:
            project_sudo = project.sudo()
            target_currency = project_sudo.currency_id or project_sudo.company_id.currency_id
            approved_worklogs = project_sudo.worklog_ids.filtered(lambda w: w.status == 'approved')
            approved_expenses = project_sudo.expense_ids.filtered(lambda e: e.status == 'approved')

            approved_hours = sum(approved_worklogs.mapped('unit_amount')) # pyright: ignore[reportCallIssue]
            labour_cost = sum(w._get_recorded_cost_in_currency(target_currency) for w in approved_worklogs)
            expense_cost = sum(e._get_recorded_cost_in_currency(target_currency) for e in approved_expenses)

            if target_currency:
                labour_cost = target_currency.round(labour_cost)
                expense_cost = target_currency.round(expense_cost)
                total_cost = target_currency.round(labour_cost + expense_cost)
            else:
                total_cost = labour_cost + expense_cost

            project.approved_hours = round(approved_hours, 2)
            project.recorded_labour_cost = labour_cost
            project.recorded_expense_cost = expense_cost
            project.recorded_project_cost = total_cost

    @api.depends('cost_budget', 'contract_value', 'recorded_project_cost', 'currency_id', 'company_id')
    def _compute_budget_metrics(self):
        for project in self:
            project_sudo = project.sudo()
            currency = project_sudo.currency_id or project_sudo.company_id.currency_id
            cost = project_sudo.recorded_project_cost or 0.0
            budget = project_sudo.cost_budget or 0.0
            contract = project_sudo.contract_value or 0.0

            remaining = budget - cost
            contribution = contract - cost
            if currency:
                remaining = currency.round(remaining)
                contribution = currency.round(contribution)

            project.remaining_budget = remaining
            project.estimated_contribution = contribution
            if budget > 0.0:
                project.budget_utilization = round((cost / budget) * 100.0, 2)
                project.is_over_budget = cost > budget
            else:
                project.budget_utilization = 0.0
                project.is_over_budget = False

    @api.depends('task_ids.status', 'task_ids.active', 'task_ids.progress')
    def _compute_project_progress(self):
        for project in self:
            active_tasks = project.task_ids.filtered(lambda t: t.active and t.status != 'cancelled')
            total_count = len(active_tasks)
            project.task_count = total_count
            if not total_count:
                project.completed_task_count = 0
                project.progress = 0.0
            else:
                completed_count = len(active_tasks.filtered(lambda t: t.status == 'done'))
                project.completed_task_count = completed_count
                total_progress = sum((100.0 if t.status == 'done' else (t.progress or 0.0)) for t in active_tasks)
                project.progress = round(total_progress / total_count, 2)

    @api.depends('projectops_milestone_ids.due_date', 'projectops_milestone_ids.status')
    def _compute_overdue_milestones(self):
        today = fields.Date.context_today(self)
        for project in self:
            overdue = project.projectops_milestone_ids.filtered(
                lambda m: m.due_date and m.due_date < today and m.status not in ('completed', 'cancelled')
            )
            project.overdue_milestone_count = len(overdue)
            project.has_overdue_milestones = bool(overdue)

    def _is_commercial_user(self):
        """Return True if current user may view restricted commercial/financial data (BR-12)."""
        return (
            self.env.user.has_group('projectops_core.group_projectops_project_manager')
            or self.env.user.has_group('projectops_core.group_projectops_finance')
        )

    def _evaluate_project_health(self):
        """Evaluate advisory Red/Amber/Green/Grey health and separate delivery vs commercial triggers."""
        self.ensure_one()
        project_sudo = self.sudo()
        if project_sudo.state == 'draft':
            return 'grey', ['Project is in Draft status (not yet active).'], []
        if project_sudo.state == 'completed':
            return 'grey', ['Project is Completed.'], []

        red_delivery = []
        red_commercial = []
        amber_delivery = []
        amber_commercial = []

        if project_sudo.is_over_budget:
            red_commercial.append(f"Over cost budget ({project_sudo.budget_utilization:.2f}% utilized).")
        if project_sudo.overdue_task_count >= 3:
            red_delivery.append(f"{project_sudo.overdue_task_count} overdue tasks (threshold: >= 3).")
        if project_sudo.overdue_milestone_count > 0:
            red_delivery.append(f"{project_sudo.overdue_milestone_count} overdue milestone(s).")
        if project_sudo.has_overdue_billing:
            red_commercial.append(f"{project_sudo.overdue_invoice_count} overdue invoice(s).")

        if red_delivery or red_commercial:
            return 'red', red_delivery, red_commercial

        if project_sudo.cost_budget > 0.0 and project_sudo.budget_utilization >= 80.0:
            amber_commercial.append(
                f"Budget utilization at {project_sudo.budget_utilization:.2f}% (warning threshold: >= 80%)."
            )
        if 0 < project_sudo.overdue_task_count < 3:
            amber_delivery.append(f"{project_sudo.overdue_task_count} overdue task(s).")
        if project_sudo.cost_budget <= 0.0:
            amber_commercial.append("Cost budget is not configured (<= 0).")

        if amber_delivery or amber_commercial:
            return 'amber', amber_delivery, amber_commercial

        return 'green', ['All delivery, budget, and billing indicators are within normal thresholds.'], []

    @api.depends(
        'state',
        'cost_budget',
        'recorded_project_cost',
        'budget_utilization',
        'is_over_budget',
        'task_ids.deadline',
        'task_ids.date_deadline',
        'task_ids.status',
        'task_ids.is_closed',
        'task_ids.active',
        'projectops_milestone_ids.due_date',
        'projectops_milestone_ids.status',
        'invoice_ids.due_date',
        'invoice_ids.outstanding_balance',
        'invoice_ids.status',
    )
    def _compute_project_health(self):
        is_commercial = self._is_commercial_user()
        for project in self:
            health, delivery_reasons, commercial_reasons = project._evaluate_project_health()
            project.project_health = health
            if is_commercial:
                reasons = delivery_reasons + commercial_reasons
            else:
                reasons = list(delivery_reasons)
                if not reasons and commercial_reasons:
                    reasons = ['Project requires management attention (commercial details restricted).']
            project.health_reason = ' '.join(reasons)

    def _search_project_health(self, operator, value):
        supported = ('=', '!=', 'in', 'not in')
        if operator not in supported:
            raise UserError("Unsupported search operator for project_health.")
        target_values = set(value) if hasattr(value, '__iter__') and not isinstance(value, str) else {value}
        all_projects = self.sudo().search([])
        matched_ids = []
        for project in all_projects:
            health, _, _ = project._evaluate_project_health()
            is_match = health in target_values
            if (operator in ('=', 'in') and is_match) or (operator in ('!=', 'not in') and not is_match):
                matched_ids.append(project.id)
        return [('id', 'in', matched_ids)]

    @api.depends('task_ids.deadline', 'task_ids.date_deadline', 'task_ids.status', 'task_ids.is_closed', 'task_ids.active')
    def _compute_overdue_tasks(self):
        for project in self:
            overdue = project.task_ids.filtered(lambda t: t.active and t.is_overdue)
            project.overdue_task_count = len(overdue)
            project.has_overdue_tasks = bool(overdue)

    def _search_has_overdue_tasks(self, operator, value):
        if operator not in ('=', '!=') or not isinstance(value, bool):
            raise UserError("Unsupported search operator for has_overdue_tasks.")
        want_overdue = (operator == '=' and value) or (operator == '!=' and not value)
        overdue_tasks = self.env['project.task'].search([('is_overdue', '=', True), ('active', '=', True)])
        project_ids = overdue_tasks.mapped('project_id').ids
        if want_overdue:
            return [('id', 'in', project_ids)]
        return [('id', 'not in', project_ids)]

    # Synchronize ProjectOps fields with native Odoo project.project fields
    @api.onchange('customer_id')
    def _onchange_customer_id(self):
        if self.customer_id:
            self.partner_id = self.customer_id

    @api.onchange('owner_user_id')
    def _onchange_owner_user_id(self):
        if self.owner_user_id:
            self.user_id = self.owner_user_id

    @api.onchange('start_date')
    def _onchange_start_date(self):
        if self.start_date:
            self.date_start = self.start_date

    @api.onchange('end_date')
    def _onchange_end_date(self):
        if self.end_date:
            self.date = self.end_date

    @api.model
    def _get_next_project_code_number(self):
        """Return the next available sequential integer for PRJ-XXXX codes."""
        existing_codes = self.sudo().search([
            ('project_code', '=like', 'PRJ-%'),
        ]).mapped('project_code')
        max_num = 0
        for code in existing_codes:
            suffix = code[4:]
            if suffix.isdigit():
                max_num = max(max_num, int(suffix))
        return max_num + 1

    @api.model_create_multi
    def create(self, vals_list):
        next_num = None
        for vals in vals_list:
            if not vals.get('project_code') or str(vals.get('project_code')).strip() in ('', 'New'):
                if next_num is None:
                    next_num = self._get_next_project_code_number()
                vals['project_code'] = f'PRJ-{next_num:04d}'
                next_num += 1
            self._validate_project_vals(vals, is_create=True)
            if 'customer_id' in vals and 'partner_id' not in vals:
                vals['partner_id'] = vals['customer_id']
            elif 'partner_id' in vals and 'customer_id' not in vals:
                vals['customer_id'] = vals['partner_id']

            if 'owner_user_id' in vals and 'user_id' not in vals:
                vals['user_id'] = vals['owner_user_id']
            elif 'user_id' in vals and 'owner_user_id' not in vals:
                vals['owner_user_id'] = vals['user_id']

            if 'start_date' in vals and 'date_start' not in vals:
                vals['date_start'] = vals['start_date']
            elif 'date_start' in vals and 'start_date' not in vals:
                vals['start_date'] = vals['date_start']

            if 'end_date' in vals and 'date' not in vals:
                vals['date'] = vals['end_date']
            elif 'date' in vals and 'end_date' not in vals:
                vals['end_date'] = vals['date']

            if vals.get('state') == 'completed':
                raise UserError("Only in-progress projects can be marked as completed.")

        return super().create(vals_list)

    def write(self, vals):
        self._validate_project_vals(vals, is_create=False)
        if vals.get('state') == 'completed':
            to_complete = self.filtered(lambda p: p.state != 'completed')
            if to_complete:
                to_complete._validate_can_complete()
        if 'customer_id' in vals and 'partner_id' not in vals:
            vals['partner_id'] = vals['customer_id']
        elif 'partner_id' in vals and 'customer_id' not in vals:
            vals['customer_id'] = vals['partner_id']

        if 'owner_user_id' in vals and 'user_id' not in vals:
            vals['user_id'] = vals['owner_user_id']
        elif 'user_id' in vals and 'owner_user_id' not in vals:
            vals['owner_user_id'] = vals['user_id']

        if 'start_date' in vals and 'date_start' not in vals:
            vals['date_start'] = vals['start_date']
        elif 'date_start' in vals and 'start_date' not in vals:
            vals['start_date'] = vals['date_start']

        if 'end_date' in vals and 'date' not in vals:
            vals['date'] = vals['end_date']
        elif 'date' in vals and 'end_date' not in vals:
            vals['end_date'] = vals['date']

        return super().write(vals)

    @api.constrains('project_code')
    def _check_project_code_unique(self):
        for project in self:
            if not project.project_code or not project.project_code.strip():
                raise ValidationError("Project code cannot be empty.")
            duplicate = self.search([
                ('project_code', '=', project.project_code.strip()),
                ('id', '!=', project.id),
            ])
            if duplicate:
                raise ValidationError(f"Project code '{project.project_code}' already exists. Project codes must be unique.")

    @api.constrains('start_date', 'end_date')
    def _check_dates_consistency(self):
        for project in self:
            if project.start_date and project.end_date and project.end_date < project.start_date:
                raise ValidationError("The planned end date cannot be earlier than the start date.")

    @api.constrains('contract_value', 'cost_budget')
    def _check_financial_values(self):
        for project in self:
            if project.contract_value < 0.0:
                raise ValidationError("Contract value must be non-negative.")
            if project.cost_budget < 0.0:
                raise ValidationError("Cost budget must be non-negative.")

    @api.constrains('customer_id')
    def _check_customer_required(self):
        for project in self:
            self._validate_project_customer(project.customer_id)

    @api.constrains('owner_user_id')
    def _check_owner_required(self):
        for project in self:
            self._validate_project_owner(project.owner_user_id)

    # Lifecycle workflow methods
    def action_activate(self):
        is_ops = self.env.user.has_group('projectops_core.group_projectops_manager')
        is_pm = self.env.user.has_group('projectops_core.group_projectops_project_manager')
        if not self.env.su and not is_pm:
            raise AccessError("Only an authorized Project Manager or Operations Manager can activate a project.")
        for project in self:
            if not self.env.su and not is_ops:
                is_owner = project.owner_user_id == self.env.user
                is_assigned_mgr = bool(project.assignment_ids.filtered(
                    lambda a: a.active and a.user_id == self.env.user and a.project_role == 'manager'
                ))
                if not (is_owner or is_assigned_mgr):
                    raise AccessError(
                        "Project Managers can only activate projects they own or actively manage."
                    )
            if project.state != 'draft':
                raise UserError("Only draft projects can be activated.")
            if not project.customer_id:
                raise UserError("A customer must be assigned before activating the project.")
            if not project.owner_user_id:
                raise UserError("An owner must be designated before activating the project.")
            project.state = 'in_progress'

    def _validate_can_complete(self):
        is_ops = self.env.user.has_group('projectops_core.group_projectops_manager')
        is_pm = self.env.user.has_group('projectops_core.group_projectops_project_manager')
        if not self.env.su and not is_pm:
            raise AccessError("Only an authorized Project Manager or Operations Manager can complete a project.")

        for project in self:
            if not self.env.su and not is_ops:
                is_owner = project.owner_user_id == self.env.user
                is_assigned_mgr = bool(project.assignment_ids.filtered(
                    lambda a: a.active and a.user_id == self.env.user and a.project_role == 'manager'
                ))
                if not (is_owner or is_assigned_mgr):
                    raise AccessError(
                        "Project Managers can only complete projects they own or actively manage."
                    )
            if project.state != 'in_progress':
                raise UserError("Only in-progress projects can be marked as completed.")

            incomplete_tasks = project.sudo().task_ids.filtered(lambda t: t.status != 'done')
            incomplete_milestones = project.sudo().projectops_milestone_ids.filtered(
                lambda m: m.status != 'completed'
            )
            if incomplete_tasks and incomplete_milestones:
                raise ValidationError(
                    f"Cannot complete project while {len(incomplete_tasks)} task(s) are incomplete "
                    f"and {len(incomplete_milestones)} milestone(s) are incomplete."
                )
            if incomplete_tasks:
                raise ValidationError(
                    f"Cannot complete project while {len(incomplete_tasks)} task(s) are incomplete."
                )
            if incomplete_milestones:
                raise ValidationError(
                    f"Cannot complete project while {len(incomplete_milestones)} milestone(s) are incomplete."
                )

            pending_worklogs = project.sudo().worklog_ids.filtered(lambda w: w.status == 'submitted')
            if pending_worklogs:
                raise UserError(
                    f"Cannot complete project while {len(pending_worklogs)} submitted worklog(s) await approval."
                )

            pending_expenses = project.sudo().expense_ids.filtered(lambda e: e.status == 'submitted')
            if pending_expenses:
                raise UserError(
                    f"Cannot complete project while {len(pending_expenses)} submitted expense(s) await approval."
                )

    def action_complete(self):
        self._validate_can_complete()
        for project in self:
            project.state = 'completed'

    def action_reset_draft(self):
        for project in self:
            if project.state == 'completed' and not self.env.user.has_group('projectops_core.group_projectops_manager'):
                raise UserError("Only an Operations Manager can reopen a completed project.")
            project.state = 'draft'

    def get_project_dashboard_data(self):
        """Return project-level dashboard metrics, enforcing BR-12 commercial visibility."""
        self.ensure_one()
        self.check_access('read')
        is_commercial = self._is_commercial_user()
        data = {
            'project_id': self.id,
            'project_code': self.project_code,
            'name': self.name,
            'customer_id': self.customer_id.id,
            'customer_name': self.customer_id.name,
            'owner_user_id': self.owner_user_id.id,
            'owner_name': self.owner_user_id.name,
            'state': self.state,
            'start_date': self.start_date,
            'end_date': self.end_date,
            'progress': self.progress,
            'task_count': self.task_count,
            'completed_task_count': self.completed_task_count,
            'overdue_task_count': self.overdue_task_count,
            'has_overdue_tasks': self.has_overdue_tasks,
            'milestone_count': self.projectops_milestone_count,
            'overdue_milestone_count': self.overdue_milestone_count,
            'has_overdue_milestones': self.has_overdue_milestones,
            'approved_hours': self.approved_hours,
            'project_health': self.project_health,
            'health_reason': self.health_reason,
        }
        if is_commercial:
            data.update({
                'currency_id': self.currency_id.id,
                'currency_name': self.currency_id.name,
                'contract_value': self.contract_value,
                'cost_budget': self.cost_budget,
                'recorded_labour_cost': self.recorded_labour_cost,
                'recorded_expense_cost': self.recorded_expense_cost,
                'recorded_project_cost': self.recorded_project_cost,
                'remaining_budget': self.remaining_budget,
                'budget_utilization': self.budget_utilization,
                'is_over_budget': self.is_over_budget,
                'estimated_contribution': self.estimated_contribution,
                'total_billed_amount': self.total_billed_amount,
                'total_paid_amount': self.total_paid_amount,
                'outstanding_billing_balance': self.outstanding_billing_balance,
                'overdue_invoice_count': self.overdue_invoice_count,
                'has_overdue_billing': self.has_overdue_billing,
            })
        return data

    @api.model
    def get_portfolio_dashboard_data(self, domain=None):
        """Return portfolio-level dashboard metrics across projects visible to the current user."""
        projects = self.search(domain or [])
        is_commercial = self._is_commercial_user()
        by_state = {'draft': 0, 'in_progress': 0, 'completed': 0}
        by_health = {'green': 0, 'amber': 0, 'red': 0, 'grey': 0}

        for project in projects:
            if project.state in by_state:
                by_state[project.state] += 1
            if project.project_health in by_health:
                by_health[project.project_health] += 1

        total_projects = len(projects)
        result = {
            'total_projects': total_projects,
            'by_state': by_state,
            'by_health': by_health,
            'overdue_task_projects_count': len(projects.filtered('has_overdue_tasks')),
            'overdue_milestone_projects_count': len(projects.filtered('has_overdue_milestones')),
            'total_approved_hours': round(sum(projects.mapped('approved_hours')), 2),# pyright: ignore[reportCallIssue]
            'average_progress': round(sum(projects.mapped('progress')) / total_projects, 2) if total_projects else 0.0, # pyright: ignore[reportCallIssue]
            'projects': [p.get_project_dashboard_data() for p in projects],
        }

        if is_commercial:
            company = self.env.company
            target_currency = company.currency_id
            today = fields.Date.context_today(self)

            def _to_company_currency(project, amount):
                proj_currency = project.currency_id or target_currency
                if target_currency and proj_currency and proj_currency != target_currency:
                    return proj_currency._convert(amount, target_currency, company, today)
                return amount

            total_contract = sum(_to_company_currency(p, p.contract_value) for p in projects)
            total_budget = sum(_to_company_currency(p, p.cost_budget) for p in projects)
            total_labour = sum(_to_company_currency(p, p.recorded_labour_cost) for p in projects)
            total_expense = sum(_to_company_currency(p, p.recorded_expense_cost) for p in projects)
            total_cost = sum(_to_company_currency(p, p.recorded_project_cost) for p in projects)
            total_remaining = sum(_to_company_currency(p, p.remaining_budget) for p in projects)
            total_contribution = sum(_to_company_currency(p, p.estimated_contribution) for p in projects)
            total_billed = sum(_to_company_currency(p, p.total_billed_amount) for p in projects)
            total_paid = sum(_to_company_currency(p, p.total_paid_amount) for p in projects)
            total_outstanding = sum(_to_company_currency(p, p.outstanding_billing_balance) for p in projects)

            if target_currency:
                total_contract = target_currency.round(total_contract)
                total_budget = target_currency.round(total_budget)
                total_labour = target_currency.round(total_labour)
                total_expense = target_currency.round(total_expense)
                total_cost = target_currency.round(total_cost)
                total_remaining = target_currency.round(total_remaining)
                total_contribution = target_currency.round(total_contribution)
                total_billed = target_currency.round(total_billed)
                total_paid = target_currency.round(total_paid)
                total_outstanding = target_currency.round(total_outstanding)

            result.update({
                'currency_id': target_currency.id if target_currency else False,
                'currency_name': target_currency.name if target_currency else '',
                'total_contract_value': total_contract,
                'total_cost_budget': total_budget,
                'total_recorded_labour_cost': total_labour,
                'total_recorded_expense_cost': total_expense,
                'total_recorded_project_cost': total_cost,
                'total_remaining_budget': total_remaining,
                'portfolio_budget_utilization': round((total_cost / total_budget) * 100.0, 2) if total_budget > 0.0 else 0.0,
                'total_estimated_contribution': total_contribution,
                'total_billed_amount': total_billed,
                'total_paid_amount': total_paid,
                'total_outstanding_balance': total_outstanding,
                'over_budget_projects_count': len(projects.filtered('is_over_budget')),
                'overdue_billing_projects_count': len(projects.filtered('has_overdue_billing')),
            })

        return result

    @api.model
    def get_owner_dashboard_data(self):
        """Return Owner / Operations Manager landing page metrics with server-side role check."""
        if not self.env.user.has_group('projectops_core.group_projectops_manager'):
            raise AccessError("Only an Owner / Operations Manager can access the Owner Dashboard.")

        portfolio = self.get_portfolio_dashboard_data()
        overdue_tasks_count = self.env['project.task'].search_count([
            ('project_id', '!=', False),
            ('is_overdue', '=', True),
        ])
        unpaid_invoices_count = self.env['projectops.invoice'].search_count([
            ('status', 'in', ('issued', 'partially_paid')),
            ('outstanding_balance', '>', 0.0),
        ])
        by_health = portfolio.get('by_health', {})
        attention_projects_count = by_health.get('red', 0) + by_health.get('amber', 0)
        today = fields.Date.context_today(self)

        return {
            **portfolio,
            'user_name': self.env.user.name,
            'today_label': f"{today.strftime('%b')} {today.day}, {today.year}",
            'active_projects_count': portfolio.get('by_state', {}).get('in_progress', 0),
            'overdue_tasks_count': overdue_tasks_count,
            'attention_projects_count': attention_projects_count,
            'unpaid_invoices_count': unpaid_invoices_count,
        }

    @api.model
    def get_pm_dashboard_data(self):
        """Return Project Manager landing page metrics scoped to owned/managed projects."""
        if not self.env.user.has_group('projectops_core.group_projectops_project_manager'):
            raise AccessError("Only a Project Manager can access the Project Manager Dashboard.")

        uid = self.env.uid
        managed_domain = [
            '|',
            ('owner_user_id', '=', uid),
            ('assignment_ids', 'any', [
                ('user_id', '=', uid),
                ('project_role', '=', 'manager'),
                ('active', '=', True),
            ]),
        ]
        portfolio = self.get_portfolio_dashboard_data(managed_domain)
        managed_project_ids = [p['project_id'] for p in portfolio.get('projects', [])]

        today = fields.Date.context_today(self)
        Task = self.env['project.task']
        tasks_in_progress_count = Task.search_count([
            ('project_id', 'in', managed_project_ids),
            ('status', '=', 'in_progress'),
        ]) if managed_project_ids else 0
        overdue_tasks_count = Task.search_count([
            ('project_id', 'in', managed_project_ids),
            ('is_overdue', '=', True),
        ]) if managed_project_ids else 0

        # Tasks requiring attention: overdue or due within the next 3 days
        soon_cutoff = today + timedelta(days=3)
        attention_tasks_recs = Task.search([
            ('project_id', 'in', managed_project_ids),
            ('status', 'not in', ('done', 'cancelled')),
            ('is_closed', '=', False),
            '|',
            ('is_overdue', '=', True),
            '&',
            ('deadline', '!=', False),
            ('deadline', '<=', soon_cutoff),
        ], order='deadline asc, id asc', limit=6) if managed_project_ids else Task.browse()

        attention_tasks = []
        for task in attention_tasks_recs:
            eff_date = task.deadline or (task.date_deadline.date() if task.date_deadline else False)
            if eff_date and eff_date < today:
                delta = (today - eff_date).days
                due_label = f"Overdue {delta} day" if delta == 1 else f"Overdue {delta} days"
                due_tone = 'danger'
            elif eff_date == today:
                due_label = "Due today"
                due_tone = 'warning'
            elif eff_date == today + timedelta(days=1):
                due_label = "Due tomorrow"
                due_tone = 'info'
            elif eff_date:
                delta = (eff_date - today).days
                due_label = f"Due in {delta} days"
                due_tone = 'info'
            else:
                due_label = "Attention"
                due_tone = 'info'

            assignee_name = task.assignee_user_id.name or (
                task.user_ids[:1].name if task.user_ids else 'Unassigned'
            )
            attention_tasks.append({
                'task_id': task.id,
                'name': task.name,
                'assignee_name': assignee_name,
                'due_label': due_label,
                'due_tone': due_tone,
            })

        # Pending approvals (submitted items on owned/managed projects, excluding self-submissions)
        Worklog = self.env['account.analytic.line']
        Expense = self.env['hr.expense']
        pending_worklog_recs = Worklog.search([
            ('project_id', 'in', managed_project_ids),
            ('status', '=', 'submitted'),
            ('user_id', '!=', uid),
        ], order='date desc, id desc', limit=10) if managed_project_ids else Worklog.browse()
        pending_worklogs_total = Worklog.search_count([
            ('project_id', 'in', managed_project_ids),
            ('status', '=', 'submitted'),
            ('user_id', '!=', uid),
        ]) if managed_project_ids else 0

        pending_expense_recs = Expense.search([
            ('project_id', 'in', managed_project_ids),
            ('status', '=', 'submitted'),
            ('submitter_user_id', '!=', uid),
        ], order='date desc, id desc', limit=10) if managed_project_ids else Expense.browse()
        pending_expenses_total = Expense.search_count([
            ('project_id', 'in', managed_project_ids),
            ('status', '=', 'submitted'),
            ('submitter_user_id', '!=', uid),
        ]) if managed_project_ids else 0

        pending_worklogs = [
            {
                'id': wl.id,
                'submitter_name': wl.user_id.name or '-',
                'project_name': wl.project_id.name or '-',
                'date_label': f"{wl.date.strftime('%b')} {wl.date.day:02d}, {wl.date.year}" if wl.date else '-',
            }
            for wl in pending_worklog_recs
        ]
        pending_expenses = [
            {
                'id': exp.id,
                'submitter_name': exp.submitter_user_id.name or exp.employee_id.name or '-',
                'project_name': exp.project_id.name or '-',
                'date_label': f"{exp.date.strftime('%b')} {exp.date.day:02d}, {exp.date.year}" if exp.date else '-',
            }
            for exp in pending_expense_recs
        ]

        # Weekly workload: logged worklog hours Mon-Fri of current week on managed projects
        week_start = today - timedelta(days=today.weekday())
        week_days = [week_start + timedelta(days=i) for i in range(5)]
        day_hours = {d: 0.0 for d in week_days}
        if managed_project_ids:
            week_lines = Worklog.search([
                ('project_id', 'in', managed_project_ids),
                ('date', '>=', week_days[0]),
                ('date', '<=', week_days[-1]),
            ])
            for line in week_lines:
                if line.date in day_hours:
                    day_hours[line.date] += line.unit_amount or 0.0
        weekly_workload = [
            {
                'day': d.strftime('%a'),
                'hours': round(day_hours[d], 1),
            }
            for d in week_days
        ]

        # Upcoming milestones on managed projects
        Milestone = self.env['projectops.milestone']
        milestone_recs = Milestone.search([
            ('project_id', 'in', managed_project_ids),
            ('due_date', '>=', today),
            ('status', 'not in', ('completed', 'cancelled')),
        ], order='due_date asc, id asc', limit=4) if managed_project_ids else Milestone.browse()
        upcoming_milestones = [
            {
                'id': ms.id,
                'title': ms.title,
                'project_id': ms.project_id.id,
                'due_label': f"{ms.due_date.strftime('%b')} {ms.due_date.day:02d}" if ms.due_date else '-',
            }
            for ms in milestone_recs
        ]

        return {
            **portfolio,
            'user_name': self.env.user.name,
            'today_label': f"{today.strftime('%A')}, {today.day} {today.strftime('%B')} {today.year}",
            'managed_project_ids': managed_project_ids,
            'active_projects_count': portfolio.get('by_state', {}).get('in_progress', 0),
            'tasks_in_progress_count': tasks_in_progress_count,
            'overdue_tasks_count': overdue_tasks_count,
            'pending_worklogs_count': pending_worklogs_total,
            'pending_expenses_count': pending_expenses_total,
            'pending_reviews_count': pending_worklogs_total + pending_expenses_total,
            'weekly_workload': weekly_workload,
            'upcoming_milestones': upcoming_milestones,
            'attention_tasks': attention_tasks,
            'pending_worklogs': pending_worklogs,
            'pending_expenses': pending_expenses,
        }

    @api.model
    def get_finance_dashboard_data(self, period='this_month'):
        """Return Finance Officer landing page metrics with server-side role enforcement."""
        if not self.env.user.has_group('projectops_core.group_projectops_finance'):
            raise AccessError("Only a Finance Officer or Operations Manager can access the Finance Dashboard.")

        today = fields.Date.context_today(self)
        start_date = False
        if period == 'this_month':
            start_date = today.replace(day=1)
        elif period == 'this_quarter':
            quarter_month = ((today.month - 1) // 3) * 3 + 1
            start_date = today.replace(month=quarter_month, day=1)
        elif period == 'this_year':
            start_date = today.replace(month=1, day=1)

        company = self.env.company
        target_currency = company.currency_id

        def _to_company_currency(record_currency, amount):
            src_currency = record_currency or target_currency
            if target_currency and src_currency and src_currency != target_currency:
                return src_currency._convert(amount, target_currency, company, today)
            return amount

        def _fmt_date(d):
            return f"{d.strftime('%b')} {d.day:02d}, {d.year}" if d else '-'

        Invoice = self.env['projectops.invoice']
        Payment = self.env['projectops.payment']

        invoice_domain = [('status', 'in', ('issued', 'partially_paid', 'paid'))]
        payment_domain = []
        if start_date:
            invoice_domain.append(('issue_date', '>=', start_date))
            payment_domain.append(('payment_date', '>=', start_date))

        invoices = Invoice.search(invoice_domain, order='issue_date desc, id desc')
        payments = Payment.search(payment_domain, order='payment_date desc, id desc')

        total_invoiced = sum(_to_company_currency(inv.currency_id, inv.amount) for inv in invoices)
        payments_received = sum(_to_company_currency(pay.currency_id, pay.amount) for pay in payments)
        outstanding_balance = sum(_to_company_currency(inv.currency_id, inv.outstanding_balance) for inv in invoices)
        if target_currency:
            total_invoiced = target_currency.round(total_invoiced)
            payments_received = target_currency.round(payments_received)
            outstanding_balance = target_currency.round(outstanding_balance)

        overdue_invoices = invoices.filtered('is_overdue')
        status_counts = {
            'paid': 0,
            'partially_paid': 0,
            'unpaid': 0,
            'overdue': 0,
        }
        for inv in invoices:
            if inv.status == 'paid':
                status_counts['paid'] += 1
            elif inv.is_overdue:
                status_counts['overdue'] += 1
            elif inv.status == 'partially_paid':
                status_counts['partially_paid'] += 1
            else:
                status_counts['unpaid'] += 1

        recent_payments = [
            {
                'id': pay.id,
                'payment_reference': pay.payment_reference or f"Payment #{pay.id}",
                'invoice_id': pay.invoice_id.id,
                'invoice_number': pay.invoice_id.invoice_number or '-',
                'amount': pay.amount,
                'currency_id': pay.currency_id.id if pay.currency_id else (target_currency.id if target_currency else False),
                'payment_date_label': _fmt_date(pay.payment_date),
            }
            for pay in payments[:5]
        ]

        recent_invoices = [
            {
                'id': inv.id,
                'invoice_number': inv.invoice_number,
                'customer_name': inv.customer_id.name or '-',
                'project_name': inv.project_id.name or '-',
                'due_date_label': _fmt_date(inv.due_date),
                'amount': inv.amount,
                'outstanding_balance': inv.outstanding_balance,
                'currency_id': inv.currency_id.id if inv.currency_id else (target_currency.id if target_currency else False),
                'status': 'overdue' if inv.is_overdue else inv.status,
            }
            for inv in invoices[:6]
        ]

        attention_invoices_recs = Invoice.search(
            [('is_overdue', '=', True)],
            order='due_date asc, id asc',
            limit=5,
        )
        needs_attention_invoices = [
            {
                'id': inv.id,
                'invoice_number': inv.invoice_number,
                'customer_name': inv.customer_id.name or '-',
                'due_date_label': _fmt_date(inv.due_date),
                'outstanding_balance': inv.outstanding_balance,
                'currency_id': inv.currency_id.id if inv.currency_id else (target_currency.id if target_currency else False),
            }
            for inv in attention_invoices_recs
        ]

        return {
            'period': period,
            'user_name': self.env.user.name,
            'today_label': f"{today.strftime('%A')}, {today.day} {today.strftime('%B %Y')}",
            'currency_id': target_currency.id if target_currency else False,
            'total_invoiced': total_invoiced,
            'payments_received': payments_received,
            'outstanding_balance': outstanding_balance,
            'overdue_invoices_count': len(overdue_invoices),
            'total_invoices_count': len(invoices),
            'status_counts': status_counts,
            'recent_payments': recent_payments,
            'recent_invoices': recent_invoices,
            'needs_attention_invoices': needs_attention_invoices,
        }

    @api.model
    def get_member_dashboard_data(self):
        """Return Team Member personal workspace metrics without exposing commercial data (BR-12)."""
        if not self.env.user.has_group('projectops_core.group_projectops_team_member'):
            raise AccessError("Only ProjectOps users can access the Team Member Dashboard.")

        uid = self.env.uid
        today = fields.Date.context_today(self)
        today_label = f"{today.strftime('%A')}, {today.day} {today.strftime('%B %Y')}"
        week_start = today - timedelta(days=today.weekday())
        week_end = week_start + timedelta(days=6)
        soon_cutoff = today + timedelta(days=3)

        def _fmt_short_date(d):
            if not d:
                return '-'
            if d == today:
                return 'Today'
            return f"{d.strftime('%b')} {d.day}"

        Task = self.env['project.task']
        my_task_domain = [
            ('project_id', '!=', False),
            '|',
            ('assignee_user_id', '=', uid),
            ('user_ids', 'in', [uid]),
        ]
        open_task_domain = my_task_domain + [
            ('status', 'not in', ('done', 'cancelled')),
            ('is_closed', '=', False),
        ]
        open_tasks_count = Task.search_count(open_task_domain)
        due_soon_count = Task.search_count(open_task_domain + [
            '|',
            ('is_overdue', '=', True),
            '&',
            ('deadline', '!=', False),
            ('deadline', '<=', soon_cutoff),
        ])

        task_status_labels = {
            'todo': 'To Do',
            'in_progress': 'In Progress',
            'done': 'Done',
            'cancelled': 'Cancelled',
        }
        my_tasks_recs = Task.search(
            my_task_domain + [('status', '!=', 'cancelled')],
            order='deadline asc, id desc',
            limit=20,
        ).sorted(key=lambda t: 1 if (t.status == 'done' or t.is_closed) else 0)[:8]
        tasks = []
        for task in my_tasks_recs:
            eff_date = task.deadline or (task.date_deadline.date() if task.date_deadline else False)
            is_urgent = bool(
                eff_date
                and eff_date <= today
                and task.status not in ('done', 'cancelled')
                and not task.is_closed
            )
            tasks.append({
                'task_id': task.id,
                'name': task.name,
                'project_name': task.project_id.name or '-',
                'deadline_label': _fmt_short_date(eff_date),
                'is_urgent': is_urgent,
                'progress': round(task.progress or 0.0),
                'status': task.status or 'todo',
                'status_label': task_status_labels.get(task.status, 'To Do'),
            })

        Worklog = self.env['account.analytic.line']
        my_worklog_domain = [('project_id', '!=', False), ('user_id', '=', uid)]
        week_worklogs = Worklog.search(my_worklog_domain + [
            ('date', '>=', week_start),
            ('date', '<=', week_end),
            ('status', '!=', 'rejected'),
        ])
        hours_this_week = round(sum(week_worklogs.mapped('unit_amount')), 2) # pyright: ignore[reportCallIssue] 
        submitted_worklogs_count = Worklog.search_count(my_worklog_domain + [('status', '=', 'submitted')])

        submission_status_labels = {
            'draft': 'Draft',
            'submitted': 'Pending',
            'approved': 'Approved',
            'rejected': 'Rejected',
        }
        recent_worklogs = Worklog.search(my_worklog_domain, order='date desc, id desc', limit=6)
        worklog_submissions = [
            {
                'id': w.id,
                'title': w.task_id.name or w.name or w.project_id.name,
                'hours_label': f"{round(w.unit_amount or 0.0, 1)} h",
                'status': w.status or 'draft',
                'status_label': submission_status_labels.get(w.status, 'Draft'),
            }
            for w in recent_worklogs
        ]

        Expense = self.env['hr.expense']
        my_expense_domain = [
            ('project_id', '!=', False),
            '|',
            ('submitter_user_id', '=', uid),
            ('employee_id.user_id', '=', uid),
        ]
        submitted_expenses_count = Expense.search_count(my_expense_domain + [('status', '=', 'submitted')])
        recent_expenses = Expense.search(my_expense_domain, order='date desc, id desc', limit=6)
        expense_submissions = [
            {
                'id': e.id,
                'title': e.name,
                'meta_label': e.project_id.name or _fmt_short_date(e.date),
                'status': e.status or 'draft',
                'status_label': submission_status_labels.get(e.status, 'Draft'),
            }
            for e in recent_expenses
        ]

        ApprovalLog = self.env['projectops.approval.log']
        recent_logs = ApprovalLog.search([
            '|',
            ('worklog_id.user_id', '=', uid),
            '|',
            ('expense_id.submitter_user_id', '=', uid),
            ('expense_id.employee_id.user_id', '=', uid),
        ], order='decided_at desc, id desc', limit=5)

        recent_activity = []
        for log in recent_logs:
            dt_local = fields.Datetime.context_timestamp(self, log.decided_at) if log.decided_at else False
            ts_label = (
                f"{dt_local.strftime('%b')} {dt_local.day}, {dt_local.year}, {dt_local.strftime('%I:%M %p').lstrip('0')}"
                if dt_local else ''
            )
            if log.worklog_id:
                item_name = log.worklog_id.task_id.name or log.worklog_id.name or 'worklog'
                kind_label = 'worklog'
                res_model = 'account.analytic.line'
                res_id = log.worklog_id.id
            else:
                item_name = log.expense_id.name or 'expense'
                kind_label = 'expense'
                res_model = 'hr.expense'
                res_id = log.expense_id.id

            verb = 'approved' if log.decision == 'approved' else 'rejected'
            message = f'Your {kind_label} "{item_name}" has been {verb}.'
            recent_activity.append({
                'id': log.id,
                'decision': log.decision,
                'timestamp_label': ts_label,
                'message': message,
                'comment': log.comment or '',
                'res_model': res_model,
                'res_id': res_id,
            })

        return {
            'user_name': self.env.user.name,
            'today_label': today_label,
            'open_tasks_count': open_tasks_count,
            'due_soon_count': due_soon_count,
            'hours_this_week': hours_this_week,
            'submitted_worklogs_count': submitted_worklogs_count,
            'submitted_expenses_count': submitted_expenses_count,
            'tasks': tasks,
            'worklog_submissions': worklog_submissions,
            'expense_submissions': expense_submissions,
            'recent_activity': recent_activity,
        }
