"""Time off service.

This file contains business logic for employee and manager time off workflows.
"""

from odoo.exceptions import AccessError, UserError, ValidationError

from ..repositories.timeoff_repository import TimeOffRepository
from ..utils.timeoff_utils import TimeOffUtils


class TimeOffService:
    """Provide business logic for time off APIs."""

    @staticmethod
    def _get_active_company(env):
        """Return the active company record from the current environment context."""
        return env.company

    @staticmethod
    def _get_employee(env, user):
        """Return the employee linked to the authenticated user."""
        company = TimeOffService._get_active_company(env)
        employee = TimeOffRepository.get_employee_by_user(env, user.id, company=company)
        if not employee:
            raise ValidationError('No employee linked to this user in the selected company.')
        return employee

    @staticmethod
    def _ensure_manager_can_access_leave(manager_employee, leave):
        """Ensure the current manager can act on the target leave request."""
        if not leave or not leave.employee_id:
            raise ValidationError('The selected time off request does not exist.')

        target_employee = leave.employee_id
        manages_by_parent = bool(target_employee.parent_id and target_employee.parent_id.user_id and target_employee.parent_id.user_id.id == manager_employee.user_id.id)
        manages_by_department = bool(
            getattr(target_employee, 'department_id', False)
            and getattr(target_employee.department_id, 'manager_id', False)
            and target_employee.department_id.manager_id.user_id
            and target_employee.department_id.manager_id.user_id.id == manager_employee.user_id.id
        )

        if not (manages_by_parent or manages_by_department):
            raise AccessError('You are not allowed to manage this time off request.')

    @staticmethod
    def create_request(env, user, payload):
        """Create a new time off request and submit it to approval."""
        employee = TimeOffService._get_employee(env, user)
        leave_type = TimeOffRepository.get_leave_type(env, payload['holiday_status_id'])
        if not leave_type:
            raise ValidationError('The selected leave type does not exist.')

        vals = {
            'name': payload.get('name') or leave_type.name,
            'holiday_status_id': leave_type.id,
            'employee_id': employee.id,
            'request_date_from': payload['request_date_from'],
            'request_date_to': payload['request_date_to'],
        }
        if 'company_id' in env['hr.leave']._fields:
            vals['company_id'] = env.company.id
        if 'state' in env['hr.leave']._fields:
            vals['state'] = 'confirm'

        leave = TimeOffRepository.create_leave(env, vals)

        # Populate workflow validators when the underlying module provides helpers.
        if hasattr(leave, '_compute_date_from_to'):
            try:
                leave._compute_date_from_to()
            except Exception:
                pass

        if leave.state == 'draft':
            try:
                leave.action_confirm()
            except Exception:
                leave.write({'state': 'confirm'})
        elif leave.state != 'confirm':
            try:
                leave.write({'state': 'confirm'})
            except Exception:
                pass

        return leave

    @staticmethod
    def list_employee_requests(env, user, state=None, page=1, per_page=20):
        """Return paginated time off requests for the authenticated employee."""
        employee = TimeOffService._get_employee(env, user)
        offset = (page - 1) * per_page
        return TimeOffRepository.search_employee_leaves(env, employee.id, state=state, limit=per_page, offset=offset)

    @staticmethod
    def get_types(env, user):
        """Return visible leave types for the authenticated employee."""
        TimeOffService._get_employee(env, user)
        return TimeOffRepository.get_leave_types(env)

    @staticmethod
    def cancel_request(env, user, leave_id, reason=None):
        """Cancel a leave request when its workflow still allows cancellation."""
        employee = TimeOffService._get_employee(env, user)
        leave = TimeOffRepository.get_leave_by_id(env, leave_id)
        if not leave or leave.employee_id.id != employee.id:
            raise AccessError('You are not allowed to access this time off request.')

        if leave.state not in ('draft', 'confirm', 'validate1', 'validate'):
            raise UserError('This time off request cannot be cancelled.')

        reason = (reason or '').strip()
        if not reason:
            raise UserError('Cancellation reason is required.')

        cancel_result = leave.action_cancel() if hasattr(leave, 'action_cancel') else False

        if isinstance(cancel_result, dict) and cancel_result.get('res_model'):
            wizard_model = cancel_result.get('res_model')
            wizard_ctx = cancel_result.get('context', {}) or {}

            wizard_vals = {}

            for field_name in ('reason', 'cancel_reason', 'notes', 'note', 'description'):
                if field_name in env[wizard_model]._fields:
                    wizard_vals[field_name] = reason
                    break

            for field_name in ('leave_id', 'holiday_id', 'request_id'):
                if field_name in env[wizard_model]._fields:
                    wizard_vals[field_name] = leave.id
                    break

            wizard = env[wizard_model].with_context(wizard_ctx).sudo().create(wizard_vals)

            if hasattr(wizard, 'action_cancel_leave'):
                wizard.action_cancel_leave()
            else:
                raise UserError('Cancellation wizard could not be executed from API.')

            leave.invalidate_recordset()
            leave = TimeOffRepository.get_leave_by_id(env, leave.id)
            return leave

        if hasattr(leave, 'action_refuse'):
            leave.action_refuse()
        else:
            leave.write({'state': 'cancel'})

        return leave
    @staticmethod
    def manager_action(env, user, leave_id, action, payload=None):
        """Execute one manager workflow action on a leave request."""
        manager_employee = TimeOffService._get_employee(env, user)
        leave = TimeOffRepository.get_leave_by_id(env, leave_id)
        TimeOffService._ensure_manager_can_access_leave(manager_employee, leave)

        action = (action or '').strip().lower()
        payload = payload or {}

        if action == 'approve':
            if hasattr(leave, 'action_approve'):
                leave.action_approve()
            else:
                leave.write({'state': 'validate1'})
            return leave

        if action == 'validate':
            if hasattr(leave, 'action_validate'):
                leave.action_validate()
            else:
                leave.write({'state': 'validate'})
            return leave

        if action == 'refuse':
            reason = (payload.get('reason') or '').strip()
            if reason and hasattr(leave, 'message_post'):
                leave.message_post(body=reason)
            if hasattr(leave, 'action_refuse'):
                leave.action_refuse()
            else:
                leave.write({'state': 'refuse'})
            return leave

        raise ValidationError('Unsupported manager action: %s' % action)

    @staticmethod
    def list_manager_requests(env, user, state=None, page=1, per_page=20):
        """Return paginated manager-visible leave requests."""
        manager_employee = TimeOffService._get_employee(env, user)
        offset = (page - 1) * per_page
        return TimeOffRepository.search_manager_leaves(env, manager_employee, state=state, limit=per_page, offset=offset)

    @staticmethod
    def get_balance(env, user):
        """Return remaining balance per leave type for the authenticated employee."""
        employee = TimeOffService._get_employee(env, user)
        items = []

        for leave_type in TimeOffRepository.get_leave_types(env):
            remaining_days = TimeOffRepository.get_balance_days_for_type(env, employee, leave_type)

            allocations = TimeOffRepository.get_allocations_for_employee_and_type(
                env, employee.id, leave_type.id
            )
            allocated_days = sum(allocations.mapped('number_of_days')) if allocations else 0.0

            leaves = TimeOffRepository.get_validated_leaves_for_employee_and_type(
                env, employee.id, leave_type.id
            )
            taken_days = sum(leaves.mapped('number_of_days')) if leaves else 0.0

            items.append({
                'leave_type_id': leave_type.id,
                'leave_type_name': leave_type.name,
                'remaining_days': remaining_days,
                'allocated_days': allocated_days,
                'taken_days': taken_days,
                'color_hex': TimeOffUtils.get_color_hex(getattr(leave_type, 'color', 0)),
            })

        return items