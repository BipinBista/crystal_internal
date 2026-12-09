# See LICENSE file for full copyright and licensing details.
from odoo import fields, models


class ProjectTask(models.Model):
    _inherit = "project.task"

    # ------------------
    # Fields declaration
    # ------------------
    documents_folder_id = fields.Many2one(
        related="sale_order_id.documents_folder_id",
        string="Documents Folder",
        readonly=True,
    )

    document_count = fields.Integer(
        related="sale_order_id.document_count",
        string="Documents",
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
                "active_model": "project.task",
            }
        return action
