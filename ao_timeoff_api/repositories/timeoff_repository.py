"""Time off repository.

This file contains only ORM queries and low-level data access helpers used by
the time off service layer.
"""

from odoo import fields


class TimeOffRepository:
    """Provide reusable data access helpers for time off workflows."""

    EMPLOYEE_STATE_MAP = {
        'pending': ['confirm', 'validate1'],
        'approved': ['validate'],
        'refused': ['refuse'],
    }

    MANAGER_STATE_MAP = {
        'pending': ['confirm', 'validate1'],
        'approved': ['validate'],
        'refused': ['refuse'],
    }

    @staticmethod
    def get_allowed_company_ids(env):
        """Return allowed company identifiers from the current environment context."""
        return [int(cid) for cid in (env.context.get('allowed_company_ids') or []) if cid]

    @staticmethod
    def get_employee_by_user(env, user_id, company=None):
        """Return the employee linked to the given user, preferring the active company."""
        Employee = env['hr.employee'].sudo()
        if company:
            employee = Employee.search([
                ('user_id', '=', user_id),
                ('company_id', '=', company.id),
                ('active', '=', True),
            ], limit=1)
            if employee:
                return employee

        allowed_company_ids = TimeOffRepository.get_allowed_company_ids(env)
        if allowed_company_ids:
            employee = Employee.search([
                ('user_id', '=', user_id),
                ('company_id', 'in', allowed_company_ids),
                ('active', '=', True),
            ], limit=1)
            if employee:
                return employee

        return Employee.search([
            ('user_id', '=', user_id),
            ('active', '=', True),
        ], limit=1)

    @staticmethod
    def get_leave_type(env, leave_type_id):
        """Return one leave type record by identifier."""
        return env['hr.leave.type'].sudo().browse(int(leave_type_id)).exists()

    @staticmethod
    def get_leave_types(env):
        """Return active leave types visible in the current company boundary."""
        LeaveType = env['hr.leave.type'].sudo()
        domain = [('active', '=', True)]
        if 'company_id' in LeaveType._fields:
            domain.append(('company_id', 'in', [False] + TimeOffRepository.get_allowed_company_ids(env)))
        return LeaveType.search(domain, order='sequence, id')

    @staticmethod
    def create_leave(env, vals):
        """Create a leave request with elevated privileges."""
        return env['hr.leave'].sudo().create(vals)

    @staticmethod
    def get_leave_by_id(env, leave_id):
        """Return one leave record by identifier."""
        return env['hr.leave'].sudo().browse(int(leave_id)).exists()

    @staticmethod
    def search_employee_leaves(env, employee_id, state=None, limit=20, offset=0):
        """Return paginated employee leave requests filtered by state."""
        domain = [('employee_id', '=', employee_id)]
        if state:
            mapped_states = TimeOffRepository.EMPLOYEE_STATE_MAP.get(state, [state])
            domain.append(('state', 'in', mapped_states))
        total = env['hr.leave'].sudo().search_count(domain)
        records = env['hr.leave'].sudo().search(domain, order='create_date desc, id desc', limit=limit, offset=offset)
        return records, total

    @staticmethod
    def search_manager_leaves(env, manager_employee, state=None, limit=20, offset=0):
        """Return paginated manager-visible leave requests filtered by state."""
        Leave = env['hr.leave'].sudo()
        domain = [('employee_id.parent_id.user_id', '=', manager_employee.user_id.id)]
        if getattr(manager_employee, 'department_id', False) and getattr(manager_employee.department_id, 'manager_id', False):
            domain = ['|', ('employee_id.parent_id.user_id', '=', manager_employee.user_id.id),
                      ('department_id.manager_id.user_id', '=', manager_employee.user_id.id)]
        if state:
            mapped_states = TimeOffRepository.MANAGER_STATE_MAP.get(state, [state])
            domain.append(('state', 'in', mapped_states))
        total = Leave.search_count(domain)
        records = Leave.search(domain, order='create_date desc, id desc', limit=limit, offset=offset)
        return records, total

    @staticmethod
    def get_allocations_for_employee_and_type(env, employee_id, leave_type_id):
        """Return validated allocations for one employee and leave type."""
        return env['hr.leave.allocation'].sudo().search([
            ('employee_id', '=', employee_id),
            ('holiday_status_id', '=', leave_type_id),
            ('state', '=', 'validate'),
        ])

    @staticmethod
    def get_validated_leaves_for_employee_and_type(env, employee_id, leave_type_id):
        """Return validated leave requests for one employee and leave type."""
        return env['hr.leave'].sudo().search([
            ('employee_id', '=', employee_id),
            ('holiday_status_id', '=', leave_type_id),
            ('state', '=', 'validate'),
        ])

    @staticmethod
    def get_balance_days_for_type(env, employee, leave_type):
        """Return remaining allocation days for one employee and leave type."""
        employee = employee.sudo()
        leave_type = leave_type.sudo()
        if hasattr(employee, '_get_remaining_leaves'):
            try:
                remaining = employee._get_remaining_leaves()[leave_type.id]
                if isinstance(remaining, dict):
                    return float(remaining.get('remaining_leaves', 0.0))
                return float(remaining or 0.0)
            except Exception:
                pass

        allocations = TimeOffRepository.get_allocations_for_employee_and_type(env, employee.id, leave_type.id)
        allocated_days = sum(allocations.mapped('number_of_days') or allocations.mapped('number_of_days') or [0.0])

        validated_leaves = TimeOffRepository.get_validated_leaves_for_employee_and_type(env, employee.id, leave_type.id)
        taken_days = sum(validated_leaves.mapped('number_of_days') or validated_leaves.mapped('number_of_days') or [0.0])

        return allocated_days - taken_days

    @staticmethod
    def get_today_date():
        """Return the current server date."""
        return fields.Date.today()
