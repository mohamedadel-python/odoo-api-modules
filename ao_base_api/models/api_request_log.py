import logging
from datetime import timedelta

from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class ApiRequestLog(models.Model):
    _name = 'api.request.log'
    _description = 'API Request Log'
    _order = 'created_at desc'

    endpoint = fields.Char(string='Endpoint', index=True, readonly=True)
    method = fields.Selection(
        [
            ('GET', 'GET'),
            ('POST', 'POST'),
            ('PUT', 'PUT'),
            ('PATCH', 'PATCH'),
            ('DELETE', 'DELETE'),
            ('OPTIONS', 'OPTIONS'),
        ],
        string='Method',
        readonly=True,
    )
    user_id = fields.Many2one(
        'res.users',
        string='User',
        readonly=True,
        index=True,
    )
    ip_address = fields.Char(string='IP Address', readonly=True)
    status_code = fields.Integer(string='Status Code', readonly=True)
    duration_ms = fields.Float(string='Duration (ms)', readonly=True)
    request_body = fields.Text(string='Request Body', readonly=True)
    response_summary = fields.Char(
        string='Response Summary',
        size=500,
        readonly=True,
    )
    created_at = fields.Datetime(
        string='Created At',
        default=fields.Datetime.now,
        readonly=True,
        index=True,
    )
    user_agent = fields.Char(string='User Agent', readonly=True)

    # ------------------------------------------------------------------
    # Cron
    # ------------------------------------------------------------------

    @api.model
    def _cron_purge_old_logs(self):
        """Delete request logs older than the configured retention period."""
        retention_days = int(self.env['ir.config_parameter'].sudo().get_param(
            'ao_base_api.log_retention_days', 30,
        ))
        cutoff = fields.Datetime.now() - timedelta(days=retention_days)
        old_logs = self.sudo().search([('created_at', '<', cutoff)])
        count = len(old_logs)
        if old_logs:
            old_logs.unlink()
        _logger.info('Purged %d API request logs older than %d days', count, retention_days)
