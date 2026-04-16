from odoo import fields, models

class HrEmployee(models.Model):
    _inherit = "hr.employee"

    uuid_ids = fields.One2many("uuid.model", "employee_id", string="UUIDs")
    checked_toggle_flag = fields.Boolean(string="Accept new UUIDs", default=True)
