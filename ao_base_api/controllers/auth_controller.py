import logging

from odoo import http
from odoo.http import request

from .base import ApiController
from ..utils.auth_decorator import jwt_required
from ..utils.exception_handler import handle_exceptions
from ..utils.jwt_handler import JWTHandler
from ..utils.rate_limiter import rate_limit
from ..utils.request_logger import log_request
from ..utils.response import success_response, error_response

_logger = logging.getLogger(__name__)


class AuthController(ApiController):
    """Authentication endpoints for JWT token management."""

    # ------------------------------------------------------------------
    # POST /api/v1/auth/login
    # ------------------------------------------------------------------

    @http.route(
        '/api/v1/auth/login',
        type='http', auth='none', methods=['POST'], csrf=False,
    )
    @handle_exceptions
    @rate_limit(max_requests=5, window_seconds=60, key='ip')
    @log_request
    def login(self, **kw):
        """Authenticate with login (email) + password.

        Request body::

            {
                "login": "user@example.com",
                "password": "secret",
                "device_info": "iPhone 15 Pro"   // optional
            }

        Returns access token + refresh token on success.
        """
        body = self._get_json_body()
        login = body.get('login', '').strip()
        password = body.get('password', '')
        device_info = body.get('device_info', '')

        if not login or not password:
            return error_response(
                message='Validation failed',
                errors={'login': ['Login and password are required']},
                status=400,
            )

        # Authenticate using Odoo's built-in method
        try:
            credential = {
                'login': login,
                'password': password,
                'type': 'password'
            }
            auth_info = request.session.authenticate(request.db, credential)
            uid = auth_info.get('uid') if auth_info else False
        except Exception:
            uid = False

        if not uid:
            return error_response(
                message='Invalid credentials',
                errors={'type': 'AuthenticationError', 'detail': 'Invalid login or password'},
                status=401,
            )

        user = request.env['res.users'].sudo().browse(uid)
        roles = user._get_group_xml_ids()

        # Multi-company: user's default + allowed companies
        company_id = user.company_id.id
        company_ids = user.company_ids.ids

        # Generate tokens
        access_token = JWTHandler.encode_access_token(
            uid, roles,
            company_id=company_id,
            company_ids=company_ids,
        )

        ip_address = self._get_client_ip()
        user_agent = self._get_user_agent()

        RefreshToken = request.env['api.refresh.token'].sudo()
        raw_refresh = RefreshToken.create_refresh_token(
            user_id=uid,
            device_info=device_info,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        # Kill the Odoo session — we use JWT, not session-based auth
        request.session.logout(keep_db=True)

        return success_response(
            data={
                'access_token': access_token,
                'refresh_token': raw_refresh,
                'token_type': 'Bearer',
                'expires_in': JWTHandler._get_access_expiry_minutes() * 60,
                'user': {
                    'id': user.id,
                    'name': user.name,
                    'email': user.login,
                },
                'companies': {
                    'default_company_id': company_id,
                    'allowed_companies': [
                        {'id': c.id, 'name': c.name}
                        for c in user.company_ids
                    ],
                },
            },
            message='Login successful',
        )

    # ------------------------------------------------------------------
    # POST /api/v1/auth/refresh
    # ------------------------------------------------------------------

    @http.route(
        '/api/v1/auth/refresh',
        type='http', auth='none', methods=['POST'], csrf=False,
    )
    @handle_exceptions
    @rate_limit(max_requests=10, window_seconds=60, key='ip')
    @log_request
    def refresh(self, **kw):
        """Rotate refresh token and issue a new access token.

        Request body::

            {"refresh_token": "..."}

        On success, the old refresh token is invalidated and a new pair
        (access + refresh) is returned.
        """
        body = self._get_json_body()
        raw_refresh = body.get('refresh_token', '')

        if not raw_refresh:
            return error_response(
                message='Validation failed',
                errors={'refresh_token': ['Refresh token is required']},
                status=400,
            )

        ip_address = self._get_client_ip()
        user_agent = self._get_user_agent()

        RefreshToken = request.env['api.refresh.token'].sudo()
        try:
            new_raw_refresh, user = RefreshToken.validate_and_rotate(
                raw_refresh,
                ip_address=ip_address,
                user_agent=user_agent,
            )
        except ValueError as exc:
            _logger.warning('Refresh token validation failed: %s', exc)
            return error_response(
                message='Invalid or expired refresh token',
                errors={'type': 'AuthenticationError', 'detail': str(exc)},
                status=401,
            )

        roles = user._get_group_xml_ids()
        access_token = JWTHandler.encode_access_token(
            user.id, roles,
            company_id=user.company_id.id,
            company_ids=user.company_ids.ids,
        )

        return success_response(
            data={
                'access_token': access_token,
                'refresh_token': new_raw_refresh,
                'token_type': 'Bearer',
                'expires_in': JWTHandler._get_access_expiry_minutes() * 60,
            },
            message='Token refreshed',
        )

    # ------------------------------------------------------------------
    # POST /api/v1/auth/logout
    # ------------------------------------------------------------------

    @http.route(
        '/api/v1/auth/logout',
        type='http', auth='none', methods=['POST'], csrf=False,
    )
    @jwt_required
    @handle_exceptions
    @log_request
    def logout(self, **kw):
        """Revoke a specific refresh token (single session logout).

        Request body::

            {"refresh_token": "..."}

        Requires a valid access token in the ``Authorization`` header.
        """
        body = self._get_json_body()
        raw_refresh = body.get('refresh_token', '')

        if raw_refresh:
            RefreshToken = request.env['api.refresh.token'].sudo()
            RefreshToken.revoke_token(raw_refresh)

        return success_response(message='Logged out successfully')

    # ------------------------------------------------------------------
    # POST /api/v1/auth/logout-all
    # ------------------------------------------------------------------

    @http.route(
        '/api/v1/auth/logout-all',
        type='http', auth='none', methods=['POST'], csrf=False,
    )
    @jwt_required
    @handle_exceptions
    @log_request
    def logout_all(self, **kw):
        """Revoke **all** refresh tokens for the authenticated user.

        Requires a valid access token in the ``Authorization`` header.
        """
        user = request.jwt_user
        RefreshToken = request.env['api.refresh.token'].sudo()
        RefreshToken.revoke_all_user_tokens(user.id)

        return success_response(message='All sessions revoked')
