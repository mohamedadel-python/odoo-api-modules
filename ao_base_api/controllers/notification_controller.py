import logging

from odoo import http
from odoo.http import request

from .base import ApiController
from ..utils.auth_decorator import jwt_required, authorize
from ..utils.exception_handler import handle_exceptions
from ..utils.notification import NotificationService
from ..utils.request_logger import log_request
from ..utils.response import success_response, error_response

_logger = logging.getLogger(__name__)


class NotificationController(ApiController):
    """Client-facing endpoints for FCM push notification management."""

    # ------------------------------------------------------------------
    # POST /api/v1/notifications/register-token
    # ------------------------------------------------------------------

    @http.route(
        '/api/v1/notifications/register-token',
        type='http', auth='none', methods=['POST'], csrf=False,
    )
    @jwt_required
    @handle_exceptions
    @log_request
    def register_token(self, **kw):
        """Register or update the authenticated user's FCM device token.

        Request body::

            {"fcm_token": "fHbSbkyfTGO-c6og..."}

        Idempotent — calling twice with the same token is safe.
        """
        body = self._get_json_body()
        fcm_token = body.get('fcm_token', '').strip()

        if not fcm_token:
            return error_response(
                message='Validation failed',
                errors={'fcm_token': ['FCM token is required']},
                status=400,
            )

        request.jwt_user.sudo().write({'fcm_token': fcm_token})

        return success_response(message='FCM token registered')

    # ------------------------------------------------------------------
    # DELETE /api/v1/notifications/unregister-token
    # ------------------------------------------------------------------

    @http.route(
        '/api/v1/notifications/unregister-token',
        type='http', auth='none', methods=['DELETE'], csrf=False,
    )
    @jwt_required
    @handle_exceptions
    @log_request
    def unregister_token(self, **kw):
        """Clear the authenticated user's FCM token.

        Typically called on mobile app logout to stop receiving
        push notifications on this device.
        """
        request.jwt_user.sudo().write({'fcm_token': False})

        return success_response(message='FCM token removed')

    # ------------------------------------------------------------------
    # POST /api/v1/notifications/send  (admin only)
    # ------------------------------------------------------------------

    @http.route(
        '/api/v1/notifications/send',
        type='http', auth='none', methods=['POST'], csrf=False,
    )
    @jwt_required
    @authorize(roles=['base.group_system'])
    @handle_exceptions
    @log_request
    def send_notification(self, **kw):
        """Send a push notification to a topic or specific users.

        Admin-only endpoint for testing or operational notifications.

        Request body (topic)::

            {
                "type": "topic",
                "topic": "user_admin",
                "title": "Test Notification",
                "body": "Hello from admin",
                "data": {"action": "open_home"}
            }

        Request body (users)::

            {
                "type": "users",
                "user_ids": [5, 8],
                "title": "Test Notification",
                "body": "Hello from admin",
                "data": {"action": "open_home"}
            }
        """
        body = self._get_json_body()
        send_type = body.get('type', '')
        title = body.get('title', '').strip()
        msg_body = body.get('body', '').strip()
        data = body.get('data') or {}

        if not title or not msg_body:
            return error_response(
                message='Validation failed',
                errors={'title': ['Title and body are required']},
                status=400,
            )

        if send_type == 'topic':
            topic = body.get('topic', '').strip()
            if not topic:
                return error_response(
                    message='Validation failed',
                    errors={'topic': ['Topic is required when type is "topic"']},
                    status=400,
                )
            result = NotificationService.send_to_topic(topic, title, msg_body, data)
            return success_response(
                data={'message_id': result or None},
                message='Notification sent to topic "%s"' % topic,
            )

        elif send_type == 'users':
            user_ids = body.get('user_ids', [])
            if not user_ids or not isinstance(user_ids, list):
                return error_response(
                    message='Validation failed',
                    errors={'user_ids': ['user_ids must be a non-empty list of integers']},
                    status=400,
                )
            users = request.env['res.users'].sudo().browse(user_ids).exists()
            if not users:
                return error_response(
                    message='No valid users found',
                    errors={'user_ids': ['None of the provided user IDs exist']},
                    status=404,
                )
            results = NotificationService.send_to_users(users, title, msg_body, data)
            return success_response(
                data={'results': results},
                message='Notification sent to %d user(s)' % len(users),
            )

        else:
            return error_response(
                message='Validation failed',
                errors={'type': ['Type must be "topic" or "users"']},
                status=400,
            )
