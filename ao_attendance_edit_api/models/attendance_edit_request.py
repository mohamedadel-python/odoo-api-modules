from odoo import api, fields, models
from odoo.exceptions import ValidationError


class HrAttendanceEditRequest(models.Model):
    _name = "hr.attendance.edit.request"
    _description = "Attendance Edit Request"
    _order = "create_date desc, id desc"

    employee_id = fields.Many2one(
        "hr.employee",
        string="Employee",
        required=True,
        ondelete="cascade",
        index=True,
        help="Employee who is requesting the attendance correction."
    )

    attendance_id = fields.Many2one(
        "hr.attendance",
        string="Attendance Record",
        required=True,
        ondelete="cascade",
        index=True,
        domain="[('employee_id', '=', employee_id)]",
        help="Attendance entry that will be reviewed and corrected for the selected employee."
    )

    check_in_new = fields.Datetime(
        string="Requested Check In",
        help="New check-in datetime requested by the employee."
    )

    check_out_new = fields.Datetime(
        string="Requested Check Out",
        help="New check-out datetime requested by the employee."
    )

    state = fields.Selection(
        [
            ("pending", "Pending"),
            ("approved", "Approved"),
        ],
        string="Status",
        default="pending",
        required=True,
        index=True,
        help="Current approval status of the attendance edit request."
    )

    approved_by = fields.Many2one(
        "res.users",
        string="Approved By",
        readonly=True,
        help="User who approved the attendance edit request."
    )

    approved_on = fields.Datetime(
        string="Approved On",
        readonly=True,
        help="Date and time when the attendance edit request was approved."
    )



    @api.constrains("check_in_new", "check_out_new")
    def _check_requested_datetimes(self):
        for rec in self:
            if rec.check_in_new and rec.check_out_new and rec.check_in_new >= rec.check_out_new:
                raise ValidationError("Requested check-in must be earlier than requested check-out.")