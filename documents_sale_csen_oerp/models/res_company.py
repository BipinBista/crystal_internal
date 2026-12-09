# See LICENSE file for full copyright and licensing details.
from odoo import api, fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    documents_sale_folder_id = fields.Many2one(
        comodel_name="documents.document",
        string="Root Folder",
        check_company=True,
        help="Root Documents folder where folders for Sales Orders are created using action button.",
    )

    @api.model
    def cron_ensure_sale_year_folders(self):
        """Daily: ensure current (and on Jan 1, upcoming) year folders exist."""
        Document = self.env["documents.document"]
        for company in self.search([("documents_sale_folder_id", "!=", False)]):
            today = fields.Date.context_today(company)
            Document.get_or_create_sale_year_folder(company, today.year)
            if today.month == 1 and today.day == 1:
                Document.get_or_create_sale_year_folder(company, today.year + 1)