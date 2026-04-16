from odoo import fields, models

class UUIDTable(models.Model):
    _name = "uuid.model"
    _description = "Employee UUID"
    _order = "id desc"

    uuid = fields.Char(string="UUID", readonly=True, required=True, index=True)
    employee_id = fields.Many2one("hr.employee", string="Employee", required=True, ondelete="cascade", index=True)
    employee_connect = fields.Many2one("hr.employee", string="Employee Connect")
    approval_flag = fields.Boolean(string="Approved", default=False)
    approval_date = fields.Datetime(string="Approval Date")
    rejection_date = fields.Datetime(string="Rejection Date")

    _sql_constraints = [
        ("uuid_unique", "unique(uuid)", "UUID must be unique.")
    ]
