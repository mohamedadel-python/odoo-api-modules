import functools
import logging
import threading
import time

from .response import error_response

_logger = logging.getLogger(__name__)

# Global in-memory store: {key: [timestamp, timestamp, ...]}
_rate_store = {}
_rate_lock = threading.Lock()
_cleanup_counter = 0


def _cleanup_expired(window_seconds):
    """Remove entries older than the largest reasonable window."""
    global _cleanup_counter
    _cleanup_counter += 1
    # Only clean up every 1000 requests to avoid overhead
    if _cleanup_counter < 1000:
        return
    _cleanup_counter = 0
    cutoff = time.time() - window_seconds
    with _rate_lock:
        keys_to_delete = []
        for key, timestamps in _rate_store.items():
            _rate_store[key] = [t for t in timestamps if t > cutoff]
            if not _rate_store[key]:
                keys_to_delete.append(key)
        for key in keys_to_delete:
            del _rate_store[key]


def rate_limit(max_requests=60, window_seconds=60, key='ip'):
    """Decorator for in-memory sliding-window rate limiting.

    Args:
        max_requests: Maximum number of requests allowed in the window.
        window_seconds: Window size in seconds.
        key: How to identify the requester:
             ``'ip'`` — by client IP address,
             ``'user'`` — by authenticated user ID (requires ``@jwt_required``),
             ``'ip+endpoint'`` — by IP + route path combination.

    Returns a 429 response with ``Retry-After`` header when exceeded.

    Usage::

        @http.route('/api/v1/auth/login', type='http', auth='none',
                    methods=['POST'], csrf=False)
        @rate_limit(max_requests=5, window_seconds=60, key='ip')
        def login(self, **kw):
            ...
    """
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            from odoo.http import request

            # Check if rate limiting is enabled
            enabled = request.env['ir.config_parameter'].sudo().get_param(
                'ao_base_api.rate_limit_enabled', 'True',
            )
            if enabled.lower() not in ('true', '1', 'yes'):
                return func(*args, **kwargs)

            # Determine the rate-limit key
            client_ip = request.httprequest.remote_addr or 'unknown'
            if key == 'user':
                identifier = 'user:%s' % getattr(request, 'jwt_user', {})
                if hasattr(request, 'jwt_user') and request.jwt_user:
                    identifier = 'user:%s' % request.jwt_user.id
                else:
                    identifier = 'ip:%s' % client_ip
            elif key == 'ip+endpoint':
                endpoint_path = request.httprequest.path
                identifier = 'ip_ep:%s:%s' % (client_ip, endpoint_path)
            else:
                identifier = 'ip:%s' % client_ip

            now = time.time()
            cutoff = now - window_seconds

            with _rate_lock:
                if identifier not in _rate_store:
                    _rate_store[identifier] = []

                # Prune old timestamps for this key
                _rate_store[identifier] = [
                    t for t in _rate_store[identifier] if t > cutoff
                ]

                if len(_rate_store[identifier]) >= max_requests:
                    oldest_in_window = _rate_store[identifier][0]
                    retry_after = int(oldest_in_window + window_seconds - now) + 1
                    _logger.warning(
                        'Rate limit exceeded for %s (%d/%d in %ds)',
                        identifier, len(_rate_store[identifier]),
                        max_requests, window_seconds,
                    )
                    return error_response(
                        message='Too Many Requests',
                        errors={
                            'type': 'RateLimitExceeded',
                            'detail': 'Rate limit exceeded. Try again in %d seconds.' % retry_after,
                            'retry_after': retry_after,
                        },
                        status=429,
                    )

                _rate_store[identifier].append(now)

            _cleanup_expired(window_seconds)
            return func(*args, **kwargs)
        return wrapper
    return decorator
