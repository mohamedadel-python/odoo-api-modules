from odoo import fields, models


class ResUsers(models.Model):
    _inherit = 'res.users'

    fcm_token = fields.Text(string='FCM Token')

    def _get_group_xml_ids(self):
        """Return a list of external XML IDs for all groups this user
        belongs to.

        Example return value::

            ['base.group_user', 'base.group_system', 'stock.group_stock_manager']

        Used by the JWT handler to embed roles in access token claims and
        by the ``@authorize`` decorator to check permissions.
        """
        self.ensure_one()
        result = []
        for group in self.groups_id:
            external_ids = group.get_external_id()
            xml_id = external_ids.get(group.id)
            if xml_id:
                result.append(xml_id)
        return result
