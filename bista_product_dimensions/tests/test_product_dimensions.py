# -*- coding: utf-8 -*-
from psycopg2 import IntegrityError

from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.tools import mute_logger


@tagged('post_install', '-at_install')
class TestProductDimensions(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Template = cls.env['product.template']
        cls.template = cls.Template.create({'name': 'Crystal Award', 'type': 'consu'})
        cls.attribute = cls.env['product.attribute'].create({
            'name': 'Size',
            'create_variant': 'always',
            'value_ids': [(0, 0, {'name': 'S'}), (0, 0, {'name': 'L'})],
        })
        cls.multi_template = cls.Template.create({
            'name': 'Trophy',
            'type': 'consu',
            'attribute_line_ids': [(0, 0, {
                'attribute_id': cls.attribute.id,
                'value_ids': [(6, 0, cls.attribute.value_ids.ids)],
            })],
        })

    # ------------------------------------------------------------------
    # Mirroring between template and variant
    # ------------------------------------------------------------------
    def test_template_value_reaches_single_variant(self):
        self.template.write({'bista_length': 8.0, 'bista_width': 6.25, 'bista_height': 3.5})
        variant = self.template.product_variant_id
        self.assertEqual((variant.bista_length, variant.bista_width, variant.bista_height),
                         (8.0, 6.25, 3.5))

    def test_variant_value_reaches_template(self):
        variant = self.template.product_variant_id
        variant.write({'bista_length': 4.0, 'bista_width': 3.0, 'bista_height': 2.0})
        self.assertEqual((self.template.bista_length, self.template.bista_width,
                          self.template.bista_height), (4.0, 3.0, 2.0))

    def test_create_with_dimensions(self):
        template = self.Template.create({
            'name': 'Created With Dimensions', 'type': 'consu',
            'bista_length': 10.0, 'bista_width': 5.0, 'bista_height': 2.0,
        })
        variant = template.product_variant_id
        self.assertEqual((variant.bista_length, variant.bista_width, variant.bista_height),
                         (10.0, 5.0, 2.0))
        self.assertTrue(template.bista_has_dimensions)

    def test_multi_variant_dimensions_are_per_variant(self):
        small, large = self.multi_template.product_variant_ids
        small.write({'bista_length': 4.0, 'bista_width': 4.0, 'bista_height': 4.0})
        large.write({'bista_length': 9.0, 'bista_width': 9.0, 'bista_height': 9.0})
        self.assertEqual(small.bista_length, 4.0)
        self.assertEqual(large.bista_length, 9.0)
        # the template shows no single value when variants differ
        self.assertEqual(self.multi_template.bista_length, 0.0)
        self.assertTrue(self.multi_template.bista_has_dimensions)

    def test_multi_variant_template_missing_if_any_variant_missing(self):
        small, large = self.multi_template.product_variant_ids
        small.write({'bista_length': 4.0, 'bista_width': 4.0, 'bista_height': 4.0})
        self.assertFalse(self.multi_template.bista_has_dimensions)
        large.write({'bista_length': 9.0, 'bista_width': 9.0, 'bista_height': 9.0})
        self.assertTrue(self.multi_template.bista_has_dimensions)

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------
    def test_negative_values_rejected(self):
        for fname in ('bista_length', 'bista_width', 'bista_height'):
            with self.subTest(field=fname), mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError):
                with self.env.cr.savepoint():
                    self.template.product_variant_id.write({fname: -1.0})
                    self.template.product_variant_id.flush_recordset()

    def test_dimensions_are_optional(self):
        self.assertEqual(self.template.bista_length, 0.0)
        self.assertFalse(self.template.bista_has_dimensions)
        self.assertFalse(self.template.product_variant_id.bista_has_dimensions)
        self.assertIsNone(self.template.product_variant_id._bista_get_dimensions())

    def test_has_dimensions_needs_all_three(self):
        variant = self.template.product_variant_id
        variant.write({'bista_length': 5.0, 'bista_width': 5.0})
        self.assertFalse(variant.bista_has_dimensions)
        variant.bista_height = 5.0
        self.assertTrue(variant.bista_has_dimensions)
        self.assertEqual(variant._bista_get_dimensions(), (5.0, 5.0, 5.0))
        variant.bista_width = 0.0
        self.assertFalse(variant.bista_has_dimensions)

    def test_two_decimal_precision(self):
        variant = self.template.product_variant_id
        variant.bista_length = 1.239
        self.assertEqual(variant.bista_length, 1.24)

    # ------------------------------------------------------------------
    # Standard fields are untouched
    # ------------------------------------------------------------------
    def test_volume_and_weight_untouched(self):
        self.template.write({'volume': 0.5, 'weight': 3.0})
        self.template.write({'bista_length': 20.0, 'bista_width': 20.0, 'bista_height': 20.0})
        self.assertEqual(self.template.volume, 0.5)
        self.assertEqual(self.template.weight, 3.0)

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------
    def test_missing_dimensions_filter(self):
        complete = self.Template.create({
            'name': 'Complete', 'type': 'consu',
            'bista_length': 1.0, 'bista_width': 1.0, 'bista_height': 1.0,
        })
        domain = [('type', '=', 'consu'), ('bista_has_dimensions', '=', False)]
        missing = self.Template.search(domain)
        self.assertIn(self.template, missing)
        self.assertNotIn(complete, missing)
        variants = self.env['product.product'].search(domain)
        self.assertIn(self.template.product_variant_id, variants)
        self.assertNotIn(complete.product_variant_id, variants)

    def test_search_by_dimension_value(self):
        self.template.write({'bista_length': 12.5, 'bista_width': 1.0, 'bista_height': 1.0})
        found = self.Template.search([('bista_length', '=', 12.5)])
        self.assertIn(self.template, found)

    # ------------------------------------------------------------------
    # Units
    # ------------------------------------------------------------------
    def test_unit_label(self):
        self.assertEqual(self.template.bista_dimension_uom_name, 'in')
        self.assertEqual(self.template.product_variant_id.bista_dimension_uom_name, 'in')

    def test_inch_to_package_unit_millimeters(self):
        self.env['ir.config_parameter'].sudo().set_param('product.volume_in_cubic_feet', '0')
        self.assertAlmostEqual(self.Template._bista_inch_to_package_unit(), 25.4, places=6)

    def test_inch_to_package_unit_feet(self):
        self.env['ir.config_parameter'].sudo().set_param('product.volume_in_cubic_feet', '1')
        self.assertAlmostEqual(self.Template._bista_inch_to_package_unit(), 1.0 / 12.0, places=6)

    # ------------------------------------------------------------------
    # Import
    # ------------------------------------------------------------------
    def test_import_template_registered(self):
        templates = self.Template.get_import_templates()
        paths = [tmpl['template'] for tmpl in templates]
        self.assertIn('/bista_product_dimensions/static/xls/product_dimensions.xlsx', paths)
        self.assertIn('/product/static/xls/product_product.xls', paths)

    def test_import_columns_load_dimensions(self):
        result = self.Template.load(
            ['name', 'type', 'bista_length', 'bista_width', 'bista_height'],
            [['Imported Award', 'consu', '8.5', '6', '3.25']],
        )
        self.assertFalse(result['messages'], result['messages'])
        imported = self.Template.browse(result['ids'])
        self.assertEqual((imported.bista_length, imported.bista_width, imported.bista_height),
                         (8.5, 6.0, 3.25))
        variant = imported.product_variant_id
        self.assertEqual((variant.bista_length, variant.bista_width, variant.bista_height),
                         (8.5, 6.0, 3.25))

    def test_import_fields_are_importable(self):
        fields_info = self.Template.fields_get(['bista_length', 'bista_width', 'bista_height'])
        for fname, info in fields_info.items():
            self.assertFalse(info.get('readonly'), fname)

    # ------------------------------------------------------------------
    # Views
    # ------------------------------------------------------------------
    def _view_fields(self, model, view_type):
        arch = self.env[model].get_view(view_type=view_type)['arch']
        return arch

    def test_template_form_shows_dimensions(self):
        arch = self._view_fields('product.template', 'form')
        for fname in ('bista_length', 'bista_width', 'bista_height'):
            self.assertIn('name="%s"' % fname, arch)

    def test_variant_form_shows_dimensions(self):
        arch = self._view_fields('product.product', 'form')
        for fname in ('bista_length', 'bista_width', 'bista_height'):
            self.assertIn('name="%s"' % fname, arch)

    def test_easy_edit_view_shows_dimensions(self):
        view = self.env.ref('product.product_variant_easy_edit_view')
        arch = self.env['product.product'].get_view(view.id, 'form')['arch']
        for fname in ('bista_length', 'bista_width', 'bista_height'):
            self.assertIn('name="%s"' % fname, arch)

    def test_lists_have_optional_hidden_columns(self):
        for model in ('product.template', 'product.product'):
            arch = self.env[model].get_view(view_type='list')['arch']
            for fname in ('bista_length', 'bista_width', 'bista_height'):
                self.assertIn('name="%s"' % fname, arch, model)
                self.assertRegex(arch, r'name="%s"[^>]*optional="hide"' % fname)

    def test_search_views_have_missing_filter(self):
        for model in ('product.template', 'product.product'):
            arch = self.env[model].get_view(view_type='search')['arch']
            self.assertIn('bista_missing_dimensions', arch, model)
