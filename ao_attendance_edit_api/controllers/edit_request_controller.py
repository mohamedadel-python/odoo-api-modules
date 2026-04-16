from odoo import http
from odoo.http import request

from odoo.addons.ao_base_api.controllers.base import ApiController
from odoo.addons.ao_base_api.utils.auth_decorator import jwt_required, authorize
from odoo.addons.ao_base_api.utils.exception_handler import handle_exceptions
from odoo.addons.ao_base_api.utils.rate_limiter import rate_limit
from odoo.addons.ao_base_api.utils.request_logger import log_request
from odoo.addons.ao_base_api.utils.response import paginated_response, success_response

from ..serializers.edit_request_serializer import EditRequestSerializer
from ..services.edit_request_service import EditRequestService

class EditRequestController(ApiController):
    @http.route('/api/v1/attendance/edit-requests', type='http', auth='none', methods=['POST'], csrf=False)
    @jwt_required
    @handle_exceptions
    @rate_limit(max_requests=20, window_seconds=60, key='user')
    @log_request
    def create_edit_request(self, **kwargs):
        """Create one attendance edit request for the authenticated employee.

        This endpoint creates a pending correction request instead of updating the
        attendance directly. It checks record ownership, selected company
        boundary, and datetime order before storing the request.
        """
        body = self._get_json_body()
        env = self._get_env_with_company()
        record = EditRequestService.create_request(env, request.jwt_user, body)
        return success_response(data=EditRequestSerializer.serialize_request(record), message="Attendance edit request submitted successfully.", status=201)

    @http.route('/api/v1/attendance/edit-requests', type='http', auth='none', methods=['GET'], csrf=False)
    @jwt_required
    @handle_exceptions
    @rate_limit(max_requests=60, window_seconds=60, key='user')
    @log_request
    def get_my_edit_requests(self, **kwargs):
        """Return all edit requests created by the authenticated employee.

        The payload includes old attendance values, requested new values, and
        current approval state so the employee can track their request history.
        """
        env = self._get_env_with_company()
        records = EditRequestService.list_my_requests(env, request.jwt_user)
        return success_response(data=EditRequestSerializer.serialize_request_list(records), message="Attendance edit requests retrieved successfully.")

    @http.route('/api/v1/attendance/edit-requests/all', type='http', auth='none', methods=['GET'], csrf=False)
    @jwt_required
    @authorize(roles=['base.group_system', 'hr.group_hr_manager'])
    @handle_exceptions
    @rate_limit(max_requests=60, window_seconds=60, key='user')
    @log_request
    def get_all_edit_requests(self, **kwargs):
        """Return all attendance edit requests visible to admins or HR managers.

        This endpoint supports pagination and is intended for dashboards or
        review screens where privileged users inspect pending and approved
        corrections across allowed companies.
        """
        page, per_page, _ = self._get_pagination_params()
        env = self._get_env_with_company()
        records, total = EditRequestService.list_all_requests(env, request.jwt_user, page=page, per_page=per_page)
        return paginated_response(data=EditRequestSerializer.serialize_request_list(records), total=total, page=page, per_page=per_page, message="All attendance edit requests retrieved successfully.")

    @http.route('/api/v1/attendance/edit-requests/<int:request_id>/approve', type='http', auth='none', methods=['POST'], csrf=False)
    @jwt_required
    @authorize(roles=['base.group_system', 'hr.group_hr_manager'])
    @handle_exceptions
    @rate_limit(max_requests=20, window_seconds=60, key='user')
    @log_request
    def approve_edit_request(self, request_id, **kwargs):
        """Approve one attendance edit request and apply the correction.

        Approval updates the linked attendance record through standard ORM writes,
        validates that `check_in_new` is earlier than `check_out_new`, and marks
        the request as approved without using manual commits.
        """
        env = self._get_env_with_company()
        record, attendance = EditRequestService.approve_request(env, request.jwt_user, request_id)
        return success_response(data={"request": EditRequestSerializer.serialize_request(record), "attendance": EditRequestSerializer.serialize_attendance(attendance)}, message="Attendance edit request approved successfully.")

    @http.route('/api/v1/attendance/<int:attendance_id>', type='http', auth='none', methods=['PUT'], csrf=False)
    @jwt_required
    @authorize(roles=['base.group_system', 'hr.group_hr_manager'])
    @handle_exceptions
    @rate_limit(max_requests=20, window_seconds=60, key='user')
    @log_request
    def direct_update_attendance(self, attendance_id, **kwargs):
        """Directly update one attendance record.

        This endpoint bypasses the request workflow and is intended only for
        privileged corrective actions by system or HR users. Datetime order is
        validated before the write is applied.
        """
        body = self._get_json_body()
        env = self._get_env_with_company()
        attendance = EditRequestService.direct_update_attendance(env, request.jwt_user, attendance_id, body)
        return success_response(data=EditRequestSerializer.serialize_attendance(attendance), message="Attendance updated successfully.")
