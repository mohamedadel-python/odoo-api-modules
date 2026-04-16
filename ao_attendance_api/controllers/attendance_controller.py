"""Attendance HTTP controller.

This file exposes the migrated attendance endpoints and delegates all business
logic to the attendance service layer.
"""

import logging

from odoo import http
from odoo.http import request

from odoo.addons.ao_base_api.controllers.base import ApiController
from odoo.addons.ao_base_api.utils.auth_decorator import jwt_required
from odoo.addons.ao_base_api.utils.exception_handler import handle_exceptions
from odoo.addons.ao_base_api.utils.rate_limiter import rate_limit
from odoo.addons.ao_base_api.utils.request_logger import log_request
from odoo.addons.ao_base_api.utils.response import paginated_response, success_response

from ..serializers.attendance_serializer import AttendanceSerializer
from ..services.attendance_service import AttendanceService
from ..validators.attendance_validator import AttendanceValidator

_logger = logging.getLogger(__name__)


class AttendanceController(ApiController):
    """Expose attendance REST endpoints built on top of ao_base_api."""

    @http.route('/api/v1/attendance/check-in', type='http', auth='none', methods=['POST'], csrf=False)
    @jwt_required
    @handle_exceptions
    @rate_limit(max_requests=20, window_seconds=60, key='user')
    @log_request
    def check_in(self, **kwargs):
        """Check in the authenticated user's employee.

        Endpoint:
            POST /api/v1/attendance/check-in

        Authentication:
            Bearer JWT Token

        Request body:
            {
                "latitude": 24.7136,
                "longitude": 46.6753,
                "ip_address": "192.168.1.10",
                "uuid": "device-uuid"
            }

        Response:
            {
                "success": true,
                "message": "Checked in successfully",
                "data": {
                    "id": 42,
                    "employee_id": 7,
                    "employee_name": "John Doe",
                    "check_in": "2026-03-29 08:00:00",
                    "check_out": null,
                    "worked_hours": 0,
                    "worked_hours_text": "00 Hrs and 00 Mins"
                },
                "errors": null
            }
        """
        body = self._get_json_body()
        AttendanceValidator.validate_check_in(body)
        payload = AttendanceValidator.normalize_check_in_out_payload(body)
        env = self._get_env_with_company()
        attendance, uuid_message = AttendanceService.check_in(env=env, user=request.jwt_user, payload=payload)
        timezone_name = AttendanceService._get_default_timezone(env)
        data = AttendanceSerializer.serialize_one(attendance, timezone_name=timezone_name, uuid_message=uuid_message)
        return success_response(data=data, message='Checked in successfully', status=201)

    @http.route('/api/v1/attendance/check-out', type='http', auth='none', methods=['POST'], csrf=False)
    @jwt_required
    @handle_exceptions
    @rate_limit(max_requests=20, window_seconds=60, key='user')
    @log_request
    def check_out(self, **kwargs):
        """Check out the authenticated user's employee.

        Endpoint:
            POST /api/v1/attendance/check-out

        Authentication:
            Bearer JWT Token

        Request body:
            {
                "latitude": 24.7136,
                "longitude": 46.6753,
                "ip_address": "192.168.1.10",
                "uuid": "device-uuid"
            }

        Response:
            {
                "success": true,
                "message": "Checked out successfully",
                "data": {
                    "id": 42,
                    "employee_id": 7,
                    "employee_name": "John Doe",
                    "check_in": "2026-03-29 08:00:00",
                    "check_out": "2026-03-29 16:00:00",
                    "worked_hours": 8.0,
                    "worked_hours_text": "08 Hrs and 00 Mins"
                },
                "errors": null
            }
        """
        body = self._get_json_body()
        AttendanceValidator.validate_check_out(body)
        payload = AttendanceValidator.normalize_check_in_out_payload(body)
        env = self._get_env_with_company()
        attendance, uuid_message = AttendanceService.check_out(env=env, user=request.jwt_user, payload=payload)
        timezone_name = AttendanceService._get_default_timezone(env)
        data = AttendanceSerializer.serialize_one(attendance, timezone_name=timezone_name, uuid_message=uuid_message)
        return success_response(data=data, message='Checked out successfully')

    @http.route('/api/v1/attendance/check-in-out', type='http', auth='none', methods=['POST'], csrf=False)
    @jwt_required
    @handle_exceptions
    @rate_limit(max_requests=20, window_seconds=60, key='user')
    @log_request
    def check_in_out(self, **kwargs):
        """Toggle employee attendance between check-in and check-out.

        Endpoint:
            POST /api/v1/attendance/check-in-out

        Authentication:
            Bearer JWT Token

        Request body:
            {
                "latitude": 24.7136,
                "longitude": 46.6753,
                "ip_address": "192.168.1.10",
                "uuid": "device-uuid"
            }

        Response:
            {
                "success": true,
                "message": "Checked in successfully",
                "data": {
                    "id": 42,
                    "employee_id": 7,
                    "employee_name": "John Doe",
                    "check_in": "2026-03-29 08:00:00",
                    "check_out": null,
                    "worked_hours": 0
                },
                "errors": null
            }
        """
        body = self._get_json_body()
        AttendanceValidator.validate_check_in_out_payload(body)
        payload = AttendanceValidator.normalize_check_in_out_payload(body)
        env = self._get_env_with_company()
        attendance, state, uuid_message = AttendanceService.check_in_out(env=env, user=request.jwt_user, payload=payload)
        timezone_name = AttendanceService._get_default_timezone(env)
        data = AttendanceSerializer.serialize_one(attendance, timezone_name=timezone_name, uuid_message=uuid_message)
        message = 'Checked in successfully' if state == 'checked in' else 'Checked out successfully'
        return success_response(data=data, message=message)

    @http.route('/api/v1/attendance/status', type='http', auth='none', methods=['GET'], csrf=False)
    @jwt_required
    @handle_exceptions
    @rate_limit(max_requests=60, window_seconds=60, key='user')
    @log_request
    def get_status(self, **kwargs):
        """Return the current attendance status.

        Endpoint:
            GET /api/v1/attendance/status

        Authentication:
            Bearer JWT Token

        Response:
            {
                "success": true,
                "message": "Attendance status retrieved successfully.",
                "data": {
                    "attendance_state": "checked_in",
                    "status": "checked_in",
                    "employee_id": 7,
                    "employee_name": "John Doe",
                    "can_check_in": false,
                    "message": ""
                },
                "errors": null
            }
        """
        env = self._get_env_with_company()
        data = AttendanceSerializer.serialize_state(AttendanceService.get_status(env=env, user=request.jwt_user))
        return success_response(data=data, message='Attendance status retrieved successfully.')

    @http.route('/api/v1/attendance/state', type='http', auth='none', methods=['GET'], csrf=False)
    @jwt_required
    @handle_exceptions
    @rate_limit(max_requests=60, window_seconds=60, key='user')
    @log_request
    def get_state(self, **kwargs):
        """Return the current attendance state and check-in permission.

        Endpoint:
            GET /api/v1/attendance/state

        Authentication:
            Bearer JWT Token

        Response:
            {
                "success": true,
                "message": "Attendance state retrieved successfully.",
                "data": {
                    "attendance_state": "checked_out",
                    "status": "checked_out",
                    "can_check_in": true,
                    "message": "",
                    "earliest_check_in_time": null
                },
                "errors": null
            }
        """
        env = self._get_env_with_company()
        data = AttendanceSerializer.serialize_state(AttendanceService.get_state(env=env, user=request.jwt_user))
        return success_response(data=data, message='Attendance state retrieved successfully.')

    @http.route('/api/v1/attendance/total-hours', type='http', auth='none', methods=['GET'], csrf=False)
    @jwt_required
    @handle_exceptions
    @rate_limit(max_requests=60, window_seconds=60, key='user')
    @log_request
    def get_total_hours(self, **kwargs):
        """Return today's completed worked hours for the authenticated employee.

        Endpoint:
            GET /api/v1/attendance/total-hours

        Authentication:
            Bearer JWT Token

        Response:
            {
                "success": true,
                "message": "Total hours retrieved successfully.",
                "data": {
                    "total_hours": "8h 30m"
                },
                "errors": null
            }
        """
        env = self._get_env_with_company()
        seconds = AttendanceService.get_total_hours_today(env=env, user=request.jwt_user)
        data = AttendanceSerializer.serialize_total_hours(seconds)
        return success_response(data=data, message='Total hours retrieved successfully.')

    @http.route('/api/v1/attendance/pay-period', type='http', auth='none', methods=['GET'], csrf=False)
    @jwt_required
    @handle_exceptions
    @rate_limit(max_requests=60, window_seconds=60, key='user')
    @log_request
    def get_pay_period(self, **kwargs):
        """Return worked hours for the current pay-period month.

        Endpoint:
            GET /api/v1/attendance/pay-period

        Authentication:
            Bearer JWT Token

        Response:
            {
                "success": true,
                "message": "Pay-period hours retrieved successfully.",
                "data": {
                    "total_time_for_this_month": "160h 00m"
                },
                "errors": null
            }
        """
        env = self._get_env_with_company()
        seconds = AttendanceService.get_pay_period_hours(env=env, user=request.jwt_user)
        data = AttendanceSerializer.serialize_pay_period_total(seconds)
        return success_response(data=data, message='Pay-period hours retrieved successfully.')

    @http.route('/api/v1/attendance/today', type='http', auth='none', methods=['GET'], csrf=False)
    @jwt_required
    @handle_exceptions
    @rate_limit(max_requests=60, window_seconds=60, key='user')
    @log_request
    def get_today_attendance(self, **kwargs):
        """Return today's attendance records across the selected companies.

        Endpoint:
            GET /api/v1/attendance/today

        Authentication:
            Bearer JWT Token

        Response:
            {
                "success": true,
                "message": "Today attendance retrieved successfully.",
                "data": [
                    {
                        "company_id": 1,
                        "company_name": "Main Company",
                        "employee_id": 7,
                        "id": 42,
                        "check_in": "08:00 AM",
                        "check_out": "05:00 PM",
                        "worked_hours": "09 Hrs and 00 Mins"
                    }
                ],
                "errors": null
            }
        """
        env = self._get_env_with_company()
        timezone_name = AttendanceService._get_default_timezone(env)
        items = AttendanceService.get_today_attendance(env=env, user=request.jwt_user)
        data = AttendanceSerializer.serialize_period_records(items, timezone_name=timezone_name)
        return success_response(data=data, message='Today attendance retrieved successfully.')

    @http.route('/api/v1/attendance/monthly', type='http', auth='none', methods=['GET'], csrf=False)
    @jwt_required
    @handle_exceptions
    @rate_limit(max_requests=60, window_seconds=60, key='user')
    @log_request
    def get_monthly_attendance(self, **kwargs):
        """Return monthly attendance records across the selected companies.

        Endpoint:
            GET /api/v1/attendance/monthly

        Authentication:
            Bearer JWT Token

        Response:
            {
                "success": true,
                "message": "Monthly attendance retrieved successfully.",
                "data": [
                    {
                        "company_id": 1,
                        "company_name": "Main Company",
                        "employee_id": 7,
                        "id": 42,
                        "check_in": "08:00 AM",
                        "check_out": "05:00 PM",
                        "worked_hours": "09 Hrs and 00 Mins"
                    }
                ],
                "errors": null
            }
        """
        env = self._get_env_with_company()
        timezone_name = AttendanceService._get_default_timezone(env)
        items = AttendanceService.get_monthly_attendance(env=env, user=request.jwt_user)
        data = AttendanceSerializer.serialize_period_records(items, timezone_name=timezone_name)
        return success_response(data=data, message='Monthly attendance retrieved successfully.')

    @http.route('/api/v1/attendance/profile', type='http', auth='none', methods=['GET'], csrf=False)
    @jwt_required
    @handle_exceptions
    @rate_limit(max_requests=60, window_seconds=60, key='user')
    @log_request
    def get_profile(self, **kwargs):
        """Return the employee profile data used by the attendance mobile app.

        Endpoint:
            GET /api/v1/attendance/profile

        Authentication:
            Bearer JWT Token

        Response:
            {
                "success": true,
                "message": "Profile retrieved successfully.",
                "data": {
                    "uid": 7,
                    "name": "John Doe",
                    "email": "john@example.com",
                    "phone": "+966500000000",
                    "company_id": 1,
                    "company_name": "Main Company",
                    "department": "HR",
                    "job_title": "Officer"
                },
                "errors": null
            }
        """
        env = self._get_env_with_company()
        user, employee, company_id = AttendanceService.get_profile(env=env, user=request.jwt_user)
        data = AttendanceSerializer.serialize_profile(user, employee, company_id)
        return success_response(data=data, message='Profile retrieved successfully.')

    @http.route('/api/v1/attendance/history', type='http', auth='none', methods=['GET'], csrf=False)
    @jwt_required
    @handle_exceptions
    @rate_limit(max_requests=60, window_seconds=60, key='user')
    @log_request
    def history(self, **kwargs):
        """Return paginated attendance history for the authenticated employee.

        Endpoint:
            GET /api/v1/attendance/history?page=1&per_page=20

        Authentication:
            Bearer JWT Token

        Response:
            {
                "success": true,
                "message": "History retrieved successfully.",
                "data": [{...}],
                "errors": null,
                "pagination": {
                    "page": 1,
                    "per_page": 20,
                    "total": 100,
                    "pages": 5
                }
            }
        """
        page, per_page, _ = self._get_pagination_params()
        AttendanceValidator.validate_history_params(page, per_page)
        env = self._get_env_with_company()
        records, total = AttendanceService.get_history(env=env, user=request.jwt_user, page=page, per_page=per_page)
        timezone_name = AttendanceService._get_default_timezone(env)
        return paginated_response(
            data=AttendanceSerializer.serialize_many(records, timezone_name=timezone_name),
            total=total,
            page=page,
            per_page=per_page,
            message='History retrieved successfully.',
        )
