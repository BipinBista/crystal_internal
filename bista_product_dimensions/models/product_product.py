# -*- coding: utf-8 -*-
from odoo import api, fields, models

DIMENSION_FIELDS = ('bista_length', 'bista_width', 'bista_height')


class ProductProduct(models.Model):
    _inherit = 'product.product'

    bista_length = fields.Float(string='Length', digits=(16, 2), help='Length in inches.')
    bista_width = fields.Float(string='Width', digits=(16, 2), help='Width in inches.')
    bista_height = fields.Float(string='Height', digits=(16, 2), help='Height in inches.')
    bista_has_dimensions = fields.Boolean(
        string='Has Dimensions',
        compute='_compute_bista_has_dimensions',
        store=True,
        help='True when length, width and height are all set (greater than zero).',
    )
    bista_dimension_uom_name = fields.Char(
        string='Dimension Unit',
        compute='_compute_bista_dimension_uom_name',
    )

    _bista_length_positive = models.Constraint(
        'CHECK(bista_length >= 0)', 'The length cannot be negative.',
    )
    _bista_width_positive = models.Constraint(
        'CHECK(bista_width >= 0)', 'The width cannot be negative.',
    )
    _bista_height_positive = models.Constraint(
        'CHECK(bista_height >= 0)', 'The height cannot be negative.',
    )

    @api.depends('bista_length', 'bista_width', 'bista_height')
    def _compute_bista_has_dimensions(self):
        for product in self:
            product.bista_has_dimensions = all(product[fname] > 0 for fname in DIMENSION_FIELDS)

    def _compute_bista_dimension_uom_name(self):
        self.bista_dimension_uom_name = self.env['product.template']._bista_dimension_uom_name()

    def _bista_get_dimensions(self):
        """Dimensions in inches as a tuple (length, width, height), or None when any is missing."""
        self.ensure_one()
        if not self.bista_has_dimensions:
            return None
        return (self.bista_length, self.bista_width, self.bista_height)
