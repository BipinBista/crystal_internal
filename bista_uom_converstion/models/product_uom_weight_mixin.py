# -*- coding: utf-8 -*-
"""kg ↔ lb conversion from Odoo global weight setting (Settings / product.weight_in_lbs)."""

from odoo import api, models


class ProductUomWeightMixin(models.AbstractModel):
    _name = 'bista.product.uom.weight.mixin'
    _description = 'Global kg / lb weight conversion on stockable products'

    @api.model
    def _bista_kg_uom(self):
        return self.env.ref('uom.product_uom_kgm', raise_if_not_found=False)

    @api.model
    def _bista_lb_uom(self):
        return self.env.ref('uom.product_uom_lb', raise_if_not_found=False)

    def _bista_weight_storage_uom(self):
        return self.env['product.template']._get_weight_uom_id_from_ir_config_parameter()

    def _bista_alternate_weight_uom(self):
        self.ensure_one()
        storage = self._bista_weight_storage_uom()
        kg, lb = self._bista_kg_uom(), self._bista_lb_uom()
        if not storage or not kg or not lb:
            return self.env['uom.uom']
        if storage.id == kg.id:
            return lb
        if storage.id == lb.id:
            return kg
        return self.env['uom.uom']

    def _bista_show_weight_conversion(self):
        """Stockable goods with kg/lb global weight configuration."""
        self.ensure_one()
        is_storable = getattr(self, 'is_storable', False)
        if self._name == 'product.product' and not is_storable and self.product_tmpl_id:
            is_storable = self.product_tmpl_id.is_storable
        if not is_storable:
            return False
        storage = self._bista_weight_storage_uom()
        alt = self._bista_alternate_weight_uom()
        return bool(storage and alt)

    def _compute_bista_show_weight_conversion(self):
        for record in self:
            record.bista_show_weight_conversion = record._bista_show_weight_conversion()

    def _compute_bista_uom_weight_alt_label(self):
        for record in self:
            if not record._bista_show_weight_conversion():
                record.bista_uom_weight_alt_label = False
                continue
            alt = record._bista_alternate_weight_uom()
            record.bista_uom_weight_alt_label = alt.name or alt.display_name if alt else False

    def _compute_bista_uom_weight_converted(self):
        for record in self:
            if not record._bista_show_weight_conversion():
                record.bista_uom_weight_converted = 0.0
                continue
            storage = record._bista_weight_storage_uom()
            alt = record._bista_alternate_weight_uom()
            if not storage or not alt:
                record.bista_uom_weight_converted = 0.0
                continue
            record.bista_uom_weight_converted = storage._compute_quantity(
                record.weight or 0.0,
                alt,
                round=False,
            )