{
    'name': 'Attendance API',
    'version': '18.0.1.2.0',
    'category': 'Human Resources/API',
    'summary': 'REST attendance endpoints built on ao_base_api for mobile and custom clients',
    'description': """
Attendance API Module
=====================

Production-ready attendance REST endpoints for Odoo 18 built on top of ao_base_api.

Main features:
- Check-in / check-out endpoints
- Toggle endpoint for legacy mobile behavior
- Attendance state / status endpoints
- Today and monthly attendance endpoints
- Total hours and pay-period hours endpoints
- Employee profile endpoint
- Multi-company support through ao_base_api
- Configurable timezone and early check-in buffer
- UUID verification hook when uuid.model exists
- Clean layered architecture: Controller → Service → Repository → Serializer
    """,
    'author': 'Mohamed Adel M&M',
    'license': 'LGPL-3',
    'depends': ['ao_base_api', 'hr_attendance'],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/ir_config_parameter.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
