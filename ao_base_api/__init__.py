from . import models
from . import controllers
from . import utils


def _post_init_hook(env):
    """Auto-generate a secure JWT secret key on first install."""
    import secrets
    param = env['ir.config_parameter'].sudo()
    current = param.get_param('ao_base_api.jwt_secret_key')
    if not current or current == 'CHANGE-ME-TO-A-RANDOM-SECRET':
        param.set_param('ao_base_api.jwt_secret_key', secrets.token_hex(32))
