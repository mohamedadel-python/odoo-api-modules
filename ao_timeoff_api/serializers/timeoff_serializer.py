"""Time off serializer.

This file converts leave records and service outputs into JSON-serializable
dictionaries for the time off API.
"""

from odoo import fields


class TimeOffSerializer:
    """Serialize time off business objects into API payloads."""

    STATE_LABELS = {
        'draft': 'Draft',
        'confirm': 'To Approve',
        'validate1': 'Second Approval',
        'validate': 'Approved',
        'refuse': 'Refused',
        'cancel': 'Cancelled',
    }

    @staticmethod
    def _format_date(value):
        """Format a date value as an ISO string."""
        if not value:
            return None
        if isinstance(value, str):
            return value
        return fields.Date.to_string(value)

    @staticmethod
    def serialize_leave(record):
        """Serialize one leave request record."""
        leave_type = record.holiday_status_id
        employee = record.employee_id
        return {
            'id': record.id,
            'employee_id': employee.id if employee else False,
            'employee_name': employee.name if employee else '',
            'leave_type_id': leave_type.id if leave_type else False,
            'leave_type_name': leave_type.name if leave_type else '',
            'state': record.state,
            'state_display': TimeOffSerializer.STATE_LABELS.get(record.state, record.state or ''),
            'name': record.name or '',
            'request_date_from': TimeOffSerializer._format_date(getattr(record, 'request_date_from', False) or getattr(record, 'date_from', False)),
            'request_date_to': TimeOffSerializer._format_date(getattr(record, 'request_date_to', False) or getattr(record, 'date_to', False)),
            'manager_id': record.employee_id.parent_id.user_id.id if record.employee_id and record.employee_id.parent_id and record.employee_id.parent_id.user_id else False,
            'manager_name': record.employee_id.parent_id.user_id.name if record.employee_id and record.employee_id.parent_id and record.employee_id.parent_id.user_id else '',
        }

    @staticmethod
    def serialize_leave_list(records):
        """Serialize a collection of leave requests."""
        return [TimeOffSerializer.serialize_leave(record) for record in records]

    @staticmethod
    def serialize_leave_type(record):
        """Serialize one leave type record."""
        return {
            'id': record.id,
            'name': record.name,
            'requires_allocation': bool(getattr(record, 'requires_allocation', False)),
            'color': getattr(record, 'color', 0),
        }

    @staticmethod
    def serialize_leave_types(records):
        """Serialize a collection of leave type records."""
        return [TimeOffSerializer.serialize_leave_type(record) for record in records]

    @staticmethod
    def serialize_balance_item(item):
        """Serialize one balance item dictionary from the service layer."""
        return {
            'leave_type_id': item.get('leave_type_id'),
            'leave_type_name': item.get('leave_type_name'),
            'remaining_days': float(item.get('remaining_days', 0.0)),
            'allocated_days': float(item.get('allocated_days', 0.0)),
            'taken_days': float(item.get('taken_days', 0.0)),
            'color_hex': item.get('color_hex'),
        }

    @staticmethod
    def serialize_balance_list(items):
        """Serialize a list of balance items."""
        return [TimeOffSerializer.serialize_balance_item(item) for item in items]
