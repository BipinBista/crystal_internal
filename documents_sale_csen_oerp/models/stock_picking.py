# See LICENSE file for full copyright and licensing details.
from odoo import fields, models


class StockPicking(models.Model):
    _inherit = "stock.picking"

    # ------------------
    # Fields declaration
    # ------------------
    documents_folder_id = fields.Many2one(
        related="sale_id.documents_folder_id",
        string="Documents Folder",
        readonly=True,
    )

    # -------------------------------------------------------------------------
    # ACTION METHODS
    # -------------------------------------------------------------------------
    def action_view_documents_sale(self):
        self.ensure_one()
        action = self.documents_folder_id.get_formview_action()
        if action["tag"] != "display_notification":
            action["context"] |= {
                "active_id": self.id,
                "active_model": "stock.picking",
            }
        return action
