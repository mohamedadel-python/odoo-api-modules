# -*- coding: utf-8 -*-
{
    "name": "AO Face Recognition API",
    "version": "18.0.1.0.2",
    "summary": "REST API endpoints for UUID registration, verification, and face upload workflows.",
    "category": "Hidden",
    "author": "Mohamed Adel M&M",
    "license": "LGPL-3",
    "depends": ["ao_base_api", "hr", "mail"],
    "data": [
        "security/ir.model.access.csv",
        "views/hr_employee_views.xml",
        "views/uuid_model_views.xml",
        "views/image_model_views.xml"
    ],
    "installable": True,
    "application": False
}
