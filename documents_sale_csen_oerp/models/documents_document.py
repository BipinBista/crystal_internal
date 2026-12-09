# See LICENSE file for full copyright and licensing details.

import logging
import re

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.fields import Domain

_logger = logging.getLogger(__name__)

YEAR_FOLDER_PREFIX = "Sales Orders "
SALE_FOLDER_NAME_RE = re.compile(r"^S\d", re.IGNORECASE)


class DocumentsDocument(models.Model):
    _inherit = "documents.document"

    # ------------------
    # Fields declaration
    # ------------------

    sale_order_ids = fields.One2many(
        comodel_name="sale.order",
        inverse_name="documents_folder_id",
        string="Sales Orders",
    )
    folder_path = fields.Char(
        string="Folder path",
        compute="_compute_folder_path",
        store=True,
        index=True,
    )

    # -------------------------------------------------------------------------
    # SALE YEAR FOLDERS
    # -------------------------------------------------------------------------

    @api.model
    def _sale_year_folder_label(self, year):
        return f"{YEAR_FOLDER_PREFIX}{int(year)}"

    @api.model
    def _is_sale_year_folder_name(self, name):
        if not name or not name.startswith(YEAR_FOLDER_PREFIX):
            return False
        suffix = name[len(YEAR_FOLDER_PREFIX) :].strip()
        return suffix.isdigit() and len(suffix) == 4

    @api.model
    def _is_legacy_year_folder_name(self, name):
        """4-digit year folder (pre-migration naming, e.g. '2026')."""
        return bool(name) and len(name.strip()) == 4 and name.strip().isdigit()

    @api.model
    def _year_from_folder_name(self, name):
        if self._is_sale_year_folder_name(name):
            return int(name[len(YEAR_FOLDER_PREFIX) :].strip())
        if self._is_legacy_year_folder_name(name):
            return int(name.strip())
        return None

    @api.model
    def _is_year_folder_record(self, folder):
        return bool(folder) and self._year_from_folder_name(folder.name) is not None

    @api.model
    def _get_year_folder_under_root(self, root, year):
        """Find year folder under Sales root (standard or legacy name)."""
        label = self._sale_year_folder_label(year)
        folder = self.sudo().search(
            [
                ("type", "=", "folder"),
                ("folder_id", "=", root.id),
                ("name", "=", label),
            ],
            limit=1,
        )
        if not folder:
            folder = self.sudo().search(
                [
                    ("type", "=", "folder"),
                    ("folder_id", "=", root.id),
                    ("name", "=", str(int(year))),
                ],
                limit=1,
            )
        return folder

    def _resolve_year_parent_for_so(self, so_folder, root):
        parent = so_folder.folder_id
        if parent and parent.id != root.id:
            if self._is_year_folder_record(parent):
                return parent
        order = so_folder.sale_order_ids[:1]
        if order:
            year = order._get_documents_sale_year()
            year_folder = self._get_year_folder_under_root(root, year)
            if year_folder:
                return year_folder
            return self.sudo().new(
                {
                    "name": self._sale_year_folder_label(year),
                    "type": "folder",
                    "folder_id": root.id,
                }
            )
        return parent if parent and parent.id != root.id else self.env["documents.document"]

    @api.model
    def get_or_create_sale_year_folder(self, company, year):
        """Return the year folder under the company's Sales Orders root."""
        company.ensure_one()
        root = company.documents_sale_folder_id
        if not root:
            raise UserError(
                company.env._(
                    "Please configure the Sales Orders Documents Root Folder in Documents settings."
                )
            )
        label = self._sale_year_folder_label(year)
        domain = [
            ("type", "=", "folder"),
            ("folder_id", "=", root.id),
            ("name", "=", label),
            "|",
            ("company_id", "=", False),
            ("company_id", "=", company.id),
        ]
        folder = self.sudo().search(domain, limit=1)
        if folder:
            return folder
        return self.sudo().create(
            {
                "name": label,
                "type": "folder",
                "folder_id": root.id,
                "company_id": company.id,
                "access_internal": "view",
                "sequence": int(year),
            }
        )

    @api.model
    def sale_order_sequence_from_name(self, order_name):
        match = re.search(r"(\d+)\s*$", order_name or "")
        return int(match.group(1)) if match else 0

    @api.model
    def _documents_sale_roots(self):
        companies = self.env["res.company"].search([("documents_sale_folder_id", "!=", False)])
        return companies.mapped("documents_sale_folder_id").ids

    def _folder_ids_for_navigation(self, folder):
        """Ancestor folder ids from root to target (inclusive), under Sales roots only."""
        folder = folder.sudo()
        roots = set(self._documents_sale_roots())
        if not roots:
            return []
        chain = [folder.id]
        node = folder.folder_id
        while node:
            chain.append(node.id)
            if node.id in roots:
                break
            node = node.folder_id
        chain.reverse()
        if not chain or chain[0] not in roots:
            return []
        return chain

    @api.model
    def documents_folder_navigation(self, folder_id):
        """Return breadcrumb + ancestor ids to expand the left panel."""
        folder = self.sudo().browse(folder_id).exists()
        if not folder or folder.type != "folder":
            return False
        ancestors = self._folder_ids_for_navigation(folder)
        if not ancestors:
            return False
        return {
            "folder_id": folder.id,
            "folder_path": folder.folder_path or folder.name,
            "ancestor_ids": ancestors,
        }

    @api.model
    def documents_jump_target_for_name(self, name):
        """Unique SO folder id for search-panel jump (name like S40224)."""
        if not name or not SALE_FOLDER_NAME_RE.match(name.strip()):
            return False
        name = name.strip()
        roots = self._documents_sale_roots()
        if not roots:
            return False
        folders = self.sudo().search(
            [
                ("type", "=", "folder"),
                ("name", "=ilike", name),
                ("folder_id", "child_of", roots),
                ("shortcut_document_id", "=", False),
            ]
        )
        if len(folders) != 1:
            return False
        folder = folders[0]
        if not self._folder_ids_for_navigation(folder):
            return False
        return folder.id

    @api.model
    def documents_folder_search_tree(self, query, limit_so=40, limit_docs=15):
        """Hierarchical Sales Orders → year → SO folder → files for search dropdown."""
        query = (query or "").strip()
        if not query:
            return []
        roots = self.sudo().browse(self._documents_sale_roots())
        if not roots:
            return []
        q = query.lower()
        tree = []
        for root in roots:
            so_folders = self.sudo().search(
                [
                    ("type", "=", "folder"),
                    ("folder_id", "child_of", root.id),
                    ("id", "!=", root.id),
                    ("shortcut_document_id", "=", False),
                    "|",
                    ("name", "ilike", query),
                    ("folder_path", "ilike", query),
                ],
                limit=limit_so * 3,
                order="sequence asc, name asc, id desc",
            )
            so_folders = so_folders.filtered(
                lambda f: not self._is_year_folder_record(f)
                and (f.sale_order_ids or SALE_FOLDER_NAME_RE.match(f.name or ""))
            )[:limit_so]

            buckets = {}
            for so in so_folders:
                year_parent = so._resolve_year_parent_for_so(so, root)
                bucket_key = year_parent.id if year_parent.id else (year_parent.name or so.id)
                buckets.setdefault(bucket_key, {"year": year_parent, "sos": []})["sos"].append(so)

            root_children = []
            for bucket in sorted(
                buckets.values(),
                key=lambda b: b["year"].name or "",
                reverse=True,
            ):
                year = bucket["year"]
                so_nodes = []
                for so in bucket["sos"]:
                    doc_domain = [
                        ("folder_id", "=", so.id),
                        ("type", "!=", "folder"),
                        ("shortcut_document_id", "=", False),
                        ("name", "ilike", query),
                    ]
                    documents = self.sudo().search(
                        doc_domain, limit=limit_docs, order="name asc"
                    )
                    doc_nodes = [
                        {
                            "document_id": doc.id,
                            "name": doc.name,
                            "node_type": "document",
                            "folder_id": so.id,
                        }
                        for doc in documents
                    ]
                    ancestors = so._folder_ids_for_navigation(so)
                    so_nodes.append(
                        {
                            "folder_id": so.id,
                            "name": so.name,
                            "node_type": "folder",
                            "ancestor_ids": ancestors,
                            "has_children": True,
                            "children": doc_nodes,
                        }
                    )
                year_id = year.id if year.id else False
                year_ancestors = year._folder_ids_for_navigation(year) if year_id else [root.id]
                if not year_ancestors:
                    year_ancestors = [root.id]
                root_children.append(
                    {
                        "folder_id": year_id,
                        "name": year.name,
                        "node_type": "folder",
                        "ancestor_ids": year_ancestors,
                        "has_children": True,
                        "children": so_nodes,
                    }
                )

            root_match = q in (root.name or "").lower()
            if root_children or root_match:
                root_ancestors = root._folder_ids_for_navigation(root)
                tree.append(
                    {
                        "folder_id": root.id,
                        "name": root.name,
                        "node_type": "folder",
                        "ancestor_ids": root_ancestors,
                        "has_children": True,
                        "children": root_children,
                    }
                )
        return tree

    @api.model
    def documents_folder_tree_children(self, parent_folder_id, query=""):
        """Lazy children when expanding a folder node in the search dropdown."""
        parent = self.sudo().browse(parent_folder_id).exists()
        if not parent or parent.type != "folder":
            return []
        query = (query or "").strip()
        roots = set(self._documents_sale_roots())
        children = []
        if parent.id in roots:
            years = self.sudo().search(
                [("type", "=", "folder"), ("folder_id", "=", parent.id)],
                order="name desc",
            )
            for year in years.filtered(lambda f: self._is_year_folder_record(f)):
                if query and query.lower() not in (year.name or "").lower():
                    match_count = self.sudo().search_count(
                        [
                            ("type", "=", "folder"),
                            ("folder_id", "child_of", year.id),
                            ("folder_id", "!=", year.id),
                            ("name", "ilike", query),
                        ],
                        limit=1,
                    )
                    if not match_count:
                        continue
                children.append(
                    {
                        "folder_id": year.id,
                        "name": year.name,
                        "node_type": "folder",
                        "ancestor_ids": year._folder_ids_for_navigation(year),
                        "has_children": True,
                    }
                )
            return children
        if self._is_year_folder_record(parent):
            domain = [
                ("type", "=", "folder"),
                ("folder_id", "=", parent.id),
                ("shortcut_document_id", "=", False),
                "|",
                ("sale_order_ids", "!=", False),
                ("name", "=ilike", "S%"),
            ]
            if query:
                domain.extend(
                    [
                        "|",
                        ("name", "ilike", query),
                        ("folder_path", "ilike", query),
                    ]
                )
            for so in self.sudo().search(domain, limit=50, order="sequence asc, name asc"):
                children.append(
                    {
                        "folder_id": so.id,
                        "name": so.name,
                        "node_type": "folder",
                        "ancestor_ids": so._folder_ids_for_navigation(so),
                        "has_children": True,
                    }
                )
            return children
        doc_domain = [
            ("folder_id", "=", parent.id),
            ("type", "!=", "folder"),
            ("shortcut_document_id", "=", False),
        ]
        if query:
            doc_domain.append(("name", "ilike", query))
        for doc in self.sudo().search(doc_domain, limit=30, order="name asc"):
            children.append(
                {
                    "document_id": doc.id,
                    "name": doc.name,
                    "node_type": "document",
                    "folder_id": parent.id,
                }
            )
        return children

    @api.model
    def documents_sale_folder_dropdown(self, query, limit=15):
        """Search dropdown entries for SO folder names (label = full breadcrumb path)."""
        query = (query or "").strip()
        if len(query) < 2:
            return []
        roots = self._documents_sale_roots()
        if not roots:
            return []
        domain = [
            ("type", "=", "folder"),
            ("shortcut_document_id", "=", False),
            ("folder_id", "child_of", roots),
            ("sale_order_ids", "!=", False),
            "|",
            ("name", "ilike", query),
            ("folder_path", "ilike", query),
        ]
        folders = self.sudo().search(
            domain,
            limit=limit,
            order="name asc, id asc",
        )
        result = []
        for folder in folders:
            ancestors = folder._folder_ids_for_navigation(folder)
            if not ancestors:
                continue
            result.append(
                {
                    "folder_id": folder.id,
                    "name": folder.name,
                    "label": folder.folder_path or folder.name,
                    "ancestor_ids": ancestors,
                }
            )
        return result

    @api.model
    def documents_customer_folder_dropdown(self, query, limit=8):
        """Customer header lines + indented SO folders for the search dropdown."""
        query = (query or "").strip()
        if len(query) < 2:
            return []
        Partner = self.env["res.partner"].with_context(active_test=False)
        partners = Partner.search(
            [("name", "ilike", query)],
            limit=limit,
            order="name asc",
        )
        if not partners:
            return []
        SaleOrder = self.env["sale.order"].sudo()
        entries = []
        for partner in partners:
            entries.append(
                {
                    "kind": "customer",
                    "partner_id": partner.id,
                    "label": partner.display_name,
                }
            )
            orders = SaleOrder.search(
                [
                    ("partner_id", "=", partner.id),
                    ("documents_folder_id", "!=", False),
                ],
                order="name asc",
                limit=15,
            )
            if query and not SALE_FOLDER_NAME_RE.match(query):
                narrowed = orders.filtered(lambda o: query.lower() in (o.name or "").lower())
                orders = narrowed[:12] if narrowed else orders[:8]
            for order in orders[:12]:
                folder = order.documents_folder_id
                ancestors = folder._folder_ids_for_navigation(folder)
                if not ancestors:
                    continue
                entries.append(
                    {
                        "kind": "sale_folder",
                        "folder_id": folder.id,
                        "partner_id": partner.id,
                        "name": order.name,
                        "label": folder.folder_path or order.name,
                        "ancestor_ids": ancestors,
                    }
                )
        return entries

    @api.model
    def _migrate_flat_so_folders_to_years(self):
        """Reparent existing SO folders from root into Sales Orders YYYY (idempotent)."""
        SaleOrder = self.env["sale.order"]
        orders = SaleOrder.search([("documents_folder_id", "!=", False)])
        moved = skipped = 0
        to_recompute = self.env["documents.document"]
        for order in orders:
            folder = order.documents_folder_id
            company = order.company_id
            root = company.documents_sale_folder_id
            if not root or not folder:
                skipped += 1
                continue
            year_folder = self.get_or_create_sale_year_folder(company, order._get_documents_sale_year())
            if folder.folder_id == year_folder:
                skipped += 1
                continue
            if (
                folder.folder_id
                and folder.folder_id != root
                and self._is_sale_year_folder_name(folder.folder_id.name or "")
            ):
                skipped += 1
                continue
            seq = self.sale_order_sequence_from_name(order.name)
            folder.sudo().write(
                {
                    "folder_id": year_folder.id,
                    "sequence": seq or folder.sequence,
                }
            )
            to_recompute |= folder | folder.search([("folder_id", "child_of", folder.id)])
            moved += 1
        if to_recompute:
            to_recompute._compute_folder_path()
        _logger.info(
            "documents_sale_csen_oerp: year migration moved=%s skipped=%s",
            moved,
            skipped,
        )
        return True

    @api.depends("folder_id", "folder_id.name", "folder_id.folder_id", "name", "type")
    def _compute_folder_path(self):
        for doc in self:
            parts = []
            current = doc if doc.type == "folder" else doc.folder_id
            while current:
                parts.append(current.name or "")
                current = current.folder_id
            parts.reverse()
            doc.folder_path = " › ".join(p for p in parts if p)

    # -------------------------------------------------------------------------
    # CRUD METHODS
    # -------------------------------------------------------------------------

    @api.model
    def _get_gc_clear_bin_domain(self):
        return Domain.AND(
            [
                super()._get_gc_clear_bin_domain(),
                [("sale_order_ids", "=", False)],
            ]
        )

    def _sale_folder_or_ancestor_in_self(self, sale_folder):
        sale_folder_ancestors = {
            int(ancestor_id) for ancestor_id in sale_folder.sudo().parent_path.split("/")[:-1]
        }
        return sale_folder_ancestors & set(self.ids)

    def _sale_year_folder_under_root(self, document):
        sale_folder = self.env.ref(
            "documents_sale_csen_oerp.document_sale_order_folder",
            raise_if_not_found=False,
        )
        if not sale_folder or not self._is_sale_year_folder_name(document.name or ""):
            return False
        return document.folder_id and document.folder_id.id == sale_folder.id

    @api.ondelete(at_uninstall=False)
    def unlink_except_sale_order_folder(self):
        sale_folder = self.env.ref("documents_sale_csen_oerp.document_sale_order_folder")
        if self._sale_folder_or_ancestor_in_self(sale_folder):
            raise UserError(
                self.env._(
                    'Uh-oh! The Sales app needs the "%s" folder, so you can’t delete it.',
                    sale_folder.name,
                )
            )
        if any(self._sale_year_folder_under_root(d) for d in self):
            if self.env["sale.order"].search_count([("documents_folder_id", "child_of", self.ids)]):
                raise UserError(
                    self.env._(
                        "You cannot delete year folders that contain sales order folders."
                    )
                )
        sales_with_folder = self.env["sale.order"].search([("documents_folder_id", "child_of", self.ids)])
        if sales_with_folder:
            raise UserError(
                self.env._(
                    "This action can't be performed, as it would remove the folders used by the following sales:\n%(sales)s\nTo continue, choose different folders for these sales.",
                    sales="\n".join(f"- {sale.name}" for sale in sales_with_folder),
                )
            )

    def write(self, vals):
        write_result = super().write(vals)

        sale_folder = self.env.ref(
            "documents_sale_csen_oerp.document_sale_order_folder",
            raise_if_not_found=False,
        )

        if sale_folder and not vals.get("active", True) and self._sale_folder_or_ancestor_in_self(sale_folder):
            raise UserError(
                self.env._(
                    'The "%s" folder is required by the Sales application and cannot be archived.',
                    sale_folder.name,
                )
            )
        if not vals.get("active", True):
            for document in self:
                if self._sale_year_folder_under_root(document):
                    raise UserError(
                        self.env._(
                            'The "%s" folder is required by the Sales application and cannot be archived.',
                            document.name,
                        )
                    )

        if {"folder_id", "name", "type"} & set(vals):
            children = self.search([("folder_id", "child_of", self.ids)]) if self else self
            (self | children)._compute_folder_path()

        return write_result

    @api.constrains("active")
    def _archive_except_sale_order_folder(self):
        if all(d.active for d in self):
            return
        sale_base_folder = self.env.ref(
            "documents_sale_csen_oerp.document_sale_order_folder",
            raise_if_not_found=False,
        )
        if sale_base_folder and sale_base_folder in self and not sale_base_folder.active:
            raise ValidationError(
                self.env._("You cannot archive the sales base folder (%s).", sale_base_folder.name)
            )