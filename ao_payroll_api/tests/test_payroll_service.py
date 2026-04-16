"""Unit tests for the payroll service layer."""

from unittest.mock import MagicMock, patch

from odoo.tests.common import TransactionCase
from odoo.exceptions import AccessError, ValidationError

from odoo.addons.ao_payroll_api.services.payroll_service import PayrollService


class TestPayrollService(TransactionCase):
    """Validate key payroll service paths."""

    def test_list_payslips_returns_repository_records(self):
        """The list service should return repository results for the employee."""
        employee = MagicMock()
        employee.id = 7
        records = [MagicMock(), MagicMock()]

        with patch.object(PayrollService, '_get_employee', return_value=employee),              patch('odoo.addons.ao_payroll_api.repositories.payroll_repository.PayrollRepository.search_payslips_by_employee', return_value=records):
            result = PayrollService.list_payslips(env=self.env, user=self.env.user)

        self.assertEqual(result, records)

    def test_get_payslip_detail_rejects_missing_record(self):
        """The detail service should fail when the target payslip does not exist."""
        employee = MagicMock()
        employee.id = 7

        with patch.object(PayrollService, '_get_employee', return_value=employee),              patch('odoo.addons.ao_payroll_api.repositories.payroll_repository.PayrollRepository.get_payslip_by_id', return_value=False):
            with self.assertRaises(ValidationError):
                PayrollService.get_payslip_detail(env=self.env, user=self.env.user, payslip_id=1)

    def test_get_payslip_detail_rejects_foreign_payslip(self):
        """The detail service should block access to another employee's payslip."""
        employee = MagicMock()
        employee.id = 7

        payslip = MagicMock()
        payslip.employee_id.id = 9

        with patch.object(PayrollService, '_get_employee', return_value=employee),              patch('odoo.addons.ao_payroll_api.repositories.payroll_repository.PayrollRepository.get_payslip_by_id', return_value=payslip):
            with self.assertRaises(AccessError):
                PayrollService.get_payslip_detail(env=self.env, user=self.env.user, payslip_id=1)
