# -*- coding: utf-8 -*-
from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'prepaid_program')
class TestPrepaidProgram(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.warehouse = env['stock.warehouse'].search([('company_id', '=', env.company.id)], limit=1)
        cls.stock_location = cls.warehouse.lot_stock_id
        # Release orders need the MTO + Manufacture routes.
        mto_route = env.ref('stock.route_warehouse0_mto').with_context(active_test=False)
        mto_route.active = True
        mto_route.rule_ids.active = True

        cls.customer = env['res.partner'].create({'name': 'Program Customer'})
        cls.other_customer = env['res.partner'].create({'name': 'Other Customer'})
        cls.vendor = env['res.partner'].create({'name': 'Blank Vendor'})

        cls.blank = env['product.product'].create({
            'name': 'Crystal Blank',
            'type': 'consu',
            'is_storable': True,
            'standard_price': 20.0,
            'seller_ids': [Command.create({'partner_id': cls.vendor.id, 'price': 20.0})],
        })
        cls.award = env['product.product'].create({
            'name': 'Engraved Crystal Award',
            'type': 'consu',
            'is_storable': True,
            'list_price': 50.0,
            'invoice_policy': 'delivery',
        })
        cls.bom = env['mrp.bom'].create({
            'product_tmpl_id': cls.award.product_tmpl_id.id,
            'product_qty': 1.0,
            'type': 'normal',
            'bom_line_ids': [Command.create({'product_id': cls.blank.id, 'product_qty': 1.0})],
        })
        cls.salesman = env['res.users'].create({
            'name': 'Program Salesman',
            'login': 'program_salesman',
            'group_ids': [Command.set([env.ref('sales_team.group_sale_salesman_all_leads').id,
                                       env.ref('stock.group_stock_user').id,
                                       env.ref('mrp.group_mrp_user').id])],
        })

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    def _set_stock(self, product, qty):
        self.env['stock.quant']._update_available_quantity(product, self.stock_location, qty)

    def _create_program(self, qty=100, partner=None):
        return self.env['sale.order'].create({
            'partner_id': (partner or self.customer).id,
            'program_type': 'program',
            'warehouse_id': self.warehouse.id,
            'order_line': [Command.create({'product_id': self.award.id, 'product_uom_qty': qty,
                                           'price_unit': 50.0})],
        })

    def _receive(self, purchase):
        purchase.button_confirm()
        for picking in purchase.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel')):
            for move in picking.move_ids:
                move.quantity = move.product_uom_qty
            picking.move_ids.picked = True
            picking.button_validate()

    def _create_release(self, program, qty, engraving='Name A'):
        action = program.action_program_new_release()
        release = self.env['sale.order'].with_context(action['context']).create({})
        line = release.order_line.filtered(lambda l: l.product_id == self.award)
        line.write({'product_uom_qty': qty, 'engraving_text': engraving})
        return release

    def _active_program(self, qty=100):
        program = self._create_program(qty)
        program.action_confirm()
        self._receive(program.program_purchase_ids)
        self.assertEqual(program.program_state, 'active')
        return program

    def _produce(self, production):
        production.action_assign()
        mo_form = Form(production)
        mo_form.qty_producing = production.product_qty
        production = mo_form.save()
        production.move_raw_ids.picked = True
        production.button_mark_done()

    # ------------------------------------------------------------------
    # tests
    # ------------------------------------------------------------------
    def test_01_program_confirm_no_stock_creates_rfq_into_held_location(self):
        program = self._create_program()
        self.assertTrue(program.require_payment)
        self.assertEqual(program.prepayment_percent, 1.0)
        program.action_confirm()
        self.assertTrue(program.program_location_id)
        self.assertEqual(program.program_location_id.program_order_id, program)
        self.assertEqual(program.program_state, 'awaiting_components')
        purchase = program.program_purchase_ids
        self.assertEqual(len(purchase), 1)
        self.assertEqual(purchase.order_line.product_qty, 100)
        self.assertTrue(program.invoice_ids, "Upfront invoice must be created")
        self.assertEqual(program.invoice_ids.amount_untaxed, 5000.0)
        # No MO / delivery for the program line itself.
        self.assertFalse(program.picking_ids)
        self._receive(purchase)
        self.assertEqual(program.held_qty, 100)
        self.assertEqual(program.program_state, 'active')

    def test_02_free_stock_moved_first_then_shortfall_purchased(self):
        self._set_stock(self.blank, 30)
        program = self._create_program()
        program.action_confirm()
        self.assertEqual(program.held_qty, 30)
        self.assertEqual(program.program_purchase_ids.order_line.product_qty, 70)
        self.assertEqual(self.blank.with_context(location=self.stock_location.id).qty_available, 0)

    def test_03_unpaid_program_needs_manager(self):
        program = self._create_program().with_user(self.salesman)
        with self.assertRaises(UserError):
            program.action_confirm()

    def test_04_release_creates_mo_from_held_location_and_waits_for_proof(self):
        program = self._active_program()
        release = self._create_release(program, 2, 'Jane Doe - 2026')
        line = release.order_line.filtered(lambda l: l.product_id == self.award)
        self.assertEqual(line.price_unit, 0.0)
        release.client_order_ref = 'CPO-1'
        release.action_confirm()
        self.assertEqual(program.remaining_qty, 98)
        self.assertEqual(program.prepaid_balance, 98 * 50.0)
        production = release.release_production_ids
        self.assertEqual(len(production), 1)
        self.assertEqual(production.location_src_id, program.program_location_id)
        self.assertEqual(production.product_qty, 2)
        self.assertIn('Jane Doe', production.engraving_text)
        self.assertEqual(release.proof_state, 'pending')
        self.assertTrue(release.tasks_ids, "A proof task must be created")
        with self.assertRaises(UserError):
            production.button_mark_done()
        # Approve through the task stage.
        approved_stage = self.env.ref('bista_prepaid_program.task_stage_proof_approved')
        release.tasks_ids.stage_id = approved_stage
        self.assertEqual(release.proof_state, 'approved')
        self._produce(production)
        self.assertEqual(production.state, 'done')
        self.assertEqual(program.produced_qty, 2)
        self.assertEqual(program.held_qty, 98)
        delivery = release.picking_ids.filtered(lambda p: p.picking_type_code == 'outgoing')
        self.assertTrue(delivery)
        self.assertEqual(program.program_state, 'active')

    def test_05_release_above_remaining_is_blocked(self):
        program = self._active_program(10)
        release = self._create_release(program, 11)
        with self.assertRaises(UserError):
            release.with_user(self.salesman).action_confirm()

    def test_06_program_blanks_not_used_by_other_program_or_normal_order(self):
        program = self._active_program(5)
        other = self._create_program(5, partner=self.other_customer)
        other.action_confirm()
        # The other program could not take program 1's held blanks.
        self.assertEqual(other.held_qty, 0)
        self.assertEqual(other.program_purchase_ids.order_line.product_qty, 5)
        # A normal order for the blank does not reserve held stock.
        normal = self.env['sale.order'].create({
            'partner_id': self.other_customer.id,
            'order_line': [Command.create({'product_id': self.blank.id, 'product_uom_qty': 3})],
        })
        normal.action_confirm()
        self.assertEqual(normal.picking_ids.move_ids.quantity, 0)
        self.assertEqual(program.held_qty, 5)

    def test_07_cancel_release_restores_balance(self):
        program = self._active_program(10)
        release = self._create_release(program, 4)
        release.action_confirm()
        self.assertEqual(program.remaining_qty, 6)
        release._action_cancel()
        self.assertEqual(program.remaining_qty, 10)
        self.assertEqual(release.release_production_ids.state, 'cancel')

    def test_08_close_with_credit(self):
        program = self._active_program(10)
        program.invoice_ids.action_post()
        release = self._create_release(program, 4)
        release.action_confirm()
        release._release_set_proof_approved()
        self._produce(release.release_production_ids)
        wizard = self.env['program.close.wizard'].with_context(default_program_id=program.id).create({
            'leftover_action': 'return_credit',
            'credit_qty': 6,
            'reason': 'Client agreed to early close',
        })
        wizard.action_close()
        self.assertEqual(program.program_state, 'closed')
        self.assertEqual(program.held_qty, 0)
        self.assertEqual(self.blank.with_context(location=self.stock_location.id).qty_available, 6)
        refund = program.invoice_ids.filtered(lambda m: m.move_type == 'out_refund')
        self.assertEqual(refund.amount_untaxed, 300.0)
        self.assertFalse(program.program_location_id.active)
        with self.assertRaises(UserError):
            self._create_release(program, 1).action_confirm()

    def test_09_perpetual_valuation_cogs_follows_releases_only(self):
        """Upfront invoice and close credit note post no COGS; release invoices post
        COGS for the delivered quantity only."""
        self.env.company.write({'inventory_valuation': 'real_time', 'cost_method': 'average'})
        categ = self.env['product.category'].create({
            'name': 'Program perpetual', 'property_valuation': 'real_time', 'property_cost_method': 'average'})
        (self.blank | self.award).categ_id = categ
        self.award.standard_price = 20.0
        program = self._create_program(10)
        program.order_line.tax_ids = [Command.clear()]
        program.action_confirm()
        upfront = program.invoice_ids
        upfront.action_post()
        self.assertFalse(upfront.line_ids.filtered(lambda l: l.display_type == 'cogs'),
                         "The upfront program invoice must not post cost of goods sold")
        self._receive(program.program_purchase_ids)

        release = self._create_release(program, 4)
        release.order_line.tax_ids = [Command.clear()]
        release.action_confirm()
        release._release_set_proof_approved()
        self._produce(release.release_production_ids)
        delivery = release.picking_ids.filtered(lambda p: p.picking_type_code == 'outgoing')
        delivery.move_ids.quantity = 4
        delivery.move_ids.picked = True
        delivery.button_validate()
        release_invoice = release._create_invoices()
        release_invoice.action_post()
        cogs = release_invoice.line_ids.filtered(lambda l: l.display_type == 'cogs')
        self.assertAlmostEqual(sum(cogs.mapped('debit')), 80.0)

        self.env['program.close.wizard'].with_context(default_program_id=program.id).create({
            'leftover_action': 'return_credit', 'credit_qty': 6, 'reason': 'test',
        }).action_close()
        refund = program.invoice_ids.filtered(lambda m: m.move_type == 'out_refund')
        refund.action_post()
        self.assertEqual(refund.amount_untaxed, 300.0)
        self.assertFalse(refund.line_ids.filtered(lambda l: l.display_type == 'cogs'),
                         "The close-out credit note must not reverse cost of goods sold")
