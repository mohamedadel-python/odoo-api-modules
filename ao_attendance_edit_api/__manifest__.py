# -*- coding: utf-8 -*-
{
    "name": "AO Attendance Edit API",
    "version": "18.0.1.0.1",
    "summary": "REST API endpoints for attendance edit requests and controlled attendance updates.",
    "category": "Hidden",
    "author": "Mohamed Adel M&M",
    "license": "LGPL-3",
    "depends": ["ao_base_api", "hr_attendance", "hr"],
    "data": [
        "security/ir.model.access.csv",
        "views/hr_attendance_edit_request_views.xml"
    ],
    "installable": True,
    "application": False
}
