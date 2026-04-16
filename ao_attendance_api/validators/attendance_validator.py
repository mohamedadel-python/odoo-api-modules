"""Attendance Validator — INPUT VALIDATION LAYER.

Validates request payloads before they reach the service layer.
Raises odoo.exceptions.ValidationError on invalid input.
No business logic, no DB access.
"""

from odoo import _
from odoo.exceptions import ValidationError


class AttendanceValidator:
    """Validate attendance API request payloads and query params."""

    @staticmethod
    def _validate_coordinates(body):
        """Validate optional GPS coordinates when the client sends them."""
        latitude = body.get('latitude')
        longitude = body.get('longitude')
        if latitude is None and longitude is None:
            return
        if latitude is None or longitude is None:
            raise ValidationError(_("Both latitude and longitude are required when GPS is provided."))
        try:
            latitude = float(latitude)
            longitude = float(longitude)
        except (TypeError, ValueError):
            raise ValidationError(_("Latitude and longitude must be numeric values."))
        if not -90 <= latitude <= 90:
            raise ValidationError(_("Latitude must be between -90 and 90."))
        if not -180 <= longitude <= 180:
            raise ValidationError(_("Longitude must be between -180 and 180."))

    @staticmethod
    def validate_check_in(body):
        """Validate the standalone check-in request body."""
        body = body or {}
        AttendanceValidator._validate_coordinates(body)

    @staticmethod
    def validate_check_out(body):
        """Validate the standalone check-out request body."""
        body = body or {}
        AttendanceValidator._validate_coordinates(body)

    @staticmethod
    def validate_check_in_out_payload(body):
        """Validate the toggle check-in/check-out request body."""
        body = body or {}
        AttendanceValidator._validate_coordinates(body)

    @staticmethod
    def normalize_check_in_out_payload(body):
        """Normalize a toggle request body to stable primitive values."""
        body = body or {}
        return {
            'latitude': float(body['latitude']) if body.get('latitude') is not None else None,
            'longitude': float(body['longitude']) if body.get('longitude') is not None else None,
            'ip_address': body.get('ip_address') or '',
            'uuid': body.get('uuid') or '',
        }

    @staticmethod
    def validate_history_params(page, per_page):
        """Validate pagination parameters for the history endpoint."""
        if page < 1:
            raise ValidationError(_("Page must be greater than or equal to 1."))
        if per_page < 1 or per_page > 100:
            raise ValidationError(_("per_page must be between 1 and 100."))