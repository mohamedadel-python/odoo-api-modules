import json
from odoo import http
from odoo.http import request

from odoo.addons.ao_base_api.controllers.base import ApiController
from odoo.addons.ao_base_api.utils.auth_decorator import jwt_required
from odoo.addons.ao_base_api.utils.exception_handler import handle_exceptions
from odoo.addons.ao_base_api.utils.rate_limiter import rate_limit
from odoo.addons.ao_base_api.utils.request_logger import log_request
from odoo.addons.ao_base_api.utils.response import success_response

from ..serializers.uuid_serializer import UUIDSerializer
from ..services.uuid_service import UUIDService

class UUIDController(ApiController):
    @http.route('/api/v1/uuid/verify', type='http', auth='none', methods=['POST'], csrf=False)
    @jwt_required
    @handle_exceptions
    @rate_limit(max_requests=20, window_seconds=60, key='user')
    @log_request
    def verify_uuid(self, **kwargs):
        body = self._get_json_body()
        result = UUIDService.check_and_update_uuid(self._get_env_with_company(), request.jwt_user, body.get("uuid"))
        return success_response(data=UUIDSerializer.serialize_service_result(result), message="UUID verification completed successfully.", status=201 if result.get("state") == "created" else 200)

    @http.route('/api/v1/uuid/register', type='http', auth='none', methods=['POST'], csrf=False)
    @jwt_required
    @handle_exceptions
    @rate_limit(max_requests=20, window_seconds=60, key='user')
    @log_request
    def register_uuid(self, **kwargs):
        body = self._get_json_body()
        result = UUIDService.register_uuid(self._get_env_with_company(), request.jwt_user, body.get("uuid"))
        return success_response(data=UUIDSerializer.serialize_service_result(result), message="UUID registered successfully.", status=201 if result.get("state") == "created" else 200)
