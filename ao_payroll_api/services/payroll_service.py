"""Payroll service.

This file contains business logic for employee payroll workflows.
"""

from odoo.exceptions import AccessError, ValidationError

from ..repositories.payroll_repository import PayrollRepository


class PayrollService:
    """Provide business logic for payroll APIs."""

    @staticmethod
    def _get_employee(env, user):
        """Return the employee linked to the authenticated user."""
        employee = PayrollRepository.get_employee_by_user(env, user.id, company=env.company)
        if not employee:
            raise ValidationError('No employee linked to this user in the selected company.')
        return employee

    @staticmethod
    def list_payslips(env, user):
        """Return all payslips visible to the authenticated employee."""
        employee = PayrollService._get_employee(env, user)
        return PayrollRepository.search_payslips_by_employee(env, employee.id)

    @staticmethod
    def get_payslip_detail(env, user, payslip_id):
        """Return one payslip detail after employee ownership validation."""
        employee = PayrollService._get_employee(env, user)
        payslip = PayrollRepository.get_payslip_by_id(env, payslip_id)
        if not payslip:
            raise ValidationError('Payslip not found.')
        if payslip.employee_id.id != employee.id:
            raise AccessError('You are not allowed to access this payslip.')
        return payslip
