# See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models
from odoo.exceptions import UserError


class SaleOrder(models.Model):
    _inherit = "sale.order"

    documents_folder_id = fields.Many2one(
        "documents.document",
        string="Documents Folder",
        copy=False,
        context=lambda env: {
            "default_folder_id": env.company.documents_sale_folder_id.id,
        },
        domain="[('type', '=', 'folder'), ('shortcut_document_id', '=', False), '|', ('company_id', '=', False), ('company_id', '=', company_id)]",
        index="btree_not_null",
        help="Folder in which all of the documents of this sale will be categorized.",
    )

    document_count = fields.Integer(compute="_compute_documents", export_string_translation=False)
    document_ids = fields.One2many("documents.document", compute="_compute_documents", export_string_translation=False)
    attachment_filename = fields.Char(
        string="Filename",
        related="documents_folder_id.access_url",
        readonly=True,
    )

    def _get_documents_sale_year(self):
        self.ensure_one()
        ref_date = self.date_order or self.create_date
        if not ref_date:
            return fields.Date.context_today(self).year
        if hasattr(ref_date, "year"):
            return ref_date.year
        return fields.Date.to_date(ref_date).year

    @api.depends("documents_folder_id")
    def _compute_documents(self):
        documents = self.env["documents.document"].search(
            [("type", "in", ("binary", "url")), ("id", "child_of", self.documents_folder_id.ids)]
        )
        for sale in self:
            if not sale.documents_folder_id:
                sale.document_ids = self.env["documents.document"]
                sale.document_count = 0
                continue
            parent_path = sale.documents_folder_id.parent_path
            document_ids = documents.filtered(
                lambda doc, parent_path=parent_path: doc.parent_path.startswith(parent_path)
            )
            sale.document_ids = document_ids
            sale.document_count = len(document_ids)

    def _create_documents_folder(self):
        Document = self.env["documents.document"]
        folders_to_create_vals = []
        orders_with_folder_to_create = []

        for order in self:
            if order.documents_folder_id:
                continue
            if not order.company_id.documents_sale_folder_id:
                raise UserError(
                    self.env._(
                        "Please configure the Sales Orders Documents Root Folder first in Documents > Configuration > Settings."
                    )
                )
            year_folder = Document.get_or_create_sale_year_folder(
                order.company_id, order._get_documents_sale_year()
            )
            folder_vals = {
                "access_internal": "none",
                "company_id": order.company_id.id,
                "folder_id": year_folder.id,
                "name": order.name,
                "type": "folder",
                "sequence": Document.sale_order_sequence_from_name(order.name),
            }
            folders_to_create_vals.append(folder_vals)
            orders_with_folder_to_create.append(order)

        if folders_to_create_vals:
            created_folders = Document.sudo().create(folders_to_create_vals)
            for sale, folder in zip(orders_with_folder_to_create, created_folders, strict=False):
                sale.sudo().documents_folder_id = folder
        return orders_with_folder_to_create

    def action_confirm(self):
        res = super().action_confirm()
        orders_without_folder = self.filtered(
            lambda order: order.state == "sale" and not order.documents_folder_id
        )
        orders_without_folder._create_documents_folder()
        return res

    def action_view_documents_sale(self):
        self.ensure_one()
        action = self.documents_folder_id.get_formview_action()
        if action["tag"] != "display_notification":
            action["context"] |= {
                "active_id": self.id,
                "active_model": "sale.order",
            }
        return action

    def action_create_documents_folder(self):
        self.ensure_one()
        if self.documents_folder_id:
            return self.action_view_documents_sale()
        if not self.company_id.documents_sale_folder_id:
            raise UserError(
                self.env._(
                    "Please configure the Sales Orders Documents Root Folder first in Documents > Configuration > Settings."
                )
            )
        self._create_documents_folder()
        return self.action_view_documents_sale()