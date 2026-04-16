"""Unit tests for the time off service layer."""

from unittest.mock import MagicMock, patch

from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError, UserError

from odoo.addons.ao_timeoff_api.services.timeoff_service import TimeOffService


class TestTimeOffService(TransactionCase):
    """Validate key time off service paths."""

    def test_get_balance_returns_color_mapping(self):
        """Balance items should include a resolved color hex."""
        env = self.env
        user = self.env.user

        employee = MagicMock()
        leave_type = MagicMock()
        leave_type.id = 10
        leave_type.name = 'Annual Leave'
        leave_type.color = 3

        allocations = MagicMock()
        allocations.mapped.return_value = []
        leaves = MagicMock()
        leaves.mapped.return_value = []

        with patch.object(TimeOffService, '_get_employee', return_value=employee), \
             patch('odoo.addons.ao_timeoff_api.repositories.timeoff_repository.TimeOffRepository.get_leave_types', return_value=[leave_type]), \
             patch('odoo.addons.ao_timeoff_api.repositories.timeoff_repository.TimeOffRepository.get_balance_days_for_type', return_value=7.0), \
             patch('odoo.addons.ao_timeoff_api.repositories.timeoff_repository.TimeOffRepository.get_allocations_for_employee_and_type', return_value=allocations), \
             patch('odoo.addons.ao_timeoff_api.repositories.timeoff_repository.TimeOffRepository.get_validated_leaves_for_employee_and_type', return_value=leaves):
            items = TimeOffService.get_balance(env=env, user=user)

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['remaining_days'], 7.0)
        self.assertTrue(items[0]['color_hex'].startswith('#'))

    def test_cancel_request_rejects_invalid_state(self):
        """Cancellation should be blocked outside draft and confirm states."""
        leave = MagicMock()
        leave.state = 'validate'
        leave.employee_id.id = 99

        employee = MagicMock()
        employee.id = 99

        with patch.object(TimeOffService, '_get_employee', return_value=employee), \
             patch('odoo.addons.ao_timeoff_api.repositories.timeoff_repository.TimeOffRepository.get_leave_by_id', return_value=leave):
            with self.assertRaises(UserError):
                TimeOffService.cancel_request(env=self.env, user=self.env.user, leave_id=1)

    def test_manager_action_rejects_unknown_action(self):
        """Unsupported manager actions should raise a validation error."""
        leave = MagicMock()
        leave.employee_id = MagicMock()
        manager_employee = MagicMock()
        manager_employee.user_id.id = 2

        with patch.object(TimeOffService, '_get_employee', return_value=manager_employee), \
             patch('odoo.addons.ao_timeoff_api.repositories.timeoff_repository.TimeOffRepository.get_leave_by_id', return_value=leave), \
             patch.object(TimeOffService, '_ensure_manager_can_access_leave', return_value=None):
            with self.assertRaises(ValidationError):
                TimeOffService.manager_action(env=self.env, user=self.env.user, leave_id=1, action='unknown')

    def test_create_request_confirms_leave(self):
        """New requests should end up in confirm state when possible."""
        employee = MagicMock()
        employee.id = 7

        leave_type = MagicMock()
        leave_type.id = 3
        leave_type.name = 'Annual Leave'

        leave = MagicMock()
        leave.state = 'draft'

        payload = {
            'holiday_status_id': 3,
            'request_date_from': '2026-04-10',
            'request_date_to': '2026-04-12',
            'name': 'Trip',
        }

        with patch.object(TimeOffService, '_get_employee', return_value=employee), \
             patch('odoo.addons.ao_timeoff_api.repositories.timeoff_repository.TimeOffRepository.get_leave_type', return_value=leave_type), \
             patch('odoo.addons.ao_timeoff_api.repositories.timeoff_repository.TimeOffRepository.create_leave', return_value=leave):
            result = TimeOffService.create_request(env=self.env, user=self.env.user, payload=payload)

        self.assertEqual(result, leave)
        self.assertTrue(leave.action_confirm.called or leave.write.called)
