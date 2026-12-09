# See LICENSE file for full copyright and licensing details.
from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    # ------------------
    # Fields declaration
    # ------------------

    documents_sale_folder_id = fields.Many2one(
        comodel_name="documents.document",
        string="Root Folder",
        related="company_id.documents_sale_folder_id",
        readonly=False,
        check_company=True,
        help="Root Documents folder where folders for Sales Orders are created.",
    )
