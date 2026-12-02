# -*- coding: utf-8 -*-
import math

from odoo import api, fields, models, _
from odoo.tools import float_compare, float_is_zero


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    bista_show_components = fields.Boolean(
        compute='_compute_bista_component_availability_fields',
        compute_sudo=False,
    )
    bista_component_status = fields.Selection(
        selection=[
            ('in_stock', 'In stock'),
            ('short', 'Short'),
        ],
        compute='_compute_bista_component_availability_fields',
        compute_sudo=False,
    )
    bista_component_tooltip = fields.Char(
        compute='_compute_bista_component_availability_fields',
        compute_sudo=False,
    )
    bista_buildable_qty = fields.Float(
        compute='_compute_bista_component_availability_fields',
        digits='Product Unit',
        compute_sudo=False,
    )

    # -------------------------------------------------------------------------
    # Public API (UI / tests)
    # -------------------------------------------------------------------------

    @api.model
    def bista_component_availability_preview(self, values):
        """RPC entry for unsaved quotation lines (no database id yet)."""
        order_vals = values.get('order') or {}
        line_vals = values.get('line') or {}
        order = self.env['sale.order'].new(order_vals)
        line = self.new({**line_vals, 'order_id': order})
        return line.get_bista_component_availability_data()

    def get_bista_component_availability_data(self):
        """Return structured component availability for one sales order line."""
        self.ensure_one()
        empty = {
            'visible': False,
            'summary': {},
            'components': [],
            'has_subassembly': False,
            'bom_id': False,
            'bom_overview_action': False,
        }
        if not self._bista_is_component_scope():
            return empty

        bom_info = self._bista_resolve_bom()
        if not bom_info:
            return empty

        bom, bom_kind = bom_info
        warehouse = self.order_id.warehouse_id
        if not warehouse:
            return empty

        components = self._bista_build_component_rows(bom, bom_kind)
        summary = self._bista_build_summary(components, bom_kind)
        has_subassembly = any(c['is_subassembly'] for c in components)

        qty_in_bom_uom = self._bista_line_qty_in_bom_uom(bom)
        return {
            'visible': True,
            'summary': summary,
            'components': components,
            'has_subassembly': has_subassembly,
            'bom_id': bom.id,
            'bom_overview_action': self._bista_bom_overview_action(bom, qty_in_bom_uom, warehouse),
        }

    def action_bista_open_bom_overview(self):
        self.ensure_one()
        data = self.get_bista_component_availability_data()
        action = data.get('bom_overview_action')
        if not action:
            return False
        return action

    # -------------------------------------------------------------------------
    # Computes (batched)
    # -------------------------------------------------------------------------

    @api.depends(
        'display_type',
        'product_id',
        'product_uom_qty',
        'product_uom_id',
        'order_id.warehouse_id',
        'order_id.company_id',
    )
    def _compute_bista_component_availability_fields(self):
        batch_data = self._bista_batch_component_availability_data()
        for line in self:
            data = batch_data.get(line.id, {})
            line.bista_show_components = data.get('visible', False)
            summary = data.get('summary') or {}
            line.bista_component_status = summary.get('status') or False
            line.bista_component_tooltip = summary.get('tooltip') or ''
            line.bista_buildable_qty = summary.get('buildable_qty', 0.0)

    def _bista_batch_component_availability_data(self):
        result = {}
        scoped_lines = self.filtered(lambda l: l._bista_is_component_scope())
        for line in scoped_lines:
            result[line.id] = line.get_bista_component_availability_data()
        for line in self - scoped_lines:
            result[line.id] = {'visible': False, 'summary': {}}
        return result

    # -------------------------------------------------------------------------
    # Scope & BOM resolution
    # -------------------------------------------------------------------------

    def _bista_is_component_scope(self):
        self.ensure_one()
        if self.display_type:
            return False
        if not self.product_id or self.product_id.type == 'service':
            return False
        return bool(self._bista_resolve_bom())

    def _bista_resolve_bom(self):
        """Return (bom, 'kit'|'manufacture') or None."""
        self.ensure_one()
        product = self.product_id.with_company(self.company_id)
        warehouse = self.order_id.warehouse_id
        company = self.company_id

        kit_bom = self.env['mrp.bom']._bom_find(
            product,
            company_id=company.id,
            bom_type='phantom',
        )[product]
        if kit_bom:
            return kit_bom, 'kit'

        if not warehouse:
            return None
        Bom = self.env['mrp.bom']
        mfg_bom = Bom._bom_find(
            product,
            picking_type=warehouse.manu_type_id,
            company_id=company.id,
            bom_type='normal',
        )[product]
        if not mfg_bom:
            mfg_bom = Bom._bom_find(
                product,
                company_id=company.id,
                bom_type='normal',
            )[product]
        if mfg_bom:
            return mfg_bom, 'manufacture'
        return None

    def _bista_line_qty_in_bom_uom(self, bom):
        self.ensure_one()
        return self.product_uom_id._compute_quantity(
            self.product_uom_qty,
            bom.product_uom_id,
            rounding_method='HALF-UP',
        )

    # -------------------------------------------------------------------------
    # Component rows
    # -------------------------------------------------------------------------

    @api.model
    def _bista_is_inventory_tracked(self, product):
        """Untracked consumables (Track Inventory = off) are always treated as available."""
        return bool(product.is_storable)

    def _bista_build_component_rows(self, bom, bom_kind):
        self.ensure_one()
        warehouse = self.order_id.warehouse_id
        product = self.product_id
        qty_in_bom_uom = self._bista_line_qty_in_bom_uom(bom)
        factor = qty_in_bom_uom / bom.product_qty if bom.product_qty else qty_in_bom_uom
        never_attribute_values = product.product_template_attribute_value_ids - product.product_template_variant_value_ids

        bom_lines = bom.bom_line_ids.filtered(
            lambda bl: not bl._skip_bom_line(product, never_attribute_values)
        )
        tracked_products = bom_lines.product_id.filtered('is_storable')
        quantities = self._bista_read_product_quantities(tracked_products, warehouse)
        incoming_dates = self._bista_batch_expected_incoming_dates(tracked_products, warehouse)

        rows = []
        for bom_line in bom_lines:
            comp = bom_line.product_id
            qty_required = bom_line.product_uom_id._compute_quantity(
                bom_line.product_qty * factor,
                comp.uom_id,
                rounding_method='HALF-UP',
            )
            sub_bom = self.env['mrp.bom']._bom_find(
                comp,
                company_id=self.company_id.id,
            )[comp]
            if not self._bista_is_inventory_tracked(comp):
                rows.append({
                    'product_id': comp.id,
                    'name': comp.display_name,
                    'default_code': comp.default_code or '',
                    'qty_required': qty_required,
                    'uom_name': comp.uom_id.display_name,
                    'qty_on_hand': False,
                    'qty_free': False,
                    'qty_forecast': False,
                    'expected_date': False,
                    'status': 'available',
                    'is_subassembly': bool(sub_bom),
                    'is_untracked': True,
                })
                continue
            qty_available, free_qty, virtual_qty = quantities.get(comp.id, (0.0, 0.0, 0.0))
            status = self._bista_component_status(qty_required, free_qty, virtual_qty, comp.uom_id)
            rows.append({
                'product_id': comp.id,
                'name': comp.display_name,
                'default_code': comp.default_code or '',
                'qty_required': qty_required,
                'uom_name': comp.uom_id.display_name,
                'qty_on_hand': qty_available,
                'qty_free': free_qty,
                'qty_forecast': virtual_qty,
                'expected_date': incoming_dates.get(comp.id) or False,
                'status': status,
                'is_subassembly': bool(sub_bom),
                'is_untracked': False,
            })
        return rows

    def _bista_read_product_quantities(self, products, warehouse):
        """Batch-read on hand, free and forecasted qty for a warehouse."""
        if not products:
            return {}
        today = fields.Datetime.now()
        read_vals = products.with_context(
            warehouse_id=warehouse.id,
            to_date=today,
        ).read(['qty_available', 'free_qty', 'virtual_available'])
        return {
            row['id']: (
                row['qty_available'],
                row['free_qty'],
                row['virtual_available'],
            )
            for row in read_vals
        }

    def _bista_batch_expected_incoming_dates(self, products, warehouse):
        """Next expected incoming date per product (receipt / MO finish)."""
        if not products:
            return {}
        Move = self.env['stock.move']
        dest_loc = warehouse.lot_stock_id
        domain = [
            ('product_id', 'in', products.ids),
            ('state', 'in', ('waiting', 'confirmed', 'assigned', 'partially_available')),
            ('location_dest_id', 'child_of', dest_loc.id),
            ('location_id.usage', 'in', ('supplier', 'production', 'transit')),
        ]
        moves = Move.search(domain, order='date, id')
        dates = {}
        for move in moves:
            pid = move.product_id.id
            if pid in dates:
                continue
            move_date = move.date or move.date_deadline
            if move_date:
                dates[pid] = fields.Datetime.to_string(move_date)
        return dates

    @api.model
    def _bista_component_status(self, qty_required, free_qty, virtual_qty, uom):
        if float_is_zero(qty_required, precision_rounding=uom.rounding):
            return 'available'
        if float_compare(free_qty, qty_required, precision_rounding=uom.rounding) >= 0:
            return 'available'
        if float_compare(virtual_qty, qty_required, precision_rounding=uom.rounding) >= 0:
            return 'partial'
        if float_compare(free_qty, 0, precision_rounding=uom.rounding) > 0:
            return 'partial'
        return 'not_available'

    def _bista_build_summary(self, components, bom_kind):
        self.ensure_one()
        if not components:
            return {
                'status': 'short',
                'badge_label': _('Short'),
                'tooltip': _('No components defined on the bill of materials.'),
                'buildable_qty': 0.0,
                'limiting_component': False,
            }

        line_uom = self.product_uom_id
        line_qty = self.product_uom_qty
        buildable = line_qty
        limiting = False
        limiting_date = False

        tracked_components = [c for c in components if not c.get('is_untracked')]

        if bom_kind == 'kit' and line_qty:
            ratios = []
            for comp in tracked_components:
                product = self.env['product.product'].browse(comp['product_id'])
                req = comp['qty_required']
                per_kit = req / line_qty
                if float_is_zero(per_kit, precision_rounding=product.uom_id.rounding):
                    continue
                buildable_from_comp = comp['qty_free'] / per_kit
                ratios.append((buildable_from_comp, comp))
            if ratios:
                buildable = min(r[0] for r in ratios)
                buildable = math.floor(buildable + 1e-9)
                buildable = min(buildable, line_qty)
                limiting = min(ratios, key=lambda r: r[0])[1]
            else:
                buildable = line_qty

        all_available = all(c['status'] == 'available' for c in components)
        if all_available:
            tooltip = _('All components are available for %(qty)s %(uom)s.', qty=line_qty, uom=line_uom.display_name)
            if bom_kind == 'kit':
                tooltip = _('All components available. Can build %(buildable)s %(uom)s.', buildable=buildable, uom=line_uom.display_name)
            return {
                'status': 'in_stock',
                'badge_label': _('In stock'),
                'tooltip': tooltip,
                'buildable_qty': buildable,
                'limiting_component': False,
            }

        if not limiting:
            shortage_pool = tracked_components or components
            limiting = min(
                shortage_pool,
                key=lambda c: (c['status'] != 'available', c['qty_free'] - c['qty_required']),
            )
        limiting_date = limiting.get('expected_date')
        tooltip = _('Short: %(component)s', component=limiting['name'])
        if limiting_date:
            tooltip = _('Short: %(component)s (expected %(date)s)', component=limiting['name'], date=limiting_date)
        if bom_kind == 'kit':
            tooltip += _(' - buildable: %(qty)s', qty=buildable)

        return {
            'status': 'short',
            'badge_label': _('Short'),
            'tooltip': tooltip,
            'buildable_qty': buildable,
            'limiting_component': limiting['name'],
            'limiting_expected_date': limiting_date,
        }

    def _bista_bom_overview_action(self, bom, qty_in_bom_uom, warehouse):
        self.ensure_one()
        return {
            'type': 'ir.actions.client',
            'tag': 'mrp_bom_report',
            'name': _('BoM Overview'),
            'context': {
                'active_id': bom.id,
                'active_model': 'mrp.bom',
                'active_product_id': self.product_id.id,
                'mode': 'forecast',
                'warehouse_id': warehouse.id,
                'default_bom_qty': qty_in_bom_uom,
            },
        }
