import functools
import logging

import psycopg2

import odoo.exceptions
from .response import error_response

_logger = logging.getLogger(__name__)

# Mapping: (exception_class, http_status, error_type_label)
_EXCEPTION_MAP = [
    (odoo.exceptions.AccessDenied,    401, 'AccessDenied'),
    (odoo.exceptions.AccessError,     403, 'AccessError'),
    (odoo.exceptions.MissingError,    404, 'MissingError'),
    (odoo.exceptions.ValidationError, 422, 'ValidationError'),
    (odoo.exceptions.UserError,       400, 'UserError'),
    (odoo.exceptions.RedirectWarning, 400, 'RedirectWarning'),
    (psycopg2.IntegrityError,         409, 'IntegrityError'),
]

# JWT exceptions are imported lazily to avoid hard dependency at module level
try:
    import jwt as _jwt
    _EXCEPTION_MAP.insert(0, (_jwt.ExpiredSignatureError, 401, 'TokenExpired'))
    _EXCEPTION_MAP.insert(1, (_jwt.InvalidTokenError,     401, 'InvalidToken'))
except ImportError:
    pass


def handle_exceptions(func):
    """Decorator that catches exceptions and returns a unified error response.

    Maps Odoo and common library exceptions to appropriate HTTP status codes.
    Unknown exceptions become 500 Internal Server Error.

    Usage::

        @http.route('/api/v1/items', type='http', auth='none', csrf=False)
        @jwt_required
        @handle_exceptions
        def get_items(self, **kw):
            ...
    """
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except tuple(exc for exc, _, _ in _EXCEPTION_MAP) as exc:
            for exc_cls, status, error_type in _EXCEPTION_MAP:
                if isinstance(exc, exc_cls):
                    detail = exc.args[0] if exc.args else str(exc)
                    _logger.warning(
                        'API %s [%s]: %s', error_type, status, detail,
                    )
                    return error_response(
                        message=error_type,
                        errors={'type': error_type, 'detail': str(detail)},
                        status=status,
                    )
        except Exception as exc:
            _logger.exception('Unhandled API exception: %s', exc)
            return error_response(
                message='Internal Server Error',
                errors={'type': 'InternalError', 'detail': str(exc)},
                status=500,
            )
    return wrapper
