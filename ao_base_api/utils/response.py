import json
import math
from werkzeug.wrappers import Response


def _json_response(body, status=200, headers=None):
    """Build a werkzeug Response with JSON content type."""
    response_headers = [('Content-Type', 'application/json; charset=utf-8')]
    if headers:
        response_headers.extend(headers)
    return Response(
        json.dumps(body, default=str),
        status=status,
        headers=response_headers,
    )


def success_response(data=None, message='Success', status=200, headers=None):
    """Return a standardized success JSON response.

    Body shape:
        {
            "success": true,
            "message": "...",
            "data": <any>,
            "errors": null
        }
    """
    return _json_response({
        'success': True,
        'message': message,
        'data': data,
        'errors': None,
    }, status=status, headers=headers)


def error_response(message='Error', errors=None, status=400):
    """Return a standardized error JSON response.

    Body shape:
        {
            "success": false,
            "message": "...",
            "data": null,
            "errors": <any>
        }
    """
    return _json_response({
        'success': False,
        'message': message,
        'data': None,
        'errors': errors,
    }, status=status)


def paginated_response(data, total, page=1, per_page=20, message='Success'):
    """Return a standardized paginated JSON response.

    Body shape:
        {
            "success": true,
            "message": "...",
            "data": [...],
            "errors": null,
            "pagination": {
                "page": 1,
                "per_page": 20,
                "total": 100,
                "pages": 5
            }
        }
    """
    return _json_response({
        'success': True,
        'message': message,
        'data': data,
        'errors': None,
        'pagination': {
            'page': page,
            'per_page': per_page,
            'total': total,
            'pages': math.ceil(total / per_page) if per_page > 0 else 0,
        },
    })
