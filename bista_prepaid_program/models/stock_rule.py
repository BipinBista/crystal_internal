# -*- coding: utf-8 -*-
from odoo import models


class StockRule(models.Model):
    _inherit = 'stock.rule'

    def _program_release_from_values(self, values):
        orders = self.env['sale.order']
        if values.get('sale_line_id'):
            orders |= self.env['sale.order.line'].browse(values['sale_line_id']).order_id
        move_dest = values.get('move_dest_ids')
        if move_dest:
            orders |= move_dest.sale_line_id.order_id
        references = values.get('reference_ids')
        if references:
            orders |= references.sudo().sale_ids
        return orders.filtered(lambda o: o.program_type == 'release' and o.program_id)[:1]

    def _prepare_mo_vals(self, product_id, product_qty, product_uom, location_dest_id, name, origin,
                         company_id, values, bom):
        vals = super()._prepare_mo_vals(product_id, product_qty, product_uom, location_dest_id, name,
                                        origin, company_id, values, bom)
        release = self._program_release_from_values(values)
        program = release.program_id
        if release and program.program_location_id and product_id == program.program_product_id:
            # Components come only from this program's held location.
            vals['location_src_id'] = program.program_location_id.id
            vals['release_id'] = release.id
        return vals
