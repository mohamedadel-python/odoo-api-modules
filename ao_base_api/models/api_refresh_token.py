import hashlib
import logging
import secrets
from datetime import timedelta

from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class ApiRefreshToken(models.Model):
    _name = 'api.refresh.token'
    _description = 'API Refresh Token'
    _order = 'created_at desc'

    # ------------------------------------------------------------------
    # Fields
    # ------------------------------------------------------------------

    token = fields.Char(
        string='Token Hash',
        required=True,
        index=True,
        readonly=True,
    )
    user_id = fields.Many2one(
        'res.users',
        string='User',
        required=True,
        ondelete='cascade',
        index=True,
        readonly=True,
    )
    expires_at = fields.Datetime(
        string='Expires At',
        required=True,
        readonly=True,
    )
    is_revoked = fields.Boolean(
        string='Revoked',
        default=False,
    )
    device_info = fields.Char(
        string='Device Info',
        readonly=True,
    )
    ip_address = fields.Char(
        string='IP Address',
        readonly=True,
    )
    user_agent = fields.Char(
        string='User Agent',
        readonly=True,
    )
    last_used_at = fields.Datetime(
        string='Last Used At',
        readonly=True,
    )
    created_at = fields.Datetime(
        string='Created At',
        default=fields.Datetime.now,
        readonly=True,
    )
    parent_token_id = fields.Many2one(
        'api.refresh.token',
        string='Rotated From',
        readonly=True,
    )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _generate_raw_token():
        """Generate a cryptographically secure random token string."""
        return secrets.token_urlsafe(64)

    @staticmethod
    def _hash_token(raw_token):
        """SHA-256 hash a raw token for safe database storage."""
        return hashlib.sha256(raw_token.encode('utf-8')).hexdigest()

    def _get_refresh_expiry_days(self):
        return int(self.env['ir.config_parameter'].sudo().get_param(
            'ao_base_api.refresh_token_expiry_days', 7,
        ))

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def create_refresh_token(self, user_id, device_info=None, ip_address=None, user_agent=None):
        """Create a new refresh token for *user_id*.

        Returns the **raw** token string (the only time it is available
        unhashed).  The hash is stored in the database.
        """
        raw_token = self._generate_raw_token()
        hashed = self._hash_token(raw_token)
        expiry_days = self._get_refresh_expiry_days()

        self.sudo().create({
            'token': hashed,
            'user_id': user_id,
            'expires_at': fields.Datetime.now() + timedelta(days=expiry_days),
            'device_info': device_info or '',
            'ip_address': ip_address or '',
            'user_agent': user_agent or '',
            'last_used_at': fields.Datetime.now(),
        })
        return raw_token

    def validate_and_rotate(self, raw_token, ip_address=None, user_agent=None):
        """Validate a refresh token and rotate it.

        Returns ``(new_raw_token, user_record)``.

        **Rotation logic:**

        1. Hash the incoming raw token.
        2. Find a matching non-revoked, non-expired record.
        3. If a *revoked* match is found → token reuse detected → revoke
           **all** tokens for that user (theft protection).
        4. Revoke the old token.
        5. Create a new refresh token linked to the old one.
        """
        hashed = self._hash_token(raw_token)
        now = fields.Datetime.now()

        # Check for reuse of a revoked token (theft detection)
        revoked_match = self.sudo().search([
            ('token', '=', hashed),
            ('is_revoked', '=', True),
        ], limit=1)
        if revoked_match:
            _logger.warning(
                'Refresh token reuse detected for user %s — revoking all tokens',
                revoked_match.user_id.id,
            )
            self.revoke_all_user_tokens(revoked_match.user_id.id)
            raise ValueError('Token reuse detected. All sessions have been revoked.')

        # Find valid token
        token_rec = self.sudo().search([
            ('token', '=', hashed),
            ('is_revoked', '=', False),
            ('expires_at', '>', now),
        ], limit=1)

        if not token_rec:
            raise ValueError('Invalid or expired refresh token')

        user = token_rec.user_id
        if not user.exists() or not user.active:
            raise ValueError('User not found or inactive')

        # Revoke the old token
        token_rec.write({'is_revoked': True})

        # Create rotated token
        new_raw = self._generate_raw_token()
        new_hashed = self._hash_token(new_raw)
        expiry_days = self._get_refresh_expiry_days()

        self.sudo().create({
            'token': new_hashed,
            'user_id': user.id,
            'expires_at': fields.Datetime.now() + timedelta(days=expiry_days),
            'device_info': token_rec.device_info,
            'ip_address': ip_address or token_rec.ip_address,
            'user_agent': user_agent or token_rec.user_agent,
            'last_used_at': fields.Datetime.now(),
            'parent_token_id': token_rec.id,
        })
        return new_raw, user

    def revoke_token(self, raw_token):
        """Revoke a single refresh token (logout)."""
        hashed = self._hash_token(raw_token)
        token_rec = self.sudo().search([
            ('token', '=', hashed),
            ('is_revoked', '=', False),
        ], limit=1)
        if token_rec:
            token_rec.write({'is_revoked': True})
        return True

    def revoke_all_user_tokens(self, user_id):
        """Revoke **all** refresh tokens for a user (logout-all)."""
        tokens = self.sudo().search([
            ('user_id', '=', user_id),
            ('is_revoked', '=', False),
        ])
        if tokens:
            tokens.write({'is_revoked': True})
        return True

    def get_active_sessions(self, user_id):
        """Return all active (non-revoked, non-expired) sessions for a user.

        Each record represents one session with device/IP/last-used info.
        """
        now = fields.Datetime.now()
        return self.sudo().search([
            ('user_id', '=', user_id),
            ('is_revoked', '=', False),
            ('expires_at', '>', now),
        ], order='last_used_at desc')

    # ------------------------------------------------------------------
    # Cron
    # ------------------------------------------------------------------

    @api.model
    def _cron_purge_expired(self):
        """Delete tokens that are both expired and revoked, or expired
        for more than 30 days.  Keeps the table lean."""
        cutoff = fields.Datetime.now() - timedelta(days=30)
        stale = self.sudo().search([
            '|',
            '&', ('is_revoked', '=', True), ('expires_at', '<', fields.Datetime.now()),
            ('expires_at', '<', cutoff),
        ])
        count = len(stale)
        if stale:
            stale.unlink()
        _logger.info('Purged %d expired/revoked refresh tokens', count)
