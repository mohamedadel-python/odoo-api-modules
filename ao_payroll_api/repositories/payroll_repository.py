"""Payroll repository.

This file contains only ORM queries and low-level data access helpers for
payroll workflows.
"""

class PayrollRepository:
    """Provide reusable payroll data access helpers."""

    @staticmethod
    def get_allowed_company_ids(env):
        """Return allowed company IDs from the current environment context."""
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

        allowed_company_ids = PayrollRepository.get_allowed_company_ids(env)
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
    def search_payslips_by_employee(env, employee_id):
        """Return all payslips for one employee ordered by period descending."""
        return env['hr.payslip'].sudo().search(
            [('employee_id', '=', employee_id)],
            order='date_to desc, date_from desc, id desc',
        )

    @staticmethod
    def get_payslip_by_id(env, payslip_id):
        """Return one payslip record by identifier."""
        return env['hr.payslip'].sudo().browse(int(payslip_id)).exists()
