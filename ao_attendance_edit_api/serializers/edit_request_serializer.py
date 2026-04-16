from odoo import fields

class EditRequestSerializer:
    @staticmethod
    def _format_datetime(value):
        if not value:
            return None
        if isinstance(value, str):
            return value
        return fields.Datetime.to_string(value)

    @staticmethod
    def serialize_request(record):
        attendance = record.attendance_id
        employee = record.employee_id
        company = employee.company_id if employee else False
        return {
            "id": record.id,
            "employee_id": employee.id if employee else False,
            "employee_name": employee.name if employee else "",
            "company_id": company.id if company else False,
            "company_name": company.name if company else "",
            "attendance_id": attendance.id if attendance else False,
            "check_in_old": EditRequestSerializer._format_datetime(attendance.check_in if attendance else False),
            "check_out_old": EditRequestSerializer._format_datetime(attendance.check_out if attendance else False),
            "check_in_new": EditRequestSerializer._format_datetime(record.check_in_new),
            "check_out_new": EditRequestSerializer._format_datetime(record.check_out_new),
            "state": record.state or "",
            "created_on": EditRequestSerializer._format_datetime(record.create_date),
            "approved_by": record.approved_by.id if record.approved_by else False,
            "approved_by_name": record.approved_by.name if record.approved_by else "",
            "approved_on": EditRequestSerializer._format_datetime(record.approved_on),
        }

    @staticmethod
    def serialize_request_list(records):
        return [EditRequestSerializer.serialize_request(record) for record in records]

    @staticmethod
    def serialize_attendance(record):
        employee = record.employee_id
        return {
            "id": record.id,
            "employee_id": employee.id if employee else False,
            "employee_name": employee.name if employee else "",
            "check_in": EditRequestSerializer._format_datetime(record.check_in),
            "check_out": EditRequestSerializer._format_datetime(record.check_out),
            "worked_hours": float(record.worked_hours or 0.0),
            "x_api_updated": bool(getattr(record, "x_api_updated", False)),
        }
