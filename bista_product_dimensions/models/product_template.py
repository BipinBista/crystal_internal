# -*- coding: utf-8 -*-
from odoo import _, api, fields, models

DIMENSION_UNIT_NAME = 'in'


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    bista_length = fields.Float(
        string='Length', digits=(16, 2), help='Length in inches.',
        compute='_compute_bista_length', inverse='_set_bista_length', store=True,
    )
    bista_width = fields.Float(
        string='Width', digits=(16, 2), help='Width in inches.',
        compute='_compute_bista_width', inverse='_set_bista_width', store=True,
    )
    bista_height = fields.Float(
        string='Height', digits=(16, 2), help='Height in inches.',
        compute='_compute_bista_height', inverse='_set_bista_height', store=True,
    )
    bista_has_dimensions = fields.Boolean(
        string='Has Dimensions',
        compute='_compute_bista_has_dimensions',
        store=True,
        help='True when every variant has length, width and height set.',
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

    @api.depends('product_variant_ids.bista_length')
    def _compute_bista_length(self):
        self._compute_template_field_from_variant_field('bista_length')

    def _set_bista_length(self):
        self._set_product_variant_field('bista_length')

    @api.depends('product_variant_ids.bista_width')
    def _compute_bista_width(self):
        self._compute_template_field_from_variant_field('bista_width')

    def _set_bista_width(self):
        self._set_product_variant_field('bista_width')

    @api.depends('product_variant_ids.bista_height')
    def _compute_bista_height(self):
        self._compute_template_field_from_variant_field('bista_height')

    def _set_bista_height(self):
        self._set_product_variant_field('bista_height')

    @api.depends('product_variant_ids.bista_has_dimensions')
    def _compute_bista_has_dimensions(self):
        for template in self:
            variants = template.product_variant_ids
            template.bista_has_dimensions = bool(variants) and all(variants.mapped('bista_has_dimensions'))

    def _compute_bista_dimension_uom_name(self):
        self.bista_dimension_uom_name = self._bista_dimension_uom_name()

    def _get_related_fields_variant_template(self):
        return super()._get_related_fields_variant_template() + [
            'bista_length', 'bista_width', 'bista_height',
        ]

    @api.model
    def _bista_dimension_uom_name(self):
        return DIMENSION_UNIT_NAME

    @api.model
    def _bista_inch_to_package_unit(self):
        """Factor turning inches into the length unit of stock.package.type sizes.

        Package types are expressed in millimeters, or in feet when the standard
        ``product.volume_in_cubic_feet`` parameter is enabled.
        """
        inch = self.env.ref('uom.product_uom_inch')
        unit = self._get_length_uom_id_from_ir_config_parameter()
        return inch._compute_quantity(1.0, unit, round=False)

    @api.model
    def get_import_templates(self):
        templates = super().get_import_templates()
        templates.append({
            'label': _('Import Template for Products with Dimensions'),
            'template': '/bista_product_dimensions/static/xls/product_dimensions.xlsx',
        })
        return templates
