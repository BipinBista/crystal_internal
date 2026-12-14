# -*- coding: utf-8 -*-
from odoo import fields, models


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    program_id = fields.Many2one(
        'sale.order', string='Prepaid Program', index='btree_not_null', copy=False,
        domain="[('program_type', '=', 'program')]",
        help="Receipts of this purchase go straight to the program's held location.")

    def _program_held_location(self):
        self.ensure_one()
        if self.program_id.program_location_id and self.picking_type_id.code == 'incoming':
            return self.program_id.program_location_id
        return False

    def _get_destination_location(self):
        held = self._program_held_location()
        return held.id if held else super()._get_destination_location()

    def _get_final_location_record(self):
        held = self._program_held_location()
        return held or super()._get_final_location_record()

    def _prepare_picking(self):
        vals = super()._prepare_picking()
        if self.program_id:
            vals['program_id'] = self.program_id.id
        return vals
