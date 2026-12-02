# -*- coding: utf-8 -*-
from odoo import Command
from odoo.tests import tagged

from odoo.addons.base.tests.common import BaseCommon


@tagged('post_install', '-at_install')
class TestSaleOrderComponentAvailability(BaseCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env['res.partner'].create({'name': 'Crystal Sensations'})
        cls.warehouse = cls.env.ref('stock.warehouse0')
        cls.warehouse_b = cls.env['stock.warehouse'].create({
            'name': 'Secondary WH',
            'code': 'SWH',
            'company_id': cls.env.company.id,
        })
        cls.uom_unit = cls.env.ref('uom.product_uom_unit')
        cls.uom_dozen = cls.env.ref('uom.product_uom_dozen')
        cls.manu_route = cls.env.ref('mrp.route_warehouse0_manufacture')

    def _storable(self, name, **kwargs):
        return self.env['product.product'].create({
            'name': name,
            'is_storable': True,
            'type': 'consu',
            **kwargs,
        })

    def _sale_line(self, product, qty=1.0, uom=None, warehouse=None):
        order = self.env['sale.order'].create({
            'partner_id': self.partner.id,
            'warehouse_id': (warehouse or self.warehouse).id,
        })
        return self.env['sale.order.line'].create({
            'order_id': order.id,
            'product_id': product.id,
            'product_uom_qty': qty,
            'product_uom_id': (uom or product.uom_id).id,
        })

    def _set_stock(self, product, warehouse, qty):
        self.env['stock.quant'].with_context(inventory_mode=True).create({
            'product_id': product.id,
            'location_id': warehouse.lot_stock_id.id,
            'inventory_quantity': qty,
        }).action_apply_inventory()

    def test_kit_in_stock(self):
        comp_a = self._storable('Comp A')
        comp_b = self._storable('Comp B')
        kit = self._storable('Crystal Kit')
        self.env['mrp.bom'].create({
            'product_tmpl_id': kit.product_tmpl_id.id,
            'product_qty': 1.0,
            'type': 'phantom',
            'bom_line_ids': [
                Command.create({'product_id': comp_a.id, 'product_qty': 2}),
                Command.create({'product_id': comp_b.id, 'product_qty': 1}),
            ],
        })
        self._set_stock(comp_a, self.warehouse, 20)
        self._set_stock(comp_b, self.warehouse, 10)
        line = self._sale_line(kit, qty=5)
        data = line.get_bista_component_availability_data()
        self.assertTrue(data['visible'])
        self.assertEqual(data['summary']['status'], 'in_stock')
        self.assertEqual(line.bista_component_status, 'in_stock')
        self.assertEqual(data['summary']['buildable_qty'], 5.0)

    def test_kit_short_limiting_component(self):
        comp_a = self._storable('Comp A short')
        comp_b = self._storable('Comp B ok')
        kit = self._storable('Kit Short')
        self.env['mrp.bom'].create({
            'product_tmpl_id': kit.product_tmpl_id.id,
            'product_qty': 1.0,
            'type': 'phantom',
            'bom_line_ids': [
                Command.create({'product_id': comp_a.id, 'product_qty': 2}),
                Command.create({'product_id': comp_b.id, 'product_qty': 1}),
            ],
        })
        self._set_stock(comp_a, self.warehouse, 3)
        self._set_stock(comp_b, self.warehouse, 100)
        line = self._sale_line(kit, qty=5)
        data = line.get_bista_component_availability_data()
        self.assertEqual(data['summary']['status'], 'short')
        self.assertIn('Comp A short', data['summary']['tooltip'])
        self.assertEqual(data['summary']['buildable_qty'], 1.0)

    def test_manufactured_product_normal_bom(self):
        comp = self._storable('Mfg Comp')
        finished = self._storable('Mfg Product', route_ids=[Command.link(self.manu_route.id)])
        self.env['mrp.bom'].create({
            'product_tmpl_id': finished.product_tmpl_id.id,
            'product_qty': 1.0,
            'type': 'normal',
            'picking_type_id': self.warehouse.manu_type_id.id,
            'bom_line_ids': [Command.create({'product_id': comp.id, 'product_qty': 3})],
        })
        self._set_stock(comp, self.warehouse, 30)
        line = self._sale_line(finished, qty=2)
        data = line.get_bista_component_availability_data()
        self.assertTrue(data['visible'])
        self.assertEqual(data['summary']['status'], 'in_stock')
        self.assertEqual(len(data['components']), 1)
        self.assertAlmostEqual(data['components'][0]['qty_required'], 6.0)

    def test_variant_specific_bom_line(self):
        attr = self.env['product.attribute'].create({'name': 'Color'})
        val_red = self.env['product.attribute.value'].create({'name': 'Red', 'attribute_id': attr.id})
        val_blue = self.env['product.attribute.value'].create({'name': 'Blue', 'attribute_id': attr.id})
        template = self.env['product.template'].create({
            'name': 'Variant Kit',
            'is_storable': True,
            'attribute_line_ids': [Command.create({
                'attribute_id': attr.id,
                'value_ids': [Command.set([val_red.id, val_blue.id])],
            })],
        })
        red, blue = template.product_variant_ids
        comp_red = self._storable('Red part')
        comp_blue = self._storable('Blue part')
        self.env['mrp.bom'].create({
            'product_tmpl_id': template.id,
            'product_qty': 1.0,
            'type': 'phantom',
            'bom_line_ids': [
                Command.create({
                    'product_id': comp_red.id,
                    'product_qty': 1,
                    'bom_product_template_attribute_value_ids': [Command.link(
                        red.product_template_attribute_value_ids[0].id
                    )],
                }),
                Command.create({
                    'product_id': comp_blue.id,
                    'product_qty': 1,
                    'bom_product_template_attribute_value_ids': [Command.link(
                        blue.product_template_attribute_value_ids[0].id
                    )],
                }),
            ],
        })
        self._set_stock(comp_red, self.warehouse, 5)
        self._set_stock(comp_blue, self.warehouse, 0)
        line_red = self._sale_line(red, qty=1)
        line_blue = self._sale_line(blue, qty=1)
        data_red = line_red.get_bista_component_availability_data()
        data_blue = line_blue.get_bista_component_availability_data()
        self.assertEqual(len(data_red['components']), 1)
        self.assertEqual(data_red['components'][0]['product_id'], comp_red.id)
        self.assertEqual(len(data_blue['components']), 1)
        self.assertEqual(data_blue['components'][0]['product_id'], comp_blue.id)

    def test_uom_conversion_dozen(self):
        comp = self._storable('Unit comp')
        kit = self._storable('Dozen kit', uom_id=self.uom_dozen.id)
        self.env['mrp.bom'].create({
            'product_tmpl_id': kit.product_tmpl_id.id,
            'product_qty': 1.0,
            'product_uom_id': self.uom_dozen.id,
            'type': 'phantom',
            'bom_line_ids': [Command.create({'product_id': comp.id, 'product_qty': 12})],
        })
        self._set_stock(comp, self.warehouse, 24)
        line = self._sale_line(kit, qty=2, uom=self.uom_dozen)
        data = line.get_bista_component_availability_data()
        self.assertAlmostEqual(data['components'][0]['qty_required'], 24.0)

    def test_multilevel_subassembly_and_bom_overview(self):
        leaf = self._storable('Leaf')
        sub = self._storable('Sub asm')
        kit = self._storable('Top kit')
        self.env['mrp.bom'].create({
            'product_tmpl_id': sub.product_tmpl_id.id,
            'product_qty': 1.0,
            'type': 'phantom',
            'bom_line_ids': [Command.create({'product_id': leaf.id, 'product_qty': 2})],
        })
        self.env['mrp.bom'].create({
            'product_tmpl_id': kit.product_tmpl_id.id,
            'product_qty': 1.0,
            'type': 'phantom',
            'bom_line_ids': [Command.create({'product_id': sub.id, 'product_qty': 1})],
        })
        self._set_stock(leaf, self.warehouse, 10)
        line = self._sale_line(kit, qty=2)
        data = line.get_bista_component_availability_data()
        self.assertTrue(data['has_subassembly'])
        self.assertTrue(data['components'][0]['is_subassembly'])
        action = data['bom_overview_action']
        self.assertEqual(action['tag'], 'mrp_bom_report')
        self.assertEqual(action['context']['active_product_id'], kit.id)
        self.assertEqual(action['context']['default_bom_qty'], 2.0)

    def test_warehouse_specific_quantities(self):
        comp = self._storable('WH comp')
        kit = self._storable('WH kit')
        self.env['mrp.bom'].create({
            'product_tmpl_id': kit.product_tmpl_id.id,
            'product_qty': 1.0,
            'type': 'phantom',
            'bom_line_ids': [Command.create({'product_id': comp.id, 'product_qty': 1})],
        })
        self._set_stock(comp, self.warehouse, 0)
        self._set_stock(comp, self.warehouse_b, 50)
        line_a = self._sale_line(kit, qty=3, warehouse=self.warehouse)
        line_b = self._sale_line(kit, qty=3, warehouse=self.warehouse_b)
        self.assertEqual(line_a.get_bista_component_availability_data()['summary']['status'], 'short')
        self.assertEqual(line_b.get_bista_component_availability_data()['summary']['status'], 'in_stock')

    def test_product_without_bom_hidden(self):
        product = self._storable('Plain product')
        line = self._sale_line(product, qty=1)
        data = line.get_bista_component_availability_data()
        self.assertFalse(data['visible'])
        self.assertFalse(line.bista_show_components)

    def test_untracked_consumable_always_available(self):
        bolt = self.env['product.product'].create({
            'name': 'Bolt untracked',
            'type': 'consu',
            'is_storable': False,
        })
        tracked = self._storable('Tracked shelf')
        kit = self._storable('Kit with bolt')
        self.env['mrp.bom'].create({
            'product_tmpl_id': kit.product_tmpl_id.id,
            'product_qty': 1.0,
            'type': 'phantom',
            'bom_line_ids': [
                Command.create({'product_id': bolt.id, 'product_qty': 4}),
                Command.create({'product_id': tracked.id, 'product_qty': 1}),
            ],
        })
        self._set_stock(tracked, self.warehouse, 100)
        line = self._sale_line(kit, qty=5)
        data = line.get_bista_component_availability_data()
        bolt_row = next(c for c in data['components'] if c['product_id'] == bolt.id)
        self.assertTrue(bolt_row['is_untracked'])
        self.assertEqual(bolt_row['status'], 'available')
        self.assertEqual(data['summary']['status'], 'in_stock')

    def test_manufactured_bom_without_route_still_visible(self):
        comp = self._storable('Comp no route')
        finished = self._storable('Finished no route flag')
        self.env['mrp.bom'].create({
            'product_tmpl_id': finished.product_tmpl_id.id,
            'product_qty': 1.0,
            'type': 'normal',
            'picking_type_id': self.warehouse.manu_type_id.id,
            'bom_line_ids': [Command.create({'product_id': comp.id, 'product_qty': 1})],
        })
        self._set_stock(comp, self.warehouse, 10)
        line = self._sale_line(finished, qty=1)
        self.assertTrue(line.bista_show_components)
        data = line.get_bista_component_availability_data()
        self.assertTrue(data['visible'])
        self.assertEqual(data['summary']['status'], 'in_stock')
