from odoo import fields, models

class HrAttendance(models.Model):
    _inherit = "hr.attendance"

    x_api_updated = fields.Boolean(string="Updated via API", default=False, copy=False, index=True)
