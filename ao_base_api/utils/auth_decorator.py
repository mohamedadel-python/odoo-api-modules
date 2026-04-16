import functools
import logging

from .jwt_handler import JWTHandler, InvalidTokenError
from .response import error_response

_logger = logging.getLogger(__name__)


def jwt_required(func):
    """Decorator that ensures a valid JWT access token is present.

    On success, sets on the current request object:

    - ``request.jwt_user`` — authenticated ``res.users`` record
    - ``request.jwt_payload`` — decoded JWT dict
    - ``request.jwt_company`` — active (default) ``res.company`` record
    - ``request.jwt_companies`` — ``res.company`` recordset of allowed companies
      for this request (intersection of token's ``company_ids`` and the
      ``X-Company-Ids`` header, if provided)

    **Multi-company context:**

    The JWT token contains the user's full ``company_ids`` (max boundary).
    Each request can optionally narrow which companies to view via the
    ``X-Company-Ids`` header (comma-separated IDs).  If the header is
    absent, all allowed companies from the token are used.

    The Odoo environment is set with ``allowed_company_ids`` in context so
    that record rules and ``env.companies`` work correctly.

    Usage::

        @http.route('/api/v1/items', type='http', auth='none', csrf=False)
        @jwt_required
        def get_items(self, **kw):
            user = request.jwt_user
            companies = request.jwt_companies   # active companies for this request
            ...
    """
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        from odoo.http import request
        try:
            user, payload = JWTHandler.get_user_from_request()
            request.jwt_user = user
            request.jwt_payload = payload

            # --- Multi-company context ---
            token_company_id = payload.get('company_id')
            token_company_ids = payload.get('company_ids') or []

            # Parse optional X-Company-Ids header
            header_raw = request.httprequest.headers.get('X-Company-Ids', '')
            if header_raw:
                try:
                    requested_ids = [int(x.strip()) for x in header_raw.split(',') if x.strip()]
                except (ValueError, TypeError):
                    return error_response(
                        message='Invalid X-Company-Ids header',
                        errors={
                            'type': 'ValidationError',
                            'detail': 'X-Company-Ids must be comma-separated integers',
                        },
                        status=400,
                    )
                # Validate: requested must be a subset of token's allowed
                invalid = set(requested_ids) - set(token_company_ids)
                if invalid:
                    return error_response(
                        message='Forbidden',
                        errors={
                            'type': 'AuthorizationError',
                            'detail': 'Company IDs %s are not in your allowed companies' % list(invalid),
                        },
                        status=403,
                    )
                allowed_ids = requested_ids
            else:
                # No header → use all allowed companies from token
                allowed_ids = token_company_ids

            # Set active company (first in allowed list, or user's default)
            active_company_id = allowed_ids[0] if allowed_ids else token_company_id

            Company = request.env['res.company'].sudo()
            request.jwt_company = Company.browse(active_company_id) if active_company_id else Company
            request.jwt_companies = Company.browse(allowed_ids) if allowed_ids else Company

            # Apply multi-company context to the environment
            if allowed_ids:
                request.env = request.env(context=dict(
                    request.env.context,
                    allowed_company_ids=allowed_ids,
                ))

        except (InvalidTokenError, Exception) as exc:
            _logger.warning('JWT authentication failed: %s', exc)
            return error_response(
                message='Authentication required',
                errors={'type': 'AuthenticationError', 'detail': str(exc)},
                status=401,
            )
        return func(*args, **kwargs)
    return wrapper


def authorize(roles=None):
    """Decorator that checks whether the JWT-authenticated user belongs to
    at least **one** of the specified Odoo groups.

    Must be applied **after** ``@jwt_required`` (i.e. stacked below it).

    Args:
        roles: List of group XML IDs, e.g.
               ``['base.group_system', 'sales_team.group_sale_manager']``.
               The user must belong to **at least one** of them.

    Usage::

        @http.route('/api/v1/admin/users', type='http', auth='none', csrf=False)
        @jwt_required
        @authorize(roles=['base.group_system'])
        def admin_endpoint(self, **kw):
            ...
    """
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            from odoo.http import request
            if roles:
                user = request.jwt_user
                user_groups = user._get_group_xml_ids()
                if not any(role in user_groups for role in roles):
                    _logger.info(
                        'User %s denied access — required: %s, has: %s',
                        user.id, roles, user_groups,
                    )
                    return error_response(
                        message='Forbidden',
                        errors={
                            'type': 'AuthorizationError',
                            'detail': 'Insufficient permissions. Required roles: %s' % ', '.join(roles),
                        },
                        status=403,
                    )
            return func(*args, **kwargs)
        return wrapper
    return decorator
