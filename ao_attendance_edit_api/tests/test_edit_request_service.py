from unittest.mock import MagicMock, patch

from odoo.exceptions import AccessError, ValidationError
from odoo.tests.common import TransactionCase

from odoo.addons.ao_attendance_edit_api.services.edit_request_service import EditRequestService

class TestEditRequestService(TransactionCase):
    def test_validate_checkin_checkout_rejects_invalid_order(self):
        with self.assertRaises(ValidationError):
            EditRequestService._validate_checkin_checkout("2026-04-01 17:00:00", "2026-04-01 09:00:00")

    def test_ensure_admin_permissions_rejects_non_admin(self):
        user = MagicMock()
        user.has_group.return_value = False
        with self.assertRaises(AccessError):
            EditRequestService._ensure_admin_permissions(user)

    def test_create_request_rejects_foreign_attendance(self):
        employee = MagicMock()
        employee.id = 7
        employee.company_id.id = 1

        attendance = MagicMock()
        attendance.employee_id.id = 9
        attendance.employee_id.company_id.id = 1

        payload = {"attendance_id": 10, "check_in_new": "2026-04-01 09:00:00", "check_out_new": "2026-04-01 17:00:00"}

        env = MagicMock()
        env.company.id = 1

        with patch.object(EditRequestService, "_get_employee", return_value=employee),              patch("odoo.addons.ao_attendance_edit_api.repositories.edit_request_repository.EditRequestRepository.get_attendance_by_id", return_value=attendance):
            with self.assertRaises(AccessError):
                EditRequestService.create_request(env, self.env.user, payload)

    def test_direct_update_attendance_rejects_missing_record(self):
        env = MagicMock()
        user = MagicMock()
        user.has_group.return_value = True

        with patch.object(EditRequestService, "_ensure_admin_permissions", return_value=True),              patch("odoo.addons.ao_attendance_edit_api.repositories.edit_request_repository.EditRequestRepository.get_attendance_by_id", return_value=False):
            with self.assertRaises(ValidationError):
                EditRequestService.direct_update_attendance(env, user, 1, {"check_in": "2026-04-01 09:00:00", "check_out": "2026-04-01 17:00:00"})
