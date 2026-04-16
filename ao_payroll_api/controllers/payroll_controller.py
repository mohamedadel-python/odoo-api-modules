"""Payroll HTTP controller.

This file exposes payroll endpoints built on top of `ao_base_api` and delegates
business logic to the payroll service layer.
"""

from odoo import http
from odoo.http import request

from odoo.addons.ao_base_api.controllers.base import ApiController
from odoo.addons.ao_base_api.utils.auth_decorator import jwt_required
from odoo.addons.ao_base_api.utils.exception_handler import handle_exceptions
from odoo.addons.ao_base_api.utils.rate_limiter import rate_limit
from odoo.addons.ao_base_api.utils.request_logger import log_request
from odoo.addons.ao_base_api.utils.response import success_response

from ..serializers.payroll_serializer import PayrollSerializer
from ..services.payroll_service import PayrollService


class PayrollController(ApiController):
    """Expose REST API endpoints for payroll payslips."""

    @http.route('/api/v1/payroll/payslips', type='http', auth='none', methods=['GET'], csrf=False)
    @jwt_required
    @handle_exceptions
    @rate_limit(max_requests=60, window_seconds=60, key='user')
    @log_request
    def list_payslips(self, **kwargs):
        """List payslips for the authenticated employee.

        Endpoint:
            GET /api/v1/payroll/payslips

        Authentication:
            Bearer JWT Token

        Request:
            No body.

        Response:
            {
                "success": true,
                "message": "Payslips retrieved successfully.",
                "data": [
                    {
                        "id": 12,
                        "name": "Salary Slip - April 2026",
                        "state": "done",
                        "state_display": "Done",
                        "date_from": "2026-04-01",
                        "date_to": "2026-04-30",
                        "period": "2026-04-01 → 2026-04-30",
                        "employee_id": 7,
                        "employee_name": "John Doe",
                        "net_salary": 15000.0
                    }
                ],
                "errors": null
            }

        Errors:
            401: invalid or expired token
            404: employee not linked to the authenticated user
        """
        env = self._get_env_with_company()
        records = PayrollService.list_payslips(env=env, user=request.jwt_user)
        return success_response(
            data=PayrollSerializer.serialize_payslip_list(records),
            message='Payslips retrieved successfully.',
        )

    @http.route('/api/v1/payroll/payslips/<int:payslip_id>', type='http', auth='none', methods=['GET'], csrf=False)
    @jwt_required
    @handle_exceptions
    @rate_limit(max_requests=60, window_seconds=60, key='user')
    @log_request
    def get_payslip_detail(self, payslip_id, **kwargs):
        """Return one payslip detail for the authenticated employee.

        Endpoint:
            GET /api/v1/payroll/payslips/<id>

        Authentication:
            Bearer JWT Token

        Request:
            No body.

        Response:
            {
                "success": true,
                "message": "Payslip retrieved successfully.",
                "data": {
                    "id": 12,
                    "name": "Salary Slip - April 2026",
                    "number": "SLIP/2026/04/0001",
                    "state": "done",
                    "state_display": "Done",
                    "employee_id": 7,
                    "employee_name": "John Doe",
                    "date_from": "2026-04-01",
                    "date_to": "2026-04-30",
                    "period": "2026-04-01 → 2026-04-30",
                    "net_salary": 15000.0,
                    "currency": "EGP",
                    "lines": [
                        {
                            "id": 101,
                            "code": "BASIC",
                            "name": "Basic Salary",
                            "category": "Basic",
                            "quantity": 1.0,
                            "amount": 12000.0,
                            "total": 12000.0
                        }
                    ]
                },
                "errors": null
            }

        Errors:
            401: invalid or expired token
            403: payslip does not belong to the authenticated employee
            404: payslip not found
        """
        env = self._get_env_with_company()
        record = PayrollService.get_payslip_detail(env=env, user=request.jwt_user, payslip_id=payslip_id)
        return success_response(
            data=PayrollSerializer.serialize_payslip_detail(record),
            message='Payslip retrieved successfully.',
        )
