{
    'name': 'API Base - JWT Authentication',
    'version': '18.0.1.0.0',
    'category': 'Technical/API',
    'summary': 'JWT-based REST API foundation with rotational refresh tokens, '
               'role-based authorization, and standardized responses',
    'description': """
        Professional REST API base module for Odoo 18.

        Features:
        - JWT access tokens + rotational refresh tokens
        - Active session management (device, IP, last used)
        - Role-based endpoint authorization via Odoo groups
        - Unified JSON response format for all endpoints
        - Global Odoo exception handling (AccessError, ValidationError, etc.)
        - In-memory rate limiting
        - Request audit logging
        - API versioning support
        - Firebase Cloud Messaging (FCM) push notification service
    """,
    'author': 'AO',
    'license': 'LGPL-3',
    'depends': ['base'],
    'external_dependencies': {
        'python': ['PyJWT', 'firebase_admin'],
    },
    'data': [
        'security/ao_base_api_security.xml',
        'security/ir.model.access.csv',
        'data/ir_config_parameter.xml',
        'data/cron.xml',
    ],
    'post_init_hook': '_post_init_hook',
    'installable': True,
    'application': False,
    'auto_install': False,
}
