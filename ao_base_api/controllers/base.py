import json
import logging

from odoo import http

_logger = logging.getLogger(__name__)


class ApiController(http.Controller):
    """Base controller for all API modules.

    Provides shared utilities and establishes the versioning convention.
    All feature-module controllers should inherit from this class instead
    of ``http.Controller``.

    Usage::

        from odoo.addons.ao_base_api.controllers.base import ApiController

        class ProductController(ApiController):
            @http.route('/api/v1/products', type='http', auth='none',
                        methods=['GET'], csrf=False)
            def get_products(self, **kw):
                body = self._get_json_body()
                ...
    """

    API_VERSION = 'v1'
    API_PREFIX = '/api/v1'

    # ------------------------------------------------------------------
    # Request helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _get_json_body():
        """Parse the JSON body from the current HTTP request.

        Returns an empty dict if the body is missing or not valid JSON.
        """
        try:
            data = http.request.httprequest.data
            if data:
                return json.loads(data.decode('utf-8'))
        except (json.JSONDecodeError, UnicodeDecodeError, TypeError) as exc:
            _logger.debug('Failed to parse JSON body: %s', exc)
        return {}

    @staticmethod
    def _get_client_ip():
        """Return the client's IP address from the current request."""
        return http.request.httprequest.remote_addr or ''

    @staticmethod
    def _get_user_agent():
        """Return the User-Agent header from the current request."""
        return http.request.httprequest.headers.get('User-Agent', '')[:500]

    # ------------------------------------------------------------------
    # Multi-company helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _get_env_with_company(user=None):
        """Return an Odoo environment with the correct multi-company context.

        Uses ``request.jwt_companies`` (set by ``@jwt_required``) to apply
        ``allowed_company_ids`` and switches to the authenticated user so
        that Odoo record rules are enforced.

        Usage in controllers::

            env = self._get_env_with_company()
            products = env['product.product'].search([])
            # → only returns products for the active companies

        This is equivalent to calling::

            request.env['product.product'].with_user(request.jwt_user).with_context(
                allowed_company_ids=request.jwt_companies.ids,
            ).search([])
        """
        user = user or http.request.jwt_user
        company_ids = []
        if hasattr(http.request, 'jwt_companies') and http.request.jwt_companies:
            company_ids = http.request.jwt_companies.ids
        env = http.request.env(user=user.id)
        if company_ids:
            env = env(context=dict(env.context, allowed_company_ids=company_ids))
        return env

    # ------------------------------------------------------------------
    # Pagination helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _get_pagination_params(default_page=1, default_per_page=20, max_per_page=100):
        """Extract and validate pagination parameters from query string.

        Returns ``(page, per_page, offset)`` tuple.
        """
        try:
            page = max(1, int(http.request.params.get('page', default_page)))
        except (ValueError, TypeError):
            page = default_page

        try:
            per_page = min(
                max_per_page,
                max(1, int(http.request.params.get('per_page', default_per_page))),
            )
        except (ValueError, TypeError):
            per_page = default_per_page

        offset = (page - 1) * per_page
        return page, per_page, offset
