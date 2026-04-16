"""Time off request validators.

This file validates request payloads and query parameters for the time off API.
"""

from odoo.exceptions import ValidationError


class TimeOffValidator:
    """Validate and normalize time off request data."""

    VALID_STATES = {
        None, '', 'pending', 'approved', 'refused',
        'draft', 'confirm', 'validate1', 'validate', 'refuse', 'cancel',
    }

    @staticmethod
    def validate_create_payload(payload):
        """Validate the create time off request payload."""
        if not isinstance(payload, dict):
            raise ValidationError('Request body must be a JSON object.')
        for key in ('holiday_status_id', 'request_date_from', 'request_date_to'):
            if not payload.get(key):
                raise ValidationError('The field `%s` is required.' % key)

    @staticmethod
    def normalize_create_payload(payload):
        """Normalize the create payload into strongly typed values."""
        return {
            'holiday_status_id': int(payload['holiday_status_id']),
            'request_date_from': payload['request_date_from'],
            'request_date_to': payload['request_date_to'],
            'name': (payload.get('name') or '').strip(),
        }

    @staticmethod
    def validate_list_filters(state=None, page=1, per_page=20):
        """Validate state filters and pagination values."""
        if state not in TimeOffValidator.VALID_STATES:
            raise ValidationError('Unsupported state filter: %s' % state)
        if int(page) < 1:
            raise ValidationError('Page must be greater than or equal to 1.')
        if int(per_page) < 1 or int(per_page) > 100:
            raise ValidationError('per_page must be between 1 and 100.')

    @staticmethod
    def validate_cancel_payload(body):
        if not isinstance(body, dict):
            raise ValidationError('Request body must be a valid JSON object.')

        reason = (body.get('reason') or '').strip()
        if not reason:
            raise ValidationError('Field "reason" is required.')
