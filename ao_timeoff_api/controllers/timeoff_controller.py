"""Time off HTTP controller.

This file exposes employee and manager time off endpoints and delegates all
business logic to the time off service layer.
"""

from odoo import http
from odoo.http import request

from odoo.addons.ao_base_api.controllers.base import ApiController
from odoo.addons.ao_base_api.utils.auth_decorator import jwt_required, authorize
from odoo.addons.ao_base_api.utils.exception_handler import handle_exceptions
from odoo.addons.ao_base_api.utils.rate_limiter import rate_limit
from odoo.addons.ao_base_api.utils.request_logger import log_request
from odoo.addons.ao_base_api.utils.response import paginated_response, success_response

from ..serializers.timeoff_serializer import TimeOffSerializer
from ..services.timeoff_service import TimeOffService
from ..validators.timeoff_validator import TimeOffValidator


class TimeOffController(ApiController):
    """Expose REST API endpoints for time off management."""

    @http.route('/api/v1/timeoff/requests', type='http', auth='none', methods=['POST'], csrf=False)
    @jwt_required
    @handle_exceptions
    @rate_limit(max_requests=20, window_seconds=60, key='user')
    @log_request
    def create_request(self, **kwargs):
        """Create a new time off request.

        Endpoint:
            POST /api/v1/timeoff/requests

        Authentication:
            Bearer JWT Token

        Request body:
            {
                "holiday_status_id": 1,
                "request_date_from": "2026-04-10",
                "request_date_to": "2026-04-12",
                "name": "Family leave"
            }

        Response:
            {
                "success": true,
                "message": "Time off request created successfully.",
                "data": {
                    "id": 15,
                    "employee_id": 7,
                    "employee_name": "John Doe",
                    "leave_type_id": 1,
                    "leave_type_name": "Paid Time Off",
                    "state": "confirm",
                    "state_display": "To Approve",
                    "request_date_from": "2026-04-10",
                    "request_date_to": "2026-04-12"
                },
                "errors": null
            }
        """
        body = self._get_json_body()
        TimeOffValidator.validate_create_payload(body)
        payload = TimeOffValidator.normalize_create_payload(body)
        env = self._get_env_with_company()
        leave = TimeOffService.create_request(env=env, user=request.jwt_user, payload=payload)
        return success_response(
            data=TimeOffSerializer.serialize_leave(leave),
            message='Time off request created successfully.',
            status=201,
        )

    @http.route('/api/v1/timeoff/requests', type='http', auth='none', methods=['GET'], csrf=False)
    @jwt_required
    @handle_exceptions
    @rate_limit(max_requests=60, window_seconds=60, key='user')
    @log_request
    def list_employee_requests(self, **kwargs):
        """List employee time off requests with state filtering and pagination.

        Endpoint:
            GET /api/v1/timeoff/requests?state=<filter>&page=1&per_page=20

        Authentication:
            Bearer JWT Token

        Response:
            {
                "success": true,
                "message": "Time off requests retrieved successfully.",
                "data": [{...}],
                "errors": null,
                "pagination": {
                    "page": 1,
                    "per_page": 20,
                    "total": 3,
                    "pages": 1
                }
            }
        """
        page, per_page, _ = self._get_pagination_params()
        state = request.httprequest.args.get('state')
        TimeOffValidator.validate_list_filters(state=state, page=page, per_page=per_page)
        env = self._get_env_with_company()
        records, total = TimeOffService.list_employee_requests(
            env=env,
            user=request.jwt_user,
            state=state,
            page=page,
            per_page=per_page,
        )
        return paginated_response(
            data=TimeOffSerializer.serialize_leave_list(records),
            total=total,
            page=page,
            per_page=per_page,
            message='Time off requests retrieved successfully.',
        )

    @http.route('/api/v1/timeoff/balance', type='http', auth='none', methods=['GET'], csrf=False)
    @jwt_required
    @handle_exceptions
    @rate_limit(max_requests=60, window_seconds=60, key='user')
    @log_request
    def get_balance(self, **kwargs):
        """Return time off balances for the authenticated employee.

        Endpoint:
            GET /api/v1/timeoff/balance

        Authentication:
            Bearer JWT Token

        Response:
            {
                "success": true,
                "message": "Time off balances retrieved successfully.",
                "data": [{...}],
                "errors": null
            }
        """
        env = self._get_env_with_company()
        items = TimeOffService.get_balance(env=env, user=request.jwt_user)
        return success_response(
            data=TimeOffSerializer.serialize_balance_list(items),
            message='Time off balances retrieved successfully.',
        )

    @http.route('/api/v1/timeoff/types', type='http', auth='none', methods=['GET'], csrf=False)
    @jwt_required
    @handle_exceptions
    @rate_limit(max_requests=60, window_seconds=60, key='user')
    @log_request
    def get_types(self, **kwargs):
        """Return available leave types for the authenticated employee.

        Endpoint:
            GET /api/v1/timeoff/types

        Authentication:
            Bearer JWT Token

        Response:
            {
                "success": true,
                "message": "Leave types retrieved successfully.",
                "data": [{...}],
                "errors": null
            }
        """
        env = self._get_env_with_company()
        records = TimeOffService.get_types(env=env, user=request.jwt_user)
        return success_response(
            data=TimeOffSerializer.serialize_leave_types(records),
            message='Leave types retrieved successfully.',
        )

    @http.route('/api/v1/timeoff/requests/<int:leave_id>/cancel', type='http', auth='none', methods=['POST'],
                csrf=False)
    @handle_exceptions
    @jwt_required
    @rate_limit(max_requests=20, window_seconds=60, key='user')
    @log_request
    def cancel_request(self, leave_id, **kwargs):
        """Cancel a time off request.

        Endpoint:
            POST /api/v1/timeoff/requests/<id>/cancel

        Request body:
            {
                "reason": "Employee requested cancellation"
            }
        """
        body = self._get_json_body()
        reason = (body or {}).get('reason')

        env = self._get_env_with_company()
        leave = TimeOffService.cancel_request(
            env=env,
            user=request.jwt_user,
            leave_id=leave_id,
            reason=reason,
        )
        return success_response(
            data=TimeOffSerializer.serialize_leave(leave),
            message='Time off request cancelled successfully.',
        )
    @http.route('/api/v1/timeoff/requests/<int:leave_id>/approve', type='http', auth='none', methods=['POST'], csrf=False)
    @jwt_required
    @authorize(roles=['hr_holidays.group_hr_holidays_manager'])
    @handle_exceptions
    @rate_limit(max_requests=20, window_seconds=60, key='user')
    @log_request
    def approve_request(self, leave_id, **kwargs):
        """Approve a time off request as manager.

        Endpoint:
            POST /api/v1/timeoff/requests/<id>/approve

        Authentication:
            Bearer JWT Token

        Response:
            {
                "success": true,
                "message": "Time off request approved successfully.",
                "data": {...},
                "errors": null
            }
        """
        env = self._get_env_with_company()
        leave = TimeOffService.manager_action(env=env, user=request.jwt_user, leave_id=leave_id, action='approve')
        return success_response(
            data=TimeOffSerializer.serialize_leave(leave),
            message='Time off request approved successfully.',
        )

    @http.route('/api/v1/timeoff/requests/<int:leave_id>/refuse', type='http', auth='none', methods=['POST'], csrf=False)
    @jwt_required
    @authorize(roles=['hr_holidays.group_hr_holidays_manager'])
    @handle_exceptions
    @rate_limit(max_requests=20, window_seconds=60, key='user')
    @log_request
    def refuse_request(self, leave_id, **kwargs):
        """Refuse a time off request as manager.

        Endpoint:
            POST /api/v1/timeoff/requests/<id>/refuse

        Authentication:
            Bearer JWT Token

        Request body:
            {
                "reason": "Insufficient coverage"
            }

        Response:
            {
                "success": true,
                "message": "Time off request refused successfully.",
                "data": {...},
                "errors": null
            }
        """
        body = self._get_json_body()
        env = self._get_env_with_company()
        leave = TimeOffService.manager_action(
            env=env,
            user=request.jwt_user,
            leave_id=leave_id,
            action='refuse',
            payload=body,
        )
        return success_response(
            data=TimeOffSerializer.serialize_leave(leave),
            message='Time off request refused successfully.',
        )

    @http.route('/api/v1/timeoff/requests/<int:leave_id>/validate', type='http', auth='none', methods=['POST'], csrf=False)
    @jwt_required
    @authorize(roles=['hr_holidays.group_hr_holidays_manager'])
    @handle_exceptions
    @rate_limit(max_requests=20, window_seconds=60, key='user')
    @log_request
    def validate_request(self, leave_id, **kwargs):
        """Validate a time off request as manager.

        Endpoint:
            POST /api/v1/timeoff/requests/<id>/validate

        Authentication:
            Bearer JWT Token

        Response:
            {
                "success": true,
                "message": "Time off request validated successfully.",
                "data": {...},
                "errors": null
            }
        """
        env = self._get_env_with_company()
        leave = TimeOffService.manager_action(env=env, user=request.jwt_user, leave_id=leave_id, action='validate')
        return success_response(
            data=TimeOffSerializer.serialize_leave(leave),
            message='Time off request validated successfully.',
        )

    @http.route('/api/v1/timeoff/manager/requests', type='http', auth='none', methods=['GET'], csrf=False)
    @jwt_required
    @authorize(roles=['hr_holidays.group_hr_holidays_manager'])
    @handle_exceptions
    @rate_limit(max_requests=60, window_seconds=60, key='user')
    @log_request
    def list_manager_requests(self, **kwargs):
        """List manager-visible time off requests with filtering and pagination.

        Endpoint:
            GET /api/v1/timeoff/manager/requests?state=<filter>&page=1&per_page=20

        Authentication:
            Bearer JWT Token

        Response:
            {
                "success": true,
                "message": "Manager time off requests retrieved successfully.",
                "data": [{...}],
                "errors": null,
                "pagination": {
                    "page": 1,
                    "per_page": 20,
                    "total": 12,
                    "pages": 1
                }
            }
        """
        page, per_page, _ = self._get_pagination_params()
        state = request.httprequest.args.get('state')
        TimeOffValidator.validate_list_filters(state=state, page=page, per_page=per_page)
        env = self._get_env_with_company()
        records, total = TimeOffService.list_manager_requests(
            env=env,
            user=request.jwt_user,
            state=state,
            page=page,
            per_page=per_page,
        )
        return paginated_response(
            data=TimeOffSerializer.serialize_leave_list(records),
            total=total,
            page=page,
            per_page=per_page,
            message='Manager time off requests retrieved successfully.',
        )
