"""Attendance Service — BUSINESS LOGIC LAYER.

This file coordinates repositories and applies attendance business rules.
It does not know anything about HTTP requests or response formatting.
"""

import logging
from datetime import datetime, time, timedelta
from odoo import _

import pytz
from odoo.exceptions import ValidationError

from ..repositories.attendance_repository import AttendanceRepository

_logger = logging.getLogger(__name__)


class AttendanceService:
    """Handle attendance business rules for API endpoints."""

    @staticmethod
    def _get_default_timezone(env):
        """Return the configured timezone used for attendance calculations."""
        return (
            env['ir.config_parameter'].sudo().get_param('ao_attendance_api.default_timezone')
            or 'Asia/Riyadh'
        )

    @staticmethod
    def _get_checkin_buffer_minutes(env):
        """Return the configured early check-in buffer in minutes."""
        value = env['ir.config_parameter'].sudo().get_param('ao_attendance_api.checkin_buffer_minutes', '15')
        try:
            return max(0, int(value))
        except (TypeError, ValueError):
            return 15

    @staticmethod
    def _get_now_utc():
        """Return the current UTC datetime as a timezone-aware value."""
        return pytz.UTC.localize(datetime.utcnow())

    @staticmethod
    def _get_now_local(env, timezone_name=None):
        """Return the current local datetime in the configured timezone."""
        tz_name = timezone_name or AttendanceService._get_default_timezone(env)
        return AttendanceService._get_now_utc().astimezone(pytz.timezone(tz_name))

    @staticmethod
    def _local_day_boundaries_to_utc(env, target_date, timezone_name=None):
        """Convert one local calendar day into UTC-naive query boundaries."""
        tz = pytz.timezone(timezone_name or AttendanceService._get_default_timezone(env))
        start_local = tz.localize(datetime.combine(target_date, time.min))
        end_local = tz.localize(datetime.combine(target_date + timedelta(days=1), time.min))
        return (
            start_local.astimezone(pytz.UTC).replace(tzinfo=None),
            end_local.astimezone(pytz.UTC).replace(tzinfo=None),
        )

    @staticmethod
    def _local_month_boundaries_to_utc(env, year, month, timezone_name=None):
        """Convert one local month into UTC-naive query boundaries."""
        tz = pytz.timezone(timezone_name or AttendanceService._get_default_timezone(env))
        start_local = tz.localize(datetime(year, month, 1, 0, 0, 0))
        if month == 12:
            next_month = datetime(year + 1, 1, 1, 0, 0, 0)
        else:
            next_month = datetime(year, month + 1, 1, 0, 0, 0)
        end_local = tz.localize(next_month)
        return (
            start_local.astimezone(pytz.UTC).replace(tzinfo=None),
            end_local.astimezone(pytz.UTC).replace(tzinfo=None),
        )

    @staticmethod
    def _get_current_company(env):
        """Return the active company from the environment context."""
        company_id = env.context.get('force_company') or env.context.get('company_id') or env.company.id
        return env['res.company'].browse(company_id)

    @staticmethod
    def _get_employee(env, user):
        """Return the employee linked to the authenticated user in the active company scope."""
        company = AttendanceService._get_current_company(env)
        employee = AttendanceRepository.get_employee_by_user(env, user.id, company=company)
        if not employee:
            raise ValidationError(_('No employee linked to this user in the selected company.'))
        return employee

    @staticmethod
    def _float_to_time(float_value):
        """Convert an attendance calendar float hour into a Python time object."""
        hours = int(float_value)
        minutes = int(round((float_value - hours) * 60))
        if minutes == 60:
            hours += 1
            minutes = 0
        if hours >= 24:
            hours = 23
            minutes = 59
        return time(hour=hours, minute=minutes)

    @staticmethod
    def _can_bypass_shift_validation(env, user):
        """Return True when the user can bypass shift validation."""
        try:
            return user.has_group('ao_attendance_api.group_free_checkout')
        except Exception:
            return False

    @staticmethod
    def _validate_shift_time(env, user, employee):
        """Validate whether the employee can check in now based on the shift rules."""
        if AttendanceService._can_bypass_shift_validation(env, user):
            return True, '', None

        if not employee.resource_calendar_id:
            return True, '', None

        timezone_name = employee.tz or AttendanceService._get_default_timezone(env)
        now_local = AttendanceService._get_now_local(env, timezone_name=timezone_name)
        day_of_week = now_local.date().weekday()
        shifts = AttendanceRepository.get_shift_attendances(
            env,
            employee.resource_calendar_id.id,
            day_of_week,
        )
        if not shifts:
            return True, '', None

        shift_starts = []
        for shift in shifts:
            start_time = AttendanceService._float_to_time(shift.hour_from)
            local_start = pytz.timezone(timezone_name).localize(datetime.combine(now_local.date(), start_time))
            shift_starts.append(local_start)

        earliest_start = min(shift_starts)
        earliest_allowed = earliest_start - timedelta(minutes=AttendanceService._get_checkin_buffer_minutes(env))
        if now_local.replace(second=0, microsecond=0) < earliest_allowed.replace(second=0, microsecond=0):
            return (
                False,
                'You cannot check in before the allowed shift buffer window.',
                earliest_allowed.strftime('%H:%M'),
            )
        return True, '', None

    @staticmethod
    def _uuid_message(env, uuid_value, employee):
        """Call the optional UUID verification model when it exists."""
        if not uuid_value or 'uuid.model' not in env:
            return None
        try:
            result = env['uuid.model'].sudo().check_and_update_uuid(uuid_value, employee.id)
            if isinstance(result, dict):
                return result.get('message') or result.get('uuid') or ''
            return str(result) if result else None
        except Exception as exc:
            _logger.warning('UUID verification failed for employee %s: %s', employee.id, exc)
            return None

    @staticmethod
    def _build_checkin_vals(payload):
        """Build ORM values for a check-in operation from the normalized payload."""
        vals = {'in_mode': 'systray'}
        if payload.get('longitude') is not None:
            vals['in_longitude'] = payload['longitude']
        if payload.get('latitude') is not None:
            vals['in_latitude'] = payload['latitude']
        if payload.get('ip_address'):
            vals['in_ip_address'] = payload['ip_address']
        return vals

    @staticmethod
    def _build_checkout_vals(payload):
        """Build ORM values for a check-out operation from the normalized payload."""
        vals = {'out_mode': 'systray'}
        if payload.get('longitude') is not None:
            vals['out_longitude'] = payload['longitude']
        if payload.get('latitude') is not None:
            vals['out_latitude'] = payload['latitude']
        if payload.get('ip_address'):
            vals['out_ip_address'] = payload['ip_address']
        return vals

    @staticmethod
    def check_in(env, user, payload=None):
        """Create a standalone check-in for the authenticated employee."""
        payload = payload or {}
        employee = AttendanceService._get_employee(env, user)
        open_attendance = AttendanceRepository.get_open_attendance(env, employee.id)
        if open_attendance:
            raise ValidationError(_('The employee is already checked in and must check out first.'))

        can_check_in, message, earliest_time = AttendanceService._validate_shift_time(env, user, employee)
        if not can_check_in:
            raise ValidationError(_('%s Earliest allowed time: %s' % (message, earliest_time or '-')))

        attendance = AttendanceRepository.create_check_in(
            env,
            employee.id,
            vals=AttendanceService._build_checkin_vals(payload),
        )
        AttendanceRepository.update_employee_last_attendance(employee, attendance)
        uuid_message = AttendanceService._uuid_message(env, payload.get('uuid'), employee)
        return attendance, uuid_message

    @staticmethod
    def check_out(env, user, payload=None):
        """Close the employee's open attendance record."""
        payload = payload or {}
        employee = AttendanceService._get_employee(env, user)
        open_attendance = AttendanceRepository.get_open_attendance(env, employee.id)
        if not open_attendance:
            raise ValidationError(_('The employee is not currently checked in.'))

        attendance = AttendanceRepository.write_check_out(
            open_attendance,
            vals=AttendanceService._build_checkout_vals(payload),
        )
        uuid_message = AttendanceService._uuid_message(env, payload.get('uuid'), employee)
        return attendance, uuid_message

    @staticmethod
    def check_in_out(env, user, payload=None):
        """Toggle between check-in and check-out based on the open attendance state."""
        payload = payload or {}
        employee = AttendanceService._get_employee(env, user)
        open_attendance = AttendanceRepository.get_open_attendance(env, employee.id)
        if open_attendance:
            attendance, uuid_message = AttendanceService.check_out(env, user, payload=payload)
            return attendance, 'checked out', uuid_message
        attendance, uuid_message = AttendanceService.check_in(env, user, payload=payload)
        return attendance, 'checked in', uuid_message

    @staticmethod
    def get_status(env, user):
        """Return a concise status payload for the authenticated employee."""
        employee = AttendanceService._get_employee(env, user)
        last = AttendanceRepository.get_last_attendance(env, employee.id)
        if not last:
            return {
                'status': 'never_checked_in',
                'attendance_state': 'checked_out',
                'employee_id': employee.id,
                'employee_name': employee.name,
                'last_check_in': None,
                'last_check_out': None,
                'can_check_in': True,
                'message': '',
                'earliest_check_in_time': None,
            }

        attendance_state = 'checked_in' if last.check_in and not last.check_out else 'checked_out'
        can_check_in = attendance_state == 'checked_out'
        message = ''
        earliest_time = None
        if can_check_in:
            can_check_in, message, earliest_time = AttendanceService._validate_shift_time(env, user, employee)
        return {
            'status': attendance_state,
            'attendance_state': attendance_state,
            'employee_id': employee.id,
            'employee_name': employee.name,
            'last_check_in': last.check_in,
            'last_check_out': last.check_out,
            'can_check_in': can_check_in,
            'message': message,
            'earliest_check_in_time': earliest_time,
        }

    @staticmethod
    def get_state(env, user):
        """Return the extended attendance state used by the legacy mobile app."""
        return AttendanceService.get_status(env, user)

    @staticmethod
    def _sum_completed_seconds(records):
        """Sum worked seconds from completed attendance records."""
        total = 0
        for record in records:
            if record.check_in and record.check_out:
                total += int((record.check_out - record.check_in).total_seconds())
        return total

    @staticmethod
    def get_total_hours_today(env, user):
        """Return total worked seconds for the current local day."""
        employee = AttendanceService._get_employee(env, user)
        now_local = AttendanceService._get_now_local(env)
        start_utc, end_utc = AttendanceService._local_day_boundaries_to_utc(env, now_local.date())
        company = AttendanceService._get_current_company(env)
        records = AttendanceRepository.get_completed_attendances_between(
            env,
            employee.id,
            start_utc,
            end_utc,
            company=company,
        )
        return AttendanceService._sum_completed_seconds(records)

    @staticmethod
    def get_pay_period_hours(env, user):
        """Return total worked seconds for the current local month."""
        employee = AttendanceService._get_employee(env, user)
        now_local = AttendanceService._get_now_local(env)
        start_utc, end_utc = AttendanceService._local_month_boundaries_to_utc(env, now_local.year, now_local.month)
        company = AttendanceService._get_current_company(env)
        records = AttendanceRepository.get_completed_attendances_between(
            env,
            employee.id,
            start_utc,
            end_utc,
            company=company,
        )
        return AttendanceService._sum_completed_seconds(records)

    @staticmethod
    def get_today_attendance(env, user):
        """Return today attendance records across the selected companies."""
        timezone_name = AttendanceService._get_default_timezone(env)
        now_local = AttendanceService._get_now_local(env, timezone_name)
        start_utc, end_utc = AttendanceService._local_day_boundaries_to_utc(env, now_local.date(), timezone_name)
        company_ids = AttendanceRepository.get_allowed_company_ids(env) or [AttendanceService._get_current_company(env).id]
        items = []
        for company in env['res.company'].browse(company_ids):
            company_env = AttendanceRepository.get_company_env(env, company)
            employee = AttendanceRepository.get_employee_by_user(company_env, user.id, company=company)
            if not employee:
                continue
            records = AttendanceRepository.get_attendances_between(company_env, employee.id, start_utc, end_utc, company=company)
            for attendance in records:
                edit_request = AttendanceRepository.get_edit_request_for_attendance(company_env, attendance.id)
                items.append({
                    'attendance': attendance,
                    'company': company,
                    'employee': employee,
                    'has_request': bool(edit_request),
                })
        return items

    @staticmethod
    def get_monthly_attendance(env, user):
        """Return current month attendance records across the selected companies."""
        timezone_name = AttendanceService._get_default_timezone(env)
        now_local = AttendanceService._get_now_local(env, timezone_name)
        start_utc, end_utc = AttendanceService._local_month_boundaries_to_utc(env, now_local.year, now_local.month, timezone_name)
        company_ids = AttendanceRepository.get_allowed_company_ids(env) or [AttendanceService._get_current_company(env).id]
        items = []
        for company in env['res.company'].browse(company_ids):
            company_env = AttendanceRepository.get_company_env(env, company)
            employee = AttendanceRepository.get_employee_by_user(company_env, user.id, company=company)
            if not employee:
                continue
            records = AttendanceRepository.get_attendances_between(company_env, employee.id, start_utc, end_utc, company=company)
            for attendance in records:
                edit_request = AttendanceRepository.get_edit_request_for_attendance(company_env, attendance.id)
                items.append({
                    'attendance': attendance,
                    'company': company,
                    'employee': employee,
                    'has_request': bool(edit_request),
                })
        return items

    @staticmethod
    def get_profile(env, user):
        """Return profile inputs required by the attendance profile endpoint."""
        employee = AttendanceService._get_employee(env, user)
        company = AttendanceService._get_current_company(env)
        return user, employee, company.id

    @staticmethod
    def get_history(env, user, page=1, per_page=20):
        """Return paginated attendance history for the authenticated employee."""
        employee = AttendanceService._get_employee(env, user)
        offset = (page - 1) * per_page
        return AttendanceRepository.get_attendance_history(env, employee.id, limit=per_page, offset=offset)
