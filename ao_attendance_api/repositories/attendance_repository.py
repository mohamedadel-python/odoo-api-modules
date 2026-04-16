"""Attendance Repository — DATA ACCESS LAYER.

This file contains only ORM queries and low-level data access helpers.
It does not know anything about HTTP, response formatting, or controller
concerns. All methods return recordsets, primitive values, or plain dicts.
"""

from odoo import fields,api


class AttendanceRepository:
    """Provide reusable attendance data access helpers."""

    @staticmethod
    def get_allowed_company_ids(env):
        """Return the allowed company IDs from the current environment context."""
        return [int(cid) for cid in (env.context.get('allowed_company_ids') or []) if cid]

    @staticmethod
    def get_company_env(env, company):
        """Return an environment scoped to the given company.

        The helper preserves the full allowed company boundary while switching
        the active company for company-specific queries and record creation.
        """
        allowed_company_ids = AttendanceRepository.get_allowed_company_ids(env) or [company.id]
        ctx = dict(env.context or {})
        ctx.update({
            'allowed_company_ids': allowed_company_ids,
            'company_id': company.id,
            'force_company': company.id,
        })
        return api.Environment(env.cr, env.user.id, ctx)

    @staticmethod
    def get_employee_by_user(env, user_id, company=None):
        """Return the employee linked to the given user.

        The method first tries the requested company, then falls back to any
        employee inside the currently allowed companies, and finally to any
        active employee linked to the user.
        """
        Employee = env['hr.employee'].sudo()
        if company:
            employee = Employee.search([
                ('user_id', '=', user_id),
                ('company_id', '=', company.id),
                ('active', '=', True),
            ], limit=1)
            if employee:
                return employee

        allowed_company_ids = AttendanceRepository.get_allowed_company_ids(env)
        if allowed_company_ids:
            employee = Employee.search([
                ('user_id', '=', user_id),
                ('company_id', 'in', allowed_company_ids),
                ('active', '=', True),
            ], limit=1)
            if employee:
                return employee

        return Employee.search([
            ('user_id', '=', user_id),
            ('active', '=', True),
        ], limit=1)

    @staticmethod
    def get_last_attendance(env, employee_id):
        """Return the latest attendance record for the given employee."""
        return env['hr.attendance'].sudo().search(
            [('employee_id', '=', employee_id)],
            order='check_in desc, id desc',
            limit=1,
        )

    @staticmethod
    def get_open_attendance(env, employee_id):
        """Return the currently open attendance record for the given employee."""
        return env['hr.attendance'].sudo().search(
            [('employee_id', '=', employee_id), ('check_out', '=', False)],
            order='check_in desc, id desc',
            limit=1,
        )

    @staticmethod
    def create_check_in(env, employee_id, vals=None):
        """Create a new check-in record using the current server time."""
        data = {
            'employee_id': employee_id,
            'check_in': fields.Datetime.now(),
        }
        if vals:
            data.update(vals)
        return env['hr.attendance'].sudo().with_context(check_access_rule=False).create(data)

    @staticmethod
    def write_check_out(record, vals=None):
        """Write the check-out time on an existing attendance record."""
        data = {'check_out': fields.Datetime.now()}
        if vals:
            data.update(vals)
        record.sudo().with_context(check_access_rule=False).write(data)
        return record

    @staticmethod
    def update_employee_last_attendance(employee, attendance):
        """Update employee.last_attendance_id when the field exists."""
        if 'last_attendance_id' in employee._fields:
            employee.sudo().write({'last_attendance_id': attendance.id})

    @staticmethod
    def get_attendance_history(env, employee_id, limit=20, offset=0):
        """Return paginated attendance history for one employee."""
        domain = [('employee_id', '=', employee_id)]
        total = env['hr.attendance'].sudo().search_count(domain)
        records = env['hr.attendance'].sudo().search(
            domain,
            order='check_in desc, id desc',
            limit=limit,
            offset=offset,
        )
        return records, total

    @staticmethod
    def get_attendances_between(env, employee_id, start_dt, end_dt, company=None):
        """Return attendance records within a datetime range for one employee."""
        Attendance = env['hr.attendance'].sudo()
        domain = [
            ('employee_id', '=', employee_id),
            ('check_in', '>=', start_dt),
            ('check_in', '<', end_dt),
        ]
        if company and 'company_id' in Attendance._fields:
            domain.append(('company_id', '=', company.id))
        return Attendance.search(domain, order='check_in desc, id desc')

    @staticmethod
    def get_completed_attendances_between(env, employee_id, start_dt, end_dt, company=None):
        """Return only completed attendance records inside the given range."""
        Attendance = env['hr.attendance'].sudo()
        domain = [
            ('employee_id', '=', employee_id),
            ('check_in', '>=', start_dt),
            ('check_in', '<', end_dt),
            ('check_out', '!=', False),
        ]
        if company and 'company_id' in Attendance._fields:
            domain.append(('company_id', '=', company.id))
        return Attendance.search(domain, order='check_in asc, id asc')

    @staticmethod
    def get_shift_attendances(env, calendar_id, day_of_week):
        """Return non-break attendance calendar lines for one weekday."""
        return env['resource.calendar.attendance'].sudo().search([
            ('calendar_id', '=', calendar_id),
            ('dayofweek', '=', str(day_of_week)),
            ('day_period', '!=', 'break'),
        ])

    @staticmethod
    def get_edit_request_for_attendance(env, attendance_id):
        """Return the linked attendance edit request when the model exists."""
        if 'hr.attendance.edit.request' not in env:
            return None
        return env['hr.attendance.edit.request'].sudo().search([
            ('attendance_id', '=', attendance_id),
        ], limit=1)

    @staticmethod
    def has_api_updated_flag(attendance):
        """Return whether the attendance was marked as updated through the API."""
        return bool(getattr(attendance, 'x_api_updated', False))
