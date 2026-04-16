from unittest.mock import MagicMock, patch

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests.common import TransactionCase

from odoo.addons.ao_face_recognition_api.services.uuid_service import UUIDService

class TestUUIDService(TransactionCase):
    def test_check_and_update_uuid_creates_when_toggle_enabled_and_missing(self):
        employee = MagicMock()
        employee.id = 7
        employee.sudo.return_value = employee
        employee.checked_toggle_flag = True

        created = MagicMock()
        created.id = 10
        created.uuid = "abc"
        created.approval_flag = True
        created.approval_date = False
        created.rejection_date = False
        created.employee_id = employee
        created.employee_connect = False

        with patch.object(UUIDService, "_get_employee", return_value=employee),              patch("odoo.addons.ao_face_recognition_api.repositories.uuid_repository.UUIDRepository.get_uuid_by_value_and_employee", return_value=False),              patch("odoo.addons.ao_face_recognition_api.repositories.uuid_repository.UUIDRepository.create_uuid", return_value=created),              patch("odoo.addons.ao_face_recognition_api.repositories.uuid_repository.UUIDRepository.write_uuid", return_value=created):
            result = UUIDService.check_and_update_uuid(self.env, self.env.user, "abc")

        self.assertEqual(result["state"], "created")

    def test_check_and_update_uuid_rejects_when_toggle_disabled_and_missing(self):
        employee = MagicMock()
        employee.id = 7
        employee.sudo.return_value = employee
        employee.checked_toggle_flag = False

        with patch.object(UUIDService, "_get_employee", return_value=employee),              patch("odoo.addons.ao_face_recognition_api.repositories.uuid_repository.UUIDRepository.get_uuid_by_value_and_employee", return_value=False):
            with self.assertRaises(UserError):
                UUIDService.check_and_update_uuid(self.env, self.env.user, "abc")

    def test_register_uuid_blocks_when_toggle_disabled(self):
        employee = MagicMock()
        employee.checked_toggle_flag = False

        with patch.object(UUIDService, "_get_employee", return_value=employee):
            with self.assertRaises(AccessError):
                UUIDService.register_uuid(self.env, self.env.user, "abc")

    def test_upload_face_requires_image(self):
        employee = MagicMock()
        with patch.object(UUIDService, "_get_employee", return_value=employee):
            with self.assertRaises(ValidationError):
                UUIDService.upload_face_image(self.env, self.env.user, None)
