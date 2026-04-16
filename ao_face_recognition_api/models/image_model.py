from odoo import fields, models

class Images(models.Model):
    _name = "image.model"
    _description = "Employee Face Image"
    _order = "id desc"

    name = fields.Char(string="Name")
    images = fields.Binary(string="Images", attachment=True, required=True)
    employee_id_rel = fields.Many2one("hr.employee", string="Employee", required=True, ondelete="cascade", index=True)
    mimetype = fields.Char(string="MIME Type")
