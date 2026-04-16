from odoo import fields

class UUIDRepository:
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
        allowed_company_ids = UUIDRepository.get_allowed_company_ids(env)
        if allowed_company_ids:
            employee = Employee.search([("user_id", "=", user_id), ("company_id", "in", allowed_company_ids), ("active", "=", True)], limit=1)
            if employee:
                return employee
        return Employee.search([("user_id", "=", user_id), ("active", "=", True)], limit=1)

    @staticmethod
    def get_uuid_by_value_and_employee(env, uuid_value, employee_id):
        return env["uuid.model"].sudo().search([("uuid", "=", uuid_value), ("employee_id", "=", employee_id)], limit=1)

    @staticmethod
    def create_uuid(env, vals):
        vals = dict(vals or {})
        vals.setdefault("approval_flag", False)
        return env["uuid.model"].sudo().create(vals)

    @staticmethod
    def write_uuid(record, vals):
        vals = dict(vals or {})
        if "approval_flag" in vals:
            now = fields.Datetime.now()
            if vals["approval_flag"]:
                vals.setdefault("approval_date", now)
                vals.setdefault("rejection_date", False)
            else:
                vals.setdefault("rejection_date", now)
        record.sudo().write(vals)
        return record

    @staticmethod
    def create_image(env, vals):
        return env["image.model"].sudo().create(vals)
