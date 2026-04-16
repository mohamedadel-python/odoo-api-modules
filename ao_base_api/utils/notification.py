import logging
import re

from odoo.tools import html2plaintext

_logger = logging.getLogger(__name__)

# Lazy-initialized Firebase app reference
_firebase_app = None
_firebase_initialized = False


def _ensure_firebase():
    """Lazily initialize the Firebase Admin SDK.

    Reads the credentials path from ``ir.config_parameter``.  If Firebase
    is not configured (empty path or ``notification_enabled`` is False),
    returns False so callers can degrade gracefully.
    """
    global _firebase_app, _firebase_initialized

    if _firebase_initialized:
        return _firebase_app is not None

    _firebase_initialized = True

    try:
        from odoo.http import request
        params = request.env['ir.config_parameter'].sudo()

        enabled = params.get_param('ao_base_api.notification_enabled', 'False')
        if enabled.lower() not in ('true', '1', 'yes'):
            _logger.info('FCM notifications are disabled via system parameter')
            return False

        cred_path = params.get_param('ao_base_api.firebase_credentials_path', '')
        if not cred_path:
            _logger.warning(
                'Firebase credentials path not configured. '
                'Set ao_base_api.firebase_credentials_path in System Parameters.'
            )
            return False

        import firebase_admin
        from firebase_admin import credentials

        cred = credentials.Certificate(cred_path)
        _firebase_app = firebase_admin.initialize_app(cred)
        _logger.info('Firebase Admin SDK initialized successfully')
        return True

    except Exception as exc:
        _logger.error('Failed to initialize Firebase: %s', exc)
        return False


class NotificationService:
    """Global FCM push notification service.

    Provides static methods for sending push notifications via Firebase
    Cloud Messaging.  All methods degrade gracefully if Firebase is not
    configured — they log a warning and return ``False`` instead of
    crashing.

    Usage::

        from odoo.addons.ao_base_api.utils.notification import NotificationService

        NotificationService.send_to_topic(
            topic='user_admin',
            title='Shift Reminder',
            body='Time to check in!',
        )
    """

    # ------------------------------------------------------------------
    # Topic helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _get_user_topic(user):
        """Generate a standardized FCM topic name from an Odoo user record.

        Matches the pattern used in ``ao_attendance_app_api``::

            user_{login_without_domain}

        where dots are replaced with underscores and the string is lowercased.
        """
        login = user.login or ''
        username = login.split('@')[0]
        return 'user_%s' % username.replace('.', '_').lower()

    # ------------------------------------------------------------------
    # HTML cleaning
    # ------------------------------------------------------------------

    @staticmethod
    def clean_html(html_content):
        """Strip HTML tags and clean up text for use in push notification bodies.

        Uses Odoo's built-in ``html2plaintext`` and cleans excessive newlines.
        """
        if not html_content:
            return ''
        text = html2plaintext(html_content).strip()
        text = re.sub(r'\n{3,}', '\n\n', text)
        return text

    # ------------------------------------------------------------------
    # Send methods
    # ------------------------------------------------------------------

    @staticmethod
    def send_to_topic(topic, title, body, data=None):
        """Send a notification to a single FCM topic.

        Args:
            topic: FCM topic name (e.g. ``'user_admin'``, ``'shift'``).
            title: Notification title.
            body: Notification body text.
            data: Optional dict of custom data payload.

        Returns:
            The message ID string on success, or ``False`` on failure.
        """
        if not _ensure_firebase():
            _logger.warning('Cannot send notification — Firebase not initialized')
            return False

        try:
            from firebase_admin import messaging

            message = messaging.Message(
                topic=topic,
                notification=messaging.Notification(title=title, body=body),
                data=data or {},
            )
            response = messaging.send(message)
            _logger.debug('Notification sent to topic "%s": %s', topic, response)
            return response
        except Exception as exc:
            _logger.warning('Failed to send notification to topic "%s": %s', topic, exc)
            return False

    @staticmethod
    def send_to_tokens(tokens, title, body, data=None):
        """Send a multicast notification to multiple FCM device tokens.

        Args:
            tokens: List of FCM token strings.
            title: Notification title.
            body: Notification body text.
            data: Optional dict of custom data payload.

        Returns:
            The ``BatchResponse`` object on success, or ``False`` on failure.
        """
        if not tokens:
            return False

        if not _ensure_firebase():
            _logger.warning('Cannot send notification — Firebase not initialized')
            return False

        try:
            from firebase_admin import messaging

            message = messaging.MulticastMessage(
                tokens=tokens,
                notification=messaging.Notification(title=title, body=body),
                data=data or {},
            )
            response = messaging.send_each_for_multicast(message)
            _logger.debug(
                'Multicast sent: %d success, %d failure',
                response.success_count, response.failure_count,
            )
            return response
        except Exception as exc:
            _logger.warning('Failed to send multicast notification: %s', exc)
            return False

    @staticmethod
    def send_to_user(user, title, body, data=None):
        """Send a notification to a single Odoo user via their topic.

        The topic is derived from the user's login using
        :meth:`_get_user_topic`.

        Args:
            user: ``res.users`` record.
            title: Notification title.
            body: Notification body text.
            data: Optional dict of custom data payload.

        Returns:
            The message ID string on success, or ``False`` on failure.
        """
        if not user or not user.login:
            _logger.warning('Cannot send notification — user or login is empty')
            return False

        topic = NotificationService._get_user_topic(user)
        return NotificationService.send_to_topic(topic, title, body, data)

    @staticmethod
    def send_to_users(users, title, body, data=None):
        """Send notifications to multiple Odoo users.

        Each user receives an individual topic-based notification.

        Args:
            users: ``res.users`` recordset.
            title: Notification title.
            body: Notification body text.
            data: Optional dict of custom data payload.

        Returns:
            List of dicts::

                [
                    {'user_id': 5, 'login': 'john', 'success': True, 'response': '...'},
                    {'user_id': 8, 'login': 'jane', 'success': False, 'error': '...'},
                ]
        """
        if not users:
            return []

        if not _ensure_firebase():
            _logger.warning('Cannot send notifications — Firebase not initialized')
            return [
                {'user_id': u.id, 'login': u.login, 'success': False, 'error': 'Firebase not initialized'}
                for u in users
            ]

        results = []
        for user in users:
            if not user.login:
                results.append({
                    'user_id': user.id,
                    'login': '',
                    'success': False,
                    'error': 'User has no login',
                })
                continue

            topic = NotificationService._get_user_topic(user)
            try:
                from firebase_admin import messaging

                message = messaging.Message(
                    topic=topic,
                    notification=messaging.Notification(title=title, body=body),
                    data=data or {},
                )
                response = messaging.send(message)
                results.append({
                    'user_id': user.id,
                    'login': user.login,
                    'success': True,
                    'response': response,
                })
                _logger.debug('Notification sent to user %s (topic: %s)', user.login, topic)
            except Exception as exc:
                results.append({
                    'user_id': user.id,
                    'login': user.login,
                    'success': False,
                    'error': str(exc),
                })
                _logger.warning(
                    'Failed to send notification to user %s (topic: %s): %s',
                    user.login, topic, exc,
                )

        return results
