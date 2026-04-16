"""Attendance service unit tests.

The tests focus on service-level business rules so regressions are caught
before controller integration is exercised manually through Postman or clients.
"""

from datetime import datetime, timedelta
from unittest.mock import patch

import pytz

from odoo.tests.common import TransactionCase, tagged
from odoo import fields
from odoo.exceptions import ValidationError

from odoo.addons.ao_attendance_api.services.attendance_service import AttendanceService


@tagged('-at_install', 'post_install')
class TestAttendanceService(TransactionCase):
    """Validate attendance service business rules."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.user = cls.env['res.users'].create({
            'name': 'Attendance API User',
            'login': 'attendance.api.user',
            'email': 'attendance.api.user@example.com',
            'company_id': cls.company.id,
            'company_ids': [(6, 0, [cls.company.id])],
        })
        cls.calendar = cls.env['resource.calendar'].create({'name': 'Attendance Calendar'})
        cls.employee = cls.env['hr.employee'].create({
            'name': 'Attendance Employee',
            'user_id': cls.user.id,
            'company_id': cls.company.id,
            'resource_calendar_id': cls.calendar.id,
            'tz': 'Asia/Riyadh',
        })
        cls.env['ir.config_parameter'].sudo().set_param('ao_attendance_api.default_timezone', 'Asia/Riyadh')
        cls.env['ir.config_parameter'].sudo().set_param('ao_attendance_api.checkin_buffer_minutes', '15')
        cls.api_env = cls.env(user=cls.user).with_context(
            allowed_company_ids=[cls.company.id],
            company_id=cls.company.id,
            force_company=cls.company.id,
        )

    def setUp(self):
        super().setUp()
        self.env['hr.attendance'].sudo().search([('employee_id', '=', self.employee.id)]).unlink()
        self.env['resource.calendar.attendance'].sudo().search([('calendar_id', '=', self.calendar.id)]).unlink()

    def test_check_in_creates_open_attendance(self):
        """The service should create one open attendance when the employee checks in."""
        attendance, uuid_message = AttendanceService.check_in(self.api_env, self.user, payload={})
        self.assertTrue(attendance)
        self.assertFalse(attendance.check_out)
        self.assertEqual(attendance.employee_id.id, self.employee.id)
        self.assertFalse(uuid_message)

    def test_check_out_closes_open_attendance(self):
        """The service should close the existing open attendance on check-out."""
        attendance = self.env['hr.attendance'].sudo().create({
            'employee_id': self.employee.id,
            'check_in': fields.Datetime.now() - timedelta(hours=3),
        })
        updated, _uuid_message = AttendanceService.check_out(self.api_env, self.user, payload={})
        self.assertEqual(updated.id, attendance.id)
        self.assertTrue(updated.check_out)

    def test_check_in_out_toggles_between_open_and_closed(self):
        """The toggle endpoint should check in first and check out on the second call."""
        first_attendance, first_state, _ = AttendanceService.check_in_out(self.api_env, self.user, payload={})
        self.assertEqual(first_state, 'checked in')
        self.assertFalse(first_attendance.check_out)

        second_attendance, second_state, _ = AttendanceService.check_in_out(self.api_env, self.user, payload={})
        self.assertEqual(second_state, 'checked out')
        self.assertEqual(second_attendance.id, first_attendance.id)
        self.assertTrue(second_attendance.check_out)

    def test_shift_validation_blocks_early_checkin(self):
        """The service should block check-in before the configured shift buffer window."""
        self.env['resource.calendar.attendance'].sudo().create({
            'calendar_id': self.calendar.id,
            'name': 'Morning Shift',
            'dayofweek': '0',
            'hour_from': 9.0,
            'hour_to': 17.0,
            'day_period': 'morning',
        })
        mocked_now = pytz.timezone('Asia/Riyadh').localize(datetime(2026, 3, 30, 8, 30, 0))
        with patch.object(AttendanceService, '_get_now_local', return_value=mocked_now):
            with self.assertRaises(ValidationError):
                AttendanceService.check_in(self.api_env, self.user, payload={})

    def test_pay_period_hours_returns_completed_worked_time(self):
        """The service should sum completed attendance records for the current month."""
        now = fields.Datetime.now()
        self.env['hr.attendance'].sudo().create({
            'employee_id': self.employee.id,
            'check_in': now - timedelta(hours=5),
            'check_out': now - timedelta(hours=1),
        })
        seconds = AttendanceService.get_pay_period_hours(self.api_env, self.user)
        self.assertGreater(seconds, 0)
