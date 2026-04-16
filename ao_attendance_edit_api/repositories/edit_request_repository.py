from odoo import fields

class EditRequestRepository:
    @staticmethod
    def get_allowed_company_ids(env):
        return [int(cid) for cid in (env.context.get("allowed_company_ids") or []) if cid]

    @staticmethod
    def get_employee_by_user(env, user_id, company=None):
        Employee = env["hr.employee"].sudo()
        if company:
            employee = Employee.search([("user_id", "=", user_id), ("company_id", "=", company.id), ("active", "=", True)], limit=1)
            if employee:
                return employee
        allowed_company_ids = EditRequestRepository.get_allowed_company_ids(env)
        if allowed_company_ids:
            employee = Employee.search([("user_id", "=", user_id), ("company_id", "in", allowed_company_ids), ("active", "=", True)], limit=1)
            if employee:
                return employee
        return Employee.search([("user_id", "=", user_id), ("active", "=", True)], limit=1)

    @staticmethod
    def get_attendance_by_id(env, attendance_id):
        return env["hr.attendance"].sudo().browse(int(attendance_id)).exists()

    @staticmethod
    def create_edit_request(env, vals):
        return env["hr.attendance.edit.request"].sudo().create(vals)

    @staticmethod
    def get_edit_request_by_id(env, request_id):
        return env["hr.attendance.edit.request"].sudo().browse(int(request_id)).exists()

    @staticmethod
    def search_employee_edit_requests(env, employee_id):
        return env["hr.attendance.edit.request"].sudo().search([("employee_id", "=", employee_id)], order="create_date desc, id desc")

    @staticmethod
    def search_all_edit_requests(env, limit=20, offset=0):
        domain = []
        allowed_company_ids = EditRequestRepository.get_allowed_company_ids(env)
        if allowed_company_ids:
            domain.append(("employee_id.company_id", "in", allowed_company_ids))
        total = env["hr.attendance.edit.request"].sudo().search_count(domain)
        records = env["hr.attendance.edit.request"].sudo().search(domain, order="create_date desc, id desc", limit=limit, offset=offset)
        return records, total

    @staticmethod
    def update_attendance(attendance, vals):
        vals = dict(vals or {})
        if "x_api_updated" in attendance._fields:
            vals.setdefault("x_api_updated", True)
        attendance.sudo().write(vals)
        return attendance

    @staticmethod
    def approve_request(record, approver_user):
        record.sudo().write({
            "state": "approved",
            "approved_by": approver_user.id,
            "approved_on": fields.Datetime.now(),
        })
        return record
