"""Attendance Serializer — DATA TRANSFORMATION LAYER.

This file converts Odoo records and service outputs into JSON-serializable
Python dictionaries. It also applies client-facing formatting such as 12-hour
clock rendering and human-friendly worked-hours text.
"""

import pytz


class AttendanceSerializer:
    """Serialize attendance business objects into API response payloads."""

    @staticmethod
    def _to_local_datetime(value, timezone_name):
        """Convert a UTC-naive datetime into the target timezone."""
        if not value:
            return None
        tz = pytz.timezone(timezone_name)
        return pytz.UTC.localize(value).astimezone(tz)

    @staticmethod
    def _format_time_12h(value, timezone_name):
        """Format a datetime as a 12-hour time string."""
        dt = AttendanceSerializer._to_local_datetime(value, timezone_name)
        return dt.strftime('%I:%M %p') if dt else None

    @staticmethod
    def _format_datetime(value, timezone_name):
        """Format a datetime as a full local timestamp string."""
        dt = AttendanceSerializer._to_local_datetime(value, timezone_name)
        return dt.strftime('%Y-%m-%d %H:%M:%S') if dt else None

    @staticmethod
    def _format_duration(seconds):
        """Convert a duration in seconds into the legacy compact format."""
        if not seconds:
            return '0h 0m'
        total_seconds = int(seconds)
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        return '%sh %sm' % (hours, minutes)

    @staticmethod
    def _format_worked_hours_float(float_hours):
        """Convert float worked hours into the legacy descriptive format."""
        if not float_hours:
            return '00 Hrs and 00 Mins'
        hours = int(float_hours)
        minutes = int(round((float_hours - hours) * 60))
        if minutes == 60:
            hours += 1
            minutes = 0
        return '%02d Hrs and %02d Mins' % (hours, minutes)

    @staticmethod
    def serialize_one(record, timezone_name='UTC', uuid_message=None):
        """Serialize a single attendance record for check-in/out responses."""
        data = {
            'id': record.id,
            'employee_id': record.employee_id.id,
            'employee_name': record.employee_id.name,
            'check_in': AttendanceSerializer._format_datetime(record.check_in, timezone_name),
            'check_out': AttendanceSerializer._format_datetime(record.check_out, timezone_name),
            'check_in_time': AttendanceSerializer._format_time_12h(record.check_in, timezone_name),
            'check_out_time': AttendanceSerializer._format_time_12h(record.check_out, timezone_name),
            'worked_hours': round(record.worked_hours, 2) if record.worked_hours else 0,
            'worked_hours_text': AttendanceSerializer._format_worked_hours_float(record.worked_hours),
            'in_longitude': getattr(record, 'in_longitude', None),
            'in_latitude': getattr(record, 'in_latitude', None),
            'out_longitude': getattr(record, 'out_longitude', None),
            'out_latitude': getattr(record, 'out_latitude', None),
        }
        if uuid_message:
            data['uuid'] = uuid_message
        return data

    @staticmethod
    def serialize_many(records, timezone_name='UTC'):
        """Serialize a collection of attendance records."""
        return [AttendanceSerializer.serialize_one(record, timezone_name=timezone_name) for record in records]

    @staticmethod
    def serialize_state(state_data):
        """Serialize the attendance state payload from the service layer."""
        return {
            'attendance_state': state_data.get('attendance_state'),
            'status': state_data.get('status'),
            'employee_id': state_data.get('employee_id'),
            'employee_name': state_data.get('employee_name'),
            'last_check_in': state_data.get('last_check_in'),
            'last_check_out': state_data.get('last_check_out'),
            'can_check_in': state_data.get('can_check_in', False),
            'message': state_data.get('message') or '',
            'earliest_check_in_time': state_data.get('earliest_check_in_time'),
        }

    @staticmethod
    def serialize_total_hours(seconds):
        """Serialize today's total worked hours."""
        return {'total_hours': AttendanceSerializer._format_duration(seconds)}

    @staticmethod
    def serialize_pay_period_total(seconds):
        """Serialize the current pay-period worked hours."""
        return {'total_time_for_this_month': AttendanceSerializer._format_duration(seconds)}

    @staticmethod
    def serialize_profile(user, employee, company_id):
        """Serialize the attendance profile payload."""
        contact = user.partner_id
        return {
            'uid': user.id,
            'name': contact.name,
            'email': contact.email,
            'phone': contact.phone,
            'company_id': company_id,
            'company_name': employee.company_id.name if employee.company_id else '',
            'department': employee.department_id.name if employee.department_id else '',
            'job_title': employee.job_id.name if employee.job_id else '',
        }

    @staticmethod
    def serialize_period_records(items, timezone_name='UTC'):
        """Serialize today/monthly attendance records."""
        data = []
        for item in items:
            attendance = item['attendance']
            company = item['company']
            employee = item['employee']
            data.append({
                'company_id': company.id,
                'company_name': company.name,
                'employee_id': employee.id,
                'id': attendance.id,
                'check_in': AttendanceSerializer._format_time_12h(attendance.check_in, timezone_name),
                'check_out': AttendanceSerializer._format_time_12h(attendance.check_out, timezone_name),
                'worked_hours': AttendanceSerializer._format_worked_hours_float(attendance.worked_hours),
                'worked_hours_decimal': round(attendance.worked_hours, 2) if attendance.worked_hours else 0,
                'in_longitude': getattr(attendance, 'in_longitude', None),
                'in_latitude': getattr(attendance, 'in_latitude', None),
                'out_longitude': getattr(attendance, 'out_longitude', None),
                'out_latitude': getattr(attendance, 'out_latitude', None),
                'has_request': item.get('has_request', False),
            })
        return data
