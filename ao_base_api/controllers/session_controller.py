import logging

from odoo import http
from odoo.http import request

from .base import ApiController
from ..utils.auth_decorator import jwt_required
from ..utils.exception_handler import handle_exceptions
from ..utils.request_logger import log_request
from ..utils.response import success_response, error_response

_logger = logging.getLogger(__name__)


class SessionController(ApiController):
    """Active session management endpoints."""

    # ------------------------------------------------------------------
    # GET /api/v1/auth/sessions
    # ------------------------------------------------------------------

    @http.route(
        '/api/v1/auth/sessions',
        type='http', auth='none', methods=['GET'], csrf=False,
    )
    @jwt_required
    @handle_exceptions
    @log_request
    def list_sessions(self, **kw):
        """List all active sessions for the authenticated user.

        Each session represents a refresh token with its device, IP,
        and last-used metadata.  The response includes an ``is_current``
        flag that can be used by the client to identify which session
        belongs to the current device (matched by IP + User-Agent).
        """
        user = request.jwt_user
        RefreshToken = request.env['api.refresh.token'].sudo()
        sessions = RefreshToken.get_active_sessions(user.id)

        current_ip = self._get_client_ip()
        current_ua = self._get_user_agent()

        data = []
        for session in sessions:
            data.append({
                'id': session.id,
                'device_info': session.device_info or '',
                'ip_address': session.ip_address or '',
                'user_agent': session.user_agent or '',
                'last_used_at': session.last_used_at,
                'created_at': session.created_at,
                'expires_at': session.expires_at,
                'is_current': (
                    session.ip_address == current_ip
                    and session.user_agent == current_ua
                ),
            })

        return success_response(
            data=data,
            message='Active sessions retrieved',
        )

    # ------------------------------------------------------------------
    # DELETE /api/v1/auth/sessions/<int:session_id>
    # ------------------------------------------------------------------

    @http.route(
        '/api/v1/auth/sessions/<int:session_id>',
        type='http', auth='none', methods=['DELETE'], csrf=False,
    )
    @jwt_required
    @handle_exceptions
    @log_request
    def revoke_session(self, session_id, **kw):
        """Revoke a specific session by its ID.

        Users can only revoke their own sessions.
        """
        user = request.jwt_user
        RefreshToken = request.env['api.refresh.token'].sudo()

        session = RefreshToken.browse(session_id)
        if not session.exists():
            return error_response(
                message='Session not found',
                errors={'type': 'MissingError', 'detail': 'Session with ID %d not found' % session_id},
                status=404,
            )

        if session.user_id.id != user.id:
            return error_response(
                message='Forbidden',
                errors={'type': 'AuthorizationError', 'detail': 'You can only revoke your own sessions'},
                status=403,
            )

        if session.is_revoked:
            return error_response(
                message='Session already revoked',
                errors={'type': 'ValidationError', 'detail': 'This session is already revoked'},
                status=400,
            )

        session.write({'is_revoked': True})

        return success_response(message='Session revoked successfully')
