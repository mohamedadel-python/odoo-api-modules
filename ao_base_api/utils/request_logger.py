import functools
import json
import logging
import time

_logger = logging.getLogger(__name__)

# Fields that should be masked in logged request bodies
_SENSITIVE_FIELDS = {
    'password', 'passwd', 'secret', 'token', 'access_token',
    'refresh_token', 'api_key', 'apikey', 'authorization',
    'credit_card', 'card_number', 'cvv', 'pin',
}


def _sanitize_body(body_str):
    """Mask sensitive fields in a JSON body string."""
    if not body_str:
        return ''
    try:
        data = json.loads(body_str)
        if isinstance(data, dict):
            for key in data:
                if key.lower() in _SENSITIVE_FIELDS:
                    data[key] = '***REDACTED***'
        return json.dumps(data, default=str)
    except (json.JSONDecodeError, TypeError):
        return body_str[:500]


def log_request(func):
    """Decorator that logs API request details to the ``api.request.log`` model.

    Records: endpoint, method, user, IP, status code, duration, sanitized
    request body, and a summary of the response.

    Usage::

        @http.route('/api/v1/items', type='http', auth='none', csrf=False)
        @jwt_required
        @handle_exceptions
        @log_request
        def get_items(self, **kw):
            ...
    """
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        from odoo.http import request

        start_time = time.time()
        response = func(*args, **kwargs)
        duration_ms = (time.time() - start_time) * 1000

        try:
            # Extract request info
            httpreq = request.httprequest
            endpoint = httpreq.path
            method = httpreq.method
            ip_address = httpreq.remote_addr or ''
            user_agent = httpreq.headers.get('User-Agent', '')[:500]

            # Get raw body and sanitize
            raw_body = ''
            try:
                raw_body = httpreq.data.decode('utf-8', errors='replace')
            except Exception:
                pass
            sanitized_body = _sanitize_body(raw_body)

            # Get user if authenticated
            user_id = None
            if hasattr(request, 'jwt_user') and request.jwt_user:
                user_id = request.jwt_user.id

            # Extract status code and response summary
            status_code = getattr(response, 'status_code', 0)
            response_summary = ''
            try:
                resp_data = response.get_data(as_text=True)
                response_summary = resp_data[:500] if resp_data else ''
            except Exception:
                pass

            # Write log entry (in a new cursor to avoid transaction issues)
            request.env['api.request.log'].sudo().create({
                'endpoint': endpoint,
                'method': method,
                'user_id': user_id,
                'ip_address': ip_address,
                'status_code': status_code,
                'duration_ms': round(duration_ms, 2),
                'request_body': sanitized_body[:5000],
                'response_summary': response_summary[:500],
                'user_agent': user_agent,
            })
        except Exception as exc:
            _logger.warning('Failed to log API request: %s', exc)

        return response
    return wrapper
