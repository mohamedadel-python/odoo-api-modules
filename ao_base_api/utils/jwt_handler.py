import logging
from datetime import datetime, timedelta, timezone

import jwt

from odoo.http import request

_logger = logging.getLogger(__name__)


class InvalidTokenError(Exception):
    """Raised when a JWT token is missing, malformed, or invalid."""


class JWTHandler:
    """Utility class for JWT operations.

    All methods are classmethods that read configuration from
    ``ir.config_parameter`` via the current request environment.
    """

    # ------------------------------------------------------------------
    # Configuration helpers
    # ------------------------------------------------------------------

    @classmethod
    def _get_secret(cls):
        return request.env['ir.config_parameter'].sudo().get_param(
            'ao_base_api.jwt_secret_key',
        )

    @classmethod
    def _get_algorithm(cls):
        return request.env['ir.config_parameter'].sudo().get_param(
            'ao_base_api.jwt_algorithm', 'HS256',
        )

    @classmethod
    def _get_access_expiry_minutes(cls):
        return int(request.env['ir.config_parameter'].sudo().get_param(
            'ao_base_api.access_token_expiry_minutes', 30,
        ))

    # ------------------------------------------------------------------
    # Encode / Decode
    # ------------------------------------------------------------------

    @classmethod
    def encode_access_token(cls, user_id, roles=None, company_id=None, company_ids=None):
        """Create a signed JWT access token.

        Payload::

            {
                "uid": <int>,
                "roles": [...],
                "company_id": <int>,        # user's default company
                "company_ids": [<int>, ...], # all allowed companies (max boundary)
                "type": "access",
                "iat": <timestamp>,
                "exp": <timestamp>,
            }

        The ``company_ids`` in the token represents the **maximum set** of
        companies the user may access.  Individual requests can narrow this
        via the ``X-Company-Ids`` header, but never widen it.
        """
        now = datetime.now(timezone.utc)
        payload = {
            'uid': user_id,
            'roles': roles or [],
            'company_id': company_id,
            'company_ids': company_ids or [],
            'type': 'access',
            'iat': now,
            'exp': now + timedelta(minutes=cls._get_access_expiry_minutes()),
        }
        return jwt.encode(payload, cls._get_secret(), algorithm=cls._get_algorithm())

    @classmethod
    def decode_access_token(cls, token):
        """Decode and validate an access token.

        Returns the payload dict on success.
        Raises ``jwt.ExpiredSignatureError`` or ``jwt.InvalidTokenError`` on failure.
        """
        return jwt.decode(
            token,
            cls._get_secret(),
            algorithms=[cls._get_algorithm()],
        )

    # ------------------------------------------------------------------
    # Request helpers
    # ------------------------------------------------------------------

    @classmethod
    def get_user_from_request(cls):
        """Extract the Bearer token from the Authorization header, decode it,
        and return ``(user_record, token_payload)``.

        Raises :class:`InvalidTokenError` on any failure.
        """
        auth_header = request.httprequest.headers.get('Authorization', '')
        if not auth_header.startswith('Bearer '):
            raise InvalidTokenError('Missing or malformed Authorization header')

        token = auth_header[7:]
        try:
            payload = cls.decode_access_token(token)
        except jwt.ExpiredSignatureError:
            raise InvalidTokenError('Access token has expired')
        except jwt.InvalidTokenError as exc:
            raise InvalidTokenError('Invalid access token: %s' % str(exc))

        if payload.get('type') != 'access':
            raise InvalidTokenError('Token is not an access token')

        user = request.env['res.users'].sudo().browse(payload['uid'])
        if not user.exists() or not user.active:
            raise InvalidTokenError('User not found or inactive')

        return user, payload
