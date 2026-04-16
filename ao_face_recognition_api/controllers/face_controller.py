import base64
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

class FaceController(ApiController):
    @http.route('/api/v1/face/upload', type='http', auth='none', methods=['POST'], csrf=False)
    @jwt_required
    @handle_exceptions
    @rate_limit(max_requests=20, window_seconds=60, key='user')
    @log_request
    def upload_face(self, **kwargs):
        image_base64 = None
        filename = "face.png"
        mimetype = "image/png"

        uploaded_file = request.httprequest.files.get("image")
        if uploaded_file:
            image_base64 = base64.b64encode(uploaded_file.read()).decode("utf-8")
            filename = uploaded_file.filename or filename
            mimetype = uploaded_file.mimetype or mimetype
        else:
            body = self._get_json_body()
            image_base64 = body.get("image_base64")
            filename = body.get("filename") or filename
            mimetype = body.get("mimetype") or mimetype

        record = UUIDService.upload_face_image(self._get_env_with_company(), request.jwt_user, image_base64, filename, mimetype)
        return success_response(data=UUIDSerializer.serialize_image(record), message="Face image uploaded successfully.", status=201)
