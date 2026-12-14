# -*- coding: utf-8 -*-
from odoo import fields, models


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    program_id = fields.Many2one(
        'sale.order', string='Prepaid Program', index='btree_not_null', copy=False, readonly=True)
    release_client_po = fields.Char(
        related='sale_id.client_order_ref', string='Client PO')
    release_program_id = fields.Many2one(
        related='sale_id.program_id', string='Release of Program')
