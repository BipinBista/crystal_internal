# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError


class StockLocation(models.Model):
    _inherit = 'stock.location'

    program_order_id = fields.Many2one(
        'sale.order', string='Prepaid Program', index='btree_not_null', copy=False,
        readonly=True,
        help="Program whose components are held in this location. Only that "
             "program's releases may consume from it.")
    is_program_held_root = fields.Boolean(
        string='Program Held Root', copy=False, readonly=True,
        help="Parent location of all program held locations of a warehouse.")

    @api.ondelete(at_uninstall=False)
    def _unlink_except_program(self):
        if any(loc.program_order_id for loc in self):
            raise UserError(_("A program held location cannot be deleted. Close the program instead."))
