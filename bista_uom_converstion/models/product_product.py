# -*- coding: utf-8 -*-

from odoo import api, fields, models

from .product_uom_weight_mixin import ProductUomWeightMixin


class ProductProduct(models.Model):
    _name = 'product.product'
    _inherit = ['product.product', 'bista.product.uom.weight.mixin']

    bista_show_weight_conversion = fields.Boolean(
        compute='_compute_bista_show_weight_conversion',
    )
    bista_uom_weight_alt_label = fields.Char(
        string='Converted weight unit',
        compute='_compute_bista_uom_weight_alt_label',
    )
    bista_uom_weight_converted = fields.Float(
        string='Converted weight',
        digits='Stock Weight',
        compute='_compute_bista_uom_weight_converted',
    )

    @api.depends('is_storable', 'product_tmpl_id.is_storable', 'type')
    def _compute_bista_show_weight_conversion(self):
        return ProductUomWeightMixin._compute_bista_show_weight_conversion(self)

    @api.depends('is_storable', 'product_tmpl_id.is_storable')
    def _compute_bista_uom_weight_alt_label(self):
        return ProductUomWeightMixin._compute_bista_uom_weight_alt_label(self)

    @api.depends('weight', 'is_storable', 'product_tmpl_id.is_storable')
    def _compute_bista_uom_weight_converted(self):
        return ProductUomWeightMixin._compute_bista_uom_weight_converted(self)