from odoo.exceptions import AccessError, UserError, ValidationError

from ..repositories.edit_request_repository import EditRequestRepository

class EditRequestService:
    @staticmethod
    def _get_employee(env, user):
        employee = EditRequestRepository.get_employee_by_user(env, user.id, company=env.company)
        if not employee:
            raise ValidationError("No employee linked to this user in the selected company.")
        return employee

    @staticmethod
    def _validate_checkin_checkout(check_in, check_out):
        if not check_in or not check_out:
            raise ValidationError("Both check_in and check_out are required.")
        if check_in >= check_out:
            raise ValidationError("check_in must be earlier than check_out.")

    @staticmethod
    def _ensure_admin_permissions(user):
        if not (user.has_group("base.group_system") or user.has_group("hr.group_hr_manager")):
            raise AccessError("Insufficient permissions.")
        return True

    @staticmethod
    def create_request(env, user, payload):
        employee = EditRequestService._get_employee(env, user)
        attendance = EditRequestRepository.get_attendance_by_id(env, payload["attendance_id"])

        if not attendance:
            raise ValidationError("Attendance not found.")

        if attendance.employee_id.id != employee.id:
            raise AccessError("Attendance not found or not yours.")

        attendance_company_id = attendance.employee_id.company_id.id
        allowed_company_ids = env.context.get("allowed_company_ids", [env.company.id])

        if attendance_company_id not in allowed_company_ids:
            raise AccessError("Attendance is not in your allowed company scope.")

        EditRequestService._validate_checkin_checkout(
            payload["check_in_new"],
            payload["check_out_new"],
        )

        return EditRequestRepository.create_edit_request(env, {
            "employee_id": employee.id,
            "attendance_id": attendance.id,
            "check_in_new": payload["check_in_new"],
            "check_out_new": payload["check_out_new"],
            "state": "pending",
        })
    @staticmethod
    def list_my_requests(env, user):
        employee = EditRequestService._get_employee(env, user)
        return EditRequestRepository.search_employee_edit_requests(env, employee.id)

    @staticmethod
    def list_all_requests(env, user, page=1, per_page=20):
        EditRequestService._ensure_admin_permissions(user)
        offset = (page - 1) * per_page
        return EditRequestRepository.search_all_edit_requests(env, limit=per_page, offset=offset)

    @staticmethod
    def approve_request(env, user, request_id):
        EditRequestService._ensure_admin_permissions(user)
        record = EditRequestRepository.get_edit_request_by_id(env, request_id)
        if not record:
            raise ValidationError("Edit request not found.")
        if not record.attendance_id:
            raise ValidationError("Edit request has no linked attendance.")
        if record.state == "approved":
            raise UserError("Edit request is already approved.")
        EditRequestService._validate_checkin_checkout(record.check_in_new, record.check_out_new)
        attendance = EditRequestRepository.update_attendance(record.attendance_id, {
            "check_in": record.check_in_new,
            "check_out": record.check_out_new,
        })
        EditRequestRepository.approve_request(record, user)
        return record, attendance

    @staticmethod
    def direct_update_attendance(env, user, attendance_id, payload):
        EditRequestService._ensure_admin_permissions(user)
        attendance = EditRequestRepository.get_attendance_by_id(env, attendance_id)
        if not attendance:
            raise ValidationError("Attendance not found.")
        EditRequestService._validate_checkin_checkout(payload.get("check_in"), payload.get("check_out"))
        return EditRequestRepository.update_attendance(attendance, {
            "check_in": payload.get("check_in"),
            "check_out": payload.get("check_out"),
        })
