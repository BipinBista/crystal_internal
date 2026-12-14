# -*- coding: utf-8 -*-
from collections import defaultdict

from odoo import Command, _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare, float_is_zero, str2bool

PROGRAM_GROUP = 'bista_prepaid_program.group_program_manager'

PROGRAM_STATES = [
    ('draft', 'Draft'),
    ('awaiting_components', 'Awaiting Components'),
    ('active', 'Active'),
    ('closed', 'Closed'),
    ('cancel', 'Cancelled'),
]


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    # ------------------------------------------------------------------
    # Common fields
    # ------------------------------------------------------------------
    program_type = fields.Selection(
        [('standard', 'Standard'),
         ('program', 'Prepaid Program'),
         ('release', 'Program Release')],
        string='Order Type', default='standard', required=True, index=True,
        tracking=True, copy=True)
    program_product_id = fields.Many2one(
        'product.product', string='Program Product',
        compute='_compute_program_product', store=True, recursive=True)
    program_line_id = fields.Many2one(
        'sale.order.line', string='Program Line',
        compute='_compute_program_product', store=True, recursive=True)
    program_price_unit = fields.Float(
        string='Program Unit Price', digits='Product Price',
        compute='_compute_program_product', store=True, recursive=True)

    # ------------------------------------------------------------------
    # Program fields
    # ------------------------------------------------------------------
    program_state = fields.Selection(
        PROGRAM_STATES, string='Program Status', default='draft',
        copy=False, tracking=True, index=True)
    release_ids = fields.One2many('sale.order', 'program_id', string='Releases')
    release_count = fields.Integer(compute='_compute_release_count')
    program_location_id = fields.Many2one(
        'stock.location', string='Held Location', copy=False, readonly=True)
    program_purchase_ids = fields.One2many(
        'purchase.order', 'program_id', string='Program Purchases')
    program_purchase_count = fields.Integer(compute='_compute_program_counts')
    program_picking_ids = fields.One2many(
        'stock.picking', 'program_id', string='Program Transfers')
    program_picking_count = fields.Integer(compute='_compute_program_counts')
    allow_partial_release = fields.Boolean(
        string='Allow Releases Before All Components Arrive', copy=False, tracking=True,
        help="Program Manager override: releases can be confirmed while the "
             "program is still awaiting components.")
    client_po_required = fields.Boolean(
        string='Client PO Required on Releases', tracking=True,
        help="Releases of this program cannot be confirmed without the client's PO number.")
    program_expiry_date = fields.Date(string='Program Expiry', tracking=True)
    program_close_note = fields.Text(string='Close Note', copy=False, readonly=True)
    program_credited_qty = fields.Float(
        string='Credited Quantity', digits='Product Unit', copy=False, readonly=True)
    last_release_date = fields.Datetime(
        string='Last Release', compute='_compute_last_release_date', store=True)
    program_paid = fields.Boolean(string='Paid in Full', compute='_compute_program_paid')

    program_qty = fields.Float(string='Program Qty', digits='Product Unit', compute='_compute_program_quantities')
    committed_qty = fields.Float(string='Committed', digits='Product Unit', compute='_compute_program_quantities')
    produced_qty = fields.Float(string='Produced', digits='Product Unit', compute='_compute_program_quantities')
    delivered_qty = fields.Float(string='Delivered', digits='Product Unit', compute='_compute_program_quantities')
    scrapped_qty = fields.Float(
        string='Scrapped Components', digits='Product Unit', compute='_compute_program_quantities')
    remaining_qty = fields.Float(string='Remaining', digits='Product Unit', compute='_compute_program_quantities')
    held_qty = fields.Float(
        string='Held (main component)', digits='Product Unit', compute='_compute_program_quantities')
    value_released = fields.Monetary(string='Value Released', compute='_compute_program_quantities')
    prepaid_balance = fields.Monetary(string='Prepaid Balance', compute='_compute_program_quantities')

    # ------------------------------------------------------------------
    # Release fields
    # ------------------------------------------------------------------
    program_id = fields.Many2one(
        'sale.order', string='Program', index='btree_not_null', tracking=True,
        ondelete='restrict', check_company=True,
        domain="[('program_type', '=', 'program'), ('program_state', 'in', ('active', 'awaiting_components')),"
               " ('partner_id.commercial_partner_id', '=', release_commercial_partner_id)]")
    release_commercial_partner_id = fields.Many2one(
        related='partner_id.commercial_partner_id', string='Release Commercial Partner')
    program_remaining_qty = fields.Float(
        related='program_id.remaining_qty', string='Program Remaining')
    program_state_of_release = fields.Selection(
        related='program_id.program_state', string='Program State')
    proof_state = fields.Selection(
        [('pending', 'Waiting Proof Approval'), ('approved', 'Proof Approved')],
        string='Proof', copy=False, tracking=True, index=True)
    proof_approved_by_id = fields.Many2one('res.users', string='Proof Approved By', copy=False, readonly=True)
    proof_approved_date = fields.Datetime(string='Proof Approved On', copy=False, readonly=True)
    artwork_attachment_ids = fields.Many2many(
        'ir.attachment', 'sale_order_artwork_attachment_rel', 'order_id', 'attachment_id',
        string='Artwork', copy=False)
    release_override_reason = fields.Char(
        string='Override Reason', copy=False, tracking=True,
        help="Required when a Program Manager confirms a release above the "
             "program's remaining quantity.")
    release_production_ids = fields.One2many(
        'mrp.production', 'release_id', string='Release Manufacturing Orders')
    duplicate_client_po_warning = fields.Char(compute='_compute_duplicate_client_po_warning')

    # ------------------------------------------------------------------
    # Computes
    # ------------------------------------------------------------------
    @api.depends('program_type', 'order_line.product_id', 'order_line.price_unit',
                 'order_line.display_type', 'program_id.program_product_id')
    def _compute_program_product(self):
        for order in self:
            product = self.env['product.product']
            line = self.env['sale.order.line']
            price = 0.0
            if order.program_type == 'program':
                line = order.order_line.filtered(
                    lambda l: not l.display_type and not l.is_downpayment and l.product_id.is_storable)[:1]
                product = line.product_id
                price = line.price_unit
            elif order.program_type == 'release':
                product = order.program_id.program_product_id
                price = order.program_id.program_price_unit
            order.program_product_id = product
            order.program_line_id = line
            order.program_price_unit = price

    def _compute_release_count(self):
        for order in self:
            order.release_count = len(order.release_ids)

    def _compute_program_counts(self):
        for order in self:
            order.program_purchase_count = len(order.program_purchase_ids)
            order.program_picking_count = len(order.program_picking_ids)

    @api.depends('release_ids.date_order', 'release_ids.state')
    def _compute_last_release_date(self):
        for order in self:
            dates = order.release_ids.filtered(lambda r: r.state == 'sale').mapped('date_order')
            order.last_release_date = max(dates) if dates else False

    def _compute_program_paid(self):
        for order in self:
            if order.program_type != 'program':
                order.program_paid = False
                continue
            cur = order.currency_id
            paid_online = cur.compare_amounts(order.amount_paid, order.amount_total) >= 0
            invoices = order.invoice_ids.filtered(lambda m: m.state == 'posted' and m.move_type == 'out_invoice')
            paid_invoices = bool(invoices) and all(
                m.payment_state in ('paid', 'in_payment') for m in invoices
            ) and cur.compare_amounts(sum(invoices.mapped('amount_total')), order.amount_total) >= 0
            order.program_paid = paid_online or paid_invoices

    PROGRAM_QTY_FIELDS = [
        'program_qty', 'committed_qty', 'produced_qty', 'delivered_qty', 'scrapped_qty',
        'remaining_qty', 'held_qty', 'value_released', 'prepaid_balance',
    ]

    @api.depends('program_type', 'program_line_id.product_uom_qty', 'program_price_unit',
                 'program_location_id', 'program_credited_qty', 'release_ids.state',
                 'release_ids.order_line.product_uom_qty', 'release_ids.order_line.qty_delivered',
                 'release_ids.release_production_ids.state')
    def _compute_program_quantities(self):
        for order in self:
            vals = order._program_get_quantities() if order.program_type == 'program' else {}
            order.program_qty = vals.get('program_qty', 0.0)
            order.committed_qty = vals.get('committed_qty', 0.0)
            order.produced_qty = vals.get('produced_qty', 0.0)
            order.delivered_qty = vals.get('delivered_qty', 0.0)
            order.scrapped_qty = vals.get('scrapped_qty', 0.0)
            order.remaining_qty = vals.get('remaining_qty', 0.0)
            order.held_qty = vals.get('held_qty', 0.0)
            order.value_released = vals.get('value_released', 0.0)
            order.prepaid_balance = vals.get('prepaid_balance', 0.0)

    @api.depends('client_order_ref', 'program_id')
    def _compute_duplicate_client_po_warning(self):
        for order in self:
            warning = False
            if order.program_type == 'release' and order.program_id and order.client_order_ref:
                dup = order.program_id.release_ids.filtered(
                    lambda r: r.id != order._origin.id and r.state != 'cancel'
                    and (r.client_order_ref or '').strip().lower() == order.client_order_ref.strip().lower())
                if dup:
                    warning = _("Client PO %(po)s is already used on release(s) %(names)s of this program.",
                                po=order.client_order_ref, names=', '.join(dup.mapped('name')))
            order.duplicate_client_po_warning = warning

    @api.depends('company_id', 'program_type')
    def _compute_require_payment(self):
        super()._compute_require_payment()
        for order in self:
            if order.program_type == 'program':
                order.require_payment = True
            elif order.program_type == 'release':
                order.require_payment = False

    @api.depends('require_payment', 'program_type')
    def _compute_prepayment_percent(self):
        super()._compute_prepayment_percent()
        for order in self.filtered(lambda o: o.program_type == 'program'):
            order.prepayment_percent = 1.0

    @api.onchange('program_id')
    def _onchange_program_id(self):
        if self.program_type == 'release' and self.program_id and not self.partner_id:
            self.partner_id = self.program_id.partner_id

    # ------------------------------------------------------------------
    # Program quantity helpers
    # ------------------------------------------------------------------
    def _program_product_qty(self, line, qty):
        return line.product_uom_id._compute_quantity(qty, line.product_id.uom_id)

    def _program_release_lines(self):
        """Release lines of this program that draw on the program product."""
        self.ensure_one()
        return self.release_ids.order_line.filtered(
            lambda l: not l.display_type and l.product_id == self.program_product_id)

    def _program_bom(self):
        self.ensure_one()
        product = self.program_product_id
        if not product:
            return self.env['mrp.bom']
        return self.env['mrp.bom']._bom_find(
            product, company_id=self.company_id.id, bom_type='normal')[product]

    def _program_components(self, finished_qty):
        """Storable BOM components (product -> qty in product UoM) for `finished_qty`
        units of the program product."""
        self.ensure_one()
        result = defaultdict(float)
        bom = self._program_bom()
        if not bom or float_compare(finished_qty, 0.0, precision_digits=6) <= 0:
            return result
        product = self.program_product_id
        bom_qty = product.uom_id._compute_quantity(finished_qty, bom.product_uom_id)
        _boms, lines = bom.explode(product, bom_qty / bom.product_qty)
        for bom_line, line_data in lines:
            component = bom_line.product_id
            if not component.is_storable:
                continue
            result[component] += bom_line.product_uom_id._compute_quantity(line_data['qty'], component.uom_id)
        return result

    def _program_main_component(self):
        """The component used to express held / scrapped quantities (largest per unit)."""
        self.ensure_one()
        per_unit = self._program_components(1.0)
        if not per_unit:
            return self.env['product.product'], 0.0
        product = max(per_unit, key=lambda p: per_unit[p])
        return product, per_unit[product]

    def _program_scrap_moves(self):
        self.ensure_one()
        if not self.program_location_id:
            return self.env['stock.move']
        return self.env['stock.move'].sudo().search([
            ('location_id', '=', self.program_location_id.id),
            ('scrap_id', '!=', False),
            ('state', '=', 'done'),
        ])

    def _program_get_quantities(self):
        self.ensure_one()
        line = self.program_line_id
        price = self.program_price_unit
        program_qty = self._program_product_qty(line, line.product_uom_qty) if line else 0.0
        committed = delivered = 0.0
        for rline in self._program_release_lines():
            if rline.order_id.state != 'sale':
                continue
            committed += self._program_product_qty(rline, rline.product_uom_qty)
            delivered += self._program_product_qty(rline, rline.qty_delivered)
        productions = self.release_ids.sudo().release_production_ids.filtered(lambda p: p.state != 'cancel')
        produced = sum(productions.mapped('qty_produced'))

        main, per_unit = self._program_main_component()
        scrapped = 0.0
        held = 0.0
        if main:
            scrapped = sum(self._program_scrap_moves().filtered(lambda m: m.product_id == main).mapped('quantity'))
            if self.program_location_id:
                held = main.with_context(location=self.program_location_id.id).qty_available
        charged_scrap = 0.0
        if self.company_id.program_scrap_policy == 'charge' and per_unit:
            charged_scrap = scrapped / per_unit
        remaining = program_qty - committed - charged_scrap
        return {
            'program_qty': program_qty,
            'committed_qty': committed,
            'produced_qty': produced,
            'delivered_qty': delivered,
            'scrapped_qty': scrapped,
            'charged_scrap_qty': charged_scrap,
            'remaining_qty': remaining,
            'held_qty': held,
            'value_released': committed * price,
            'prepaid_balance': remaining * price,
        }

    def _program_component_needs(self):
        """Components the held location must still cover: the BOM of the remaining
        balance plus the not-yet-consumed component moves of release MOs."""
        self.ensure_one()
        remaining = max(0.0, self._program_get_quantities()['remaining_qty'])
        needs = self._program_components(remaining)
        if self.program_location_id:
            pending = self.env['stock.move'].sudo().search([
                ('raw_material_production_id.release_id.program_id', '=', self.id),
                ('location_id', '=', self.program_location_id.id),
                ('state', 'not in', ('done', 'cancel')),
            ])
            for move in pending:
                if move.product_id.is_storable:
                    needs[move.product_id] += move.product_qty
        return needs

    def _program_held_qty(self, product):
        self.ensure_one()
        if not self.program_location_id:
            return 0.0
        return product.with_context(location=self.program_location_id.id).qty_available

    def _program_incoming_qty(self, product):
        """Quantity of `product` still on its way to the held location
        (open program purchases and pending internal transfers)."""
        self.ensure_one()
        qty = 0.0
        for pol in self.sudo().program_purchase_ids.filtered(lambda po: po.state != 'cancel').order_line:
            if pol.product_id != product:
                continue
            pending = pol.product_qty - pol.qty_received
            if pending > 0:
                qty += pol.product_uom_id._compute_quantity(pending, product.uom_id)
        if self.program_location_id:
            moves = self.env['stock.move'].sudo().search([
                ('product_id', '=', product.id),
                ('location_dest_id', '=', self.program_location_id.id),
                ('state', 'not in', ('done', 'cancel')),
                ('purchase_line_id', '=', False),
            ])
            qty += sum(moves.mapped('product_qty'))
        return qty

    # ------------------------------------------------------------------
    # Confirmation
    # ------------------------------------------------------------------
    def _confirmation_error_message(self):
        message = super()._confirmation_error_message()
        if message:
            return message
        if self.program_type == 'program':
            return self._program_confirmation_error()
        if self.program_type == 'release':
            return self._release_confirmation_error()
        return False

    def _program_confirmation_error(self):
        self.ensure_one()
        lines = self.order_line.filtered(
            lambda l: not l.display_type and not l.is_downpayment and l.product_id.is_storable)
        if len(lines) != 1:
            return _("Program %s must have exactly one stocked product line (the finished item "
                     "the customer prepays).", self.name)
        if not self._program_bom():
            return _("The program product %s has no manufacturing bill of materials. "
                     "A BOM is required to know which components to hold.", lines.product_id.display_name)
        paid = self.currency_id.compare_amounts(self.amount_paid, self.amount_total) >= 0
        if not paid and not self.env.user.has_group(PROGRAM_GROUP):
            return _("Program %s must be paid in full before confirmation. Send the quotation for "
                     "online payment, or ask a Program Manager to confirm it once the offline "
                     "payment is received.", self.name)
        return False

    def _release_confirmation_error(self):
        self.ensure_one()
        program = self.program_id
        if not program or program.program_type != 'program':
            return _("Release %s must be linked to a prepaid program.", self.name)
        if program.program_state == 'closed':
            return _("Program %s is closed. Create a new program for further quantities.", program.name)
        if program.program_state not in ('active', 'awaiting_components'):
            return _("Program %s is not confirmed yet.", program.name)
        if program.program_state == 'awaiting_components' and not program.allow_partial_release:
            return _("Program %s is still awaiting components. A Program Manager can allow "
                     "releases before all components arrive.", program.name)
        if self.partner_id.commercial_partner_id != program.partner_id.commercial_partner_id:
            return _("The release customer must be the program customer (%s).", program.partner_id.display_name)
        stock_lines = self.order_line.filtered(lambda l: not l.display_type and l.product_id.is_storable)
        if not stock_lines:
            return _("Release %s has no line for the program product.", self.name)
        wrong = stock_lines.filtered(lambda l: l.product_id != program.program_product_id)
        if wrong:
            return _("A release can only contain the program product %(product)s. Remove: %(lines)s",
                     product=program.program_product_id.display_name,
                     lines=', '.join(wrong.mapped('product_id.display_name')))
        if program.client_po_required and not self.client_order_ref:
            return _("Program %s requires the client's PO number on every release.", program.name)
        qty = sum(self._program_product_qty(l, l.product_uom_qty) for l in stock_lines)
        remaining = program._program_get_quantities()['remaining_qty']
        if float_compare(qty, remaining, precision_rounding=program.program_product_id.uom_id.rounding) > 0:
            if not (self.env.user.has_group(PROGRAM_GROUP) and self.release_override_reason):
                return _("Release quantity %(qty)s exceeds the program's remaining quantity %(rem)s. "
                         "A Program Manager can confirm it with an override reason.",
                         qty=qty, rem=remaining)
        return False

    def _action_confirm(self):
        releases = self.filtered(lambda o: o.program_type == 'release')
        releases._release_prepare_lines()
        res = super()._action_confirm()
        for program in self.filtered(lambda o: o.program_type == 'program'):
            program._program_after_confirm()
        for release in releases:
            release._release_after_confirm()
        return res

    # ------------------------------------------------------------------
    # Program workflow
    # ------------------------------------------------------------------
    def _program_after_confirm(self):
        self.ensure_one()
        paid_online = self.currency_id.compare_amounts(self.amount_paid, self.amount_total) >= 0
        if not paid_online:
            self.message_post(body=_(
                "Program confirmed by %s without a full online payment. "
                "Register the customer's payment on the upfront invoice.", self.env.user.name))
        self._program_create_location()
        self.program_state = 'awaiting_components'
        self._program_replenish_components()
        self._program_update_state()
        auto_invoice = str2bool(self.env['ir.config_parameter'].sudo().get_param('sale.automatic_invoice'))
        if not (paid_online and auto_invoice):
            self._program_create_upfront_invoice()

    def _program_create_upfront_invoice(self):
        self.ensure_one()
        if self.invoice_status != 'to invoice':
            return
        invoices = self._create_invoices()
        self.message_post(body=_("Upfront invoice %s created for review.", ', '.join(invoices.mapped('display_name'))))

    def _program_create_location(self):
        self.ensure_one()
        if self.program_location_id:
            return self.program_location_id
        warehouse = self.warehouse_id
        if not warehouse:
            raise UserError(_("Program %s needs a warehouse.", self.name))
        Location = self.env['stock.location'].sudo()
        root = Location.search([
            ('is_program_held_root', '=', True),
            ('location_id', '=', warehouse.view_location_id.id),
        ], limit=1)
        if not root:
            root = Location.create({
                'name': _('Held'),
                'usage': 'view',
                'location_id': warehouse.view_location_id.id,
                'is_program_held_root': True,
                'company_id': warehouse.company_id.id,
            })
        location = Location.create({
            'name': self.name,
            'usage': 'internal',
            'location_id': root.id,
            'program_order_id': self.id,
            'company_id': warehouse.company_id.id,
        })
        self.program_location_id = location
        return location

    def _program_replenish_components(self):
        """Make sure the held location has (or will receive) every component the
        program still needs: free stock is moved first, the rest is purchased."""
        for program in self:
            if program.program_state not in ('awaiting_components', 'active') or not program.program_location_id:
                continue
            needs = program._program_component_needs()
            to_move = {}
            to_buy = defaultdict(float)
            stock_location = program.warehouse_id.lot_stock_id
            for product, qty in needs.items():
                rounding = product.uom_id.rounding
                shortfall = qty - program._program_held_qty(product) - program._program_incoming_qty(product)
                if float_compare(shortfall, 0.0, precision_rounding=rounding) <= 0:
                    continue
                stock_product = product.with_context(location=stock_location.id)
                available = max(0.0, min(stock_product.free_qty, stock_product.virtual_available))
                take = min(available, shortfall)
                if float_compare(take, 0.0, precision_rounding=rounding) > 0:
                    to_move[product] = take
                if float_compare(shortfall - take, 0.0, precision_rounding=rounding) > 0:
                    to_buy[product] += shortfall - take
            not_moved = program._program_transfer(to_move, stock_location, program.program_location_id,
                                                  validate=True)
            for product, qty in not_moved.items():
                to_buy[product] += qty
            program._program_create_rfqs(to_buy)

    def _program_transfer(self, quantities, source, destination, validate=True, picking_type=None, partner=None):
        """Create (and optionally validate) a transfer of `quantities` between two
        locations for this program. Returns the quantities that could not be reserved."""
        self.ensure_one()
        not_moved = {}
        quantities = {p: q for p, q in quantities.items()
                      if float_compare(q, 0.0, precision_rounding=p.uom_id.rounding) > 0}
        if not quantities:
            return not_moved
        picking_type = picking_type or self.warehouse_id.int_type_id
        picking = self.env['stock.picking'].sudo().create({
            'picking_type_id': picking_type.id,
            'location_id': source.id,
            'location_dest_id': destination.id,
            'origin': self.name,
            'program_id': self.id,
            'partner_id': partner.id if partner else False,
            'move_ids': [Command.create({
                'product_id': product.id,
                'product_uom_qty': qty,
                'product_uom': product.uom_id.id,
                'location_id': source.id,
                'location_dest_id': destination.id,
            }) for product, qty in quantities.items()],
        })
        picking.action_confirm()
        picking.action_assign()
        if not validate:
            return not_moved
        for move in picking.move_ids:
            rounding = move.product_id.uom_id.rounding
            missing = move.product_uom_qty - move.quantity
            if float_compare(missing, 0.0, precision_rounding=rounding) > 0:
                not_moved[move.product_id] = missing
            if float_is_zero(move.quantity, precision_rounding=rounding):
                move._action_cancel()
            else:
                move.product_uom_qty = move.quantity
                move.picked = True
        if picking.move_ids.filtered(lambda m: m.state not in ('cancel', 'done')):
            picking.with_context(skip_backorder=True, cancel_backorder=True).button_validate()
        return not_moved

    def _program_create_rfqs(self, to_buy):
        self.ensure_one()
        by_vendor = defaultdict(list)
        missing = []
        for product, qty in to_buy.items():
            if float_compare(qty, 0.0, precision_rounding=product.uom_id.rounding) <= 0:
                continue
            seller = product.with_company(self.company_id)._select_seller(
                quantity=qty, uom_id=product.uom_id) or product.seller_ids.filtered(
                lambda s: not s.company_id or s.company_id == self.company_id)[:1]
            if not seller:
                missing.append(product)
                continue
            by_vendor[seller.partner_id].append((product, qty))
        PurchaseOrder = self.env['purchase.order'].sudo()
        for vendor, items in by_vendor.items():
            po = PurchaseOrder.search([
                ('program_id', '=', self.id),
                ('partner_id', '=', vendor.id),
                ('state', 'in', ('draft', 'sent')),
            ], limit=1)
            if not po:
                po = PurchaseOrder.create({
                    'partner_id': vendor.id,
                    'program_id': self.id,
                    'origin': self.name,
                    'company_id': self.company_id.id,
                    'picking_type_id': self.warehouse_id.in_type_id.id,
                })
            for product, qty in items:
                line = po.order_line.filtered(lambda l: l.product_id == product)[:1]
                if line:
                    line.product_qty += line.product_id.uom_id._compute_quantity(qty, line.product_uom_id)
                else:
                    po.write({'order_line': [Command.create({
                        'product_id': product.id,
                        'product_qty': qty,
                        'product_uom_id': product.uom_id.id,
                    })]})
            self.message_post(body=_("Request for quotation %(po)s for the component shortfall: %(lines)s",
                                     po=po.name, lines=', '.join(
                                         '%s × %s' % (q, p.display_name) for p, q in items)))
        if missing:
            names = ', '.join(missing_product.display_name for missing_product in missing)
            self.message_post(body=_("No vendor is set for %s. Purchase these components manually "
                                     "into the held location.", names))
            self.activity_schedule(
                'mail.mail_activity_data_todo',
                summary=_('Program components without vendor'),
                note=_('Set a vendor and purchase: %s', names),
                user_id=self.user_id.id or self.env.uid)

    def _program_update_state(self):
        self.invalidate_recordset(self.PROGRAM_QTY_FIELDS)
        for program in self:
            if program.program_state not in ('awaiting_components', 'active'):
                continue
            needs = program._program_component_needs()
            covered = all(
                float_compare(program._program_held_qty(product), qty,
                              precision_rounding=product.uom_id.rounding) >= 0
                for product, qty in needs.items())
            new_state = 'active' if covered else 'awaiting_components'
            if new_state != program.program_state:
                program.program_state = new_state

    def _program_archive_location_if_empty(self):
        for program in self.filtered(lambda p: p.program_state in ('closed', 'cancel') and p.program_location_id):
            location = program.program_location_id.sudo()
            quants = self.env['stock.quant'].sudo().search([
                ('location_id', '=', location.id), ('quantity', '!=', 0)], limit=1)
            pending = self.env['stock.move'].sudo().search_count([
                '|', ('location_id', '=', location.id), ('location_dest_id', '=', location.id),
                ('state', 'not in', ('done', 'cancel'))], limit=1)
            if not quants and not pending and location.active:
                location.active = False

    def _program_held_quantities(self):
        """Current held stock as {product: qty}."""
        self.ensure_one()
        result = defaultdict(float)
        if not self.program_location_id:
            return result
        quants = self.env['stock.quant'].sudo().search([('location_id', '=', self.program_location_id.id)])
        for quant in quants:
            result[quant.product_id] += quant.quantity
        return result

    # ------------------------------------------------------------------
    # Release workflow
    # ------------------------------------------------------------------
    def _release_prepare_lines(self):
        """Force the $0 price and the MTO + Manufacture routes on the program
        product line so each release gets its own manufacturing order."""
        for release in self:
            warehouse = release.warehouse_id
            mto_rule = warehouse.mto_pull_id.with_context(active_test=False)
            manufacture_rule = warehouse.manufacture_pull_id.with_context(active_test=False)
            if not mto_rule or not mto_rule.active or not mto_rule.route_id.active:
                raise UserError(_("Enable the 'Replenish on Order (MTO)' route (Inventory > Configuration > "
                                  "Settings > Multi-Step Routes, then unarchive the route) for warehouse %s.",
                                  warehouse.name))
            if not manufacture_rule or not manufacture_rule.route_id.active:
                raise UserError(_("Warehouse %s has no active Manufacture route.", warehouse.name))
            routes = mto_rule.route_id | manufacture_rule.route_id
            for line in release.order_line.filtered(
                    lambda l: not l.display_type and l.product_id == release.program_id.program_product_id):
                line.route_ids = [Command.set(routes.ids)]
                if line.price_unit:
                    line.price_unit = 0.0
            if not release.proof_state:
                release.proof_state = 'pending'

    def _release_after_confirm(self):
        self.ensure_one()
        program = self.program_id
        productions = self.sudo().release_production_ids
        if not productions:
            raise UserError(_(
                "No manufacturing order was created for release %s. Check that the product %s has a "
                "manufacturing BOM and that the MTO and Manufacture routes are active.",
                self.name, program.program_product_id.display_name))
        qty = sum(self._program_product_qty(l, l.product_uom_qty) for l in self.order_line.filtered(
            lambda l: l.product_id == program.program_product_id))
        program.invalidate_recordset(self.PROGRAM_QTY_FIELDS)
        if self.release_override_reason and float_compare(
                program.remaining_qty, 0.0, precision_rounding=program.program_product_id.uom_id.rounding) < 0:
            program.message_post(body=_("Release %(release)s confirmed above the remaining quantity by "
                                        "%(user)s. Reason: %(reason)s",
                                        release=self.name, user=self.env.user.name,
                                        reason=self.release_override_reason))
        program.message_post(body=_("Release %(release)s confirmed for %(qty)s units "
                                    "(client PO: %(po)s). Remaining: %(rem)s.",
                                    release=self._get_html_link(), qty=qty,
                                    po=self.client_order_ref or '-', rem=program.remaining_qty))
        productions.message_post(body=_("Waiting for the proof to be approved on %s before production.",
                                        self.name))

    def _release_set_proof_approved(self, source=None):
        for release in self.filtered(lambda r: r.program_type == 'release' and r.proof_state != 'approved'):
            release.write({
                'proof_state': 'approved',
                'proof_approved_by_id': self.env.uid,
                'proof_approved_date': fields.Datetime.now(),
            })
            body = _("Proof approved%s. Production can start.",
                     _(" (task %s)", source.display_name) if source else '')
            release.message_post(body=body)
            release.sudo().release_production_ids.filtered(
                lambda p: p.state not in ('done', 'cancel')).message_post(body=body)

    def _action_cancel(self):
        for release in self.filtered(lambda o: o.program_type == 'release'):
            productions = release.sudo().release_production_ids.filtered(lambda p: p.state != 'cancel')
            started = productions.filtered(lambda p: p.state in ('progress', 'to_close', 'done'))
            if started and not self.env.user.has_group(PROGRAM_GROUP):
                raise UserError(_("Production has started for release %s. Only a Program Manager can "
                                  "cancel it; consumed components must then be scrapped or reworked.",
                                  release.name))
            (productions - started).action_cancel()
        programs = self.filtered(lambda o: o.program_type == 'program')
        for program in programs:
            if program.release_ids.filtered(lambda r: r.state == 'sale'):
                raise UserError(_("Program %s has confirmed releases. Use Close Program instead.", program.name))
            program.sudo().program_purchase_ids.filtered(lambda po: po.state in ('draft', 'sent')).button_cancel()
        res = super()._action_cancel()
        for program in programs:
            if program.program_location_id:
                held = program._program_held_quantities()
                program._program_transfer(held, program.program_location_id,
                                          program.warehouse_id.lot_stock_id, validate=True)
            program.program_state = 'cancel'
            program._program_archive_location_if_empty()
        for release in self.filtered(lambda o: o.program_type == 'release'):
            release.program_id._program_update_state()
        return res

    # ------------------------------------------------------------------
    # Ledger
    # ------------------------------------------------------------------
    def _program_ledger_lines(self):
        self.ensure_one()
        price = self.program_price_unit
        qty = self._program_get_quantities()['program_qty'] + self.program_credited_qty
        balance = qty * price
        lines = [{
            'date': self.date_order, 'name': self.name, 'client_po': self.client_order_ref or '',
            'description': _('Program purchased'), 'qty': qty, 'value': balance,
            'status': dict(PROGRAM_STATES).get(self.program_state), 'remaining': qty, 'balance': balance,
        }]
        remaining = qty
        state_labels = dict(self._fields['state']._description_selection(self.env))
        delivery_labels = dict(self._fields['delivery_status']._description_selection(self.env))
        for release in self.release_ids.filtered(lambda r: r.state == 'sale').sorted('date_order'):
            rqty = sum(self._program_product_qty(l, l.product_uom_qty) for l in release.order_line.filtered(
                lambda l: l.product_id == self.program_product_id))
            remaining -= rqty
            balance = remaining * price
            lines.append({
                'date': release.date_order, 'name': release.name, 'client_po': release.client_order_ref or '',
                'description': _('Release (%s)', release.partner_shipping_id.display_name),
                'qty': -rqty, 'value': -rqty * price,
                'status': '%s / %s' % (state_labels.get(release.state),
                                       delivery_labels.get(release.delivery_status, '-')),
                'remaining': remaining, 'balance': balance,
            })
        vals = self._program_get_quantities()
        if vals['charged_scrap_qty']:
            remaining -= vals['charged_scrap_qty']
            lines.append({
                'date': False, 'name': '', 'client_po': '', 'description': _('Spoilage charged to program'),
                'qty': -vals['charged_scrap_qty'], 'value': -vals['charged_scrap_qty'] * price,
                'status': '', 'remaining': remaining, 'balance': remaining * price,
            })
        if self.program_credited_qty:
            remaining -= self.program_credited_qty
            lines.append({
                'date': False, 'name': '', 'client_po': '', 'description': _('Credited at close'),
                'qty': -self.program_credited_qty, 'value': -self.program_credited_qty * price,
                'status': '', 'remaining': remaining, 'balance': remaining * price,
            })
        return lines

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def action_program_new_release(self):
        self.ensure_one()
        if self.program_state not in ('active', 'awaiting_components'):
            raise UserError(_("Releases can only be created for confirmed, open programs."))
        proof_product = self.env.ref('bista_prepaid_program.product_artwork_proof', raise_if_not_found=False)
        lines = [Command.create({
            'product_id': self.program_product_id.id,
            'product_uom_qty': 1.0,
            'price_unit': 0.0,
        })]
        if proof_product and proof_product.active:
            lines.append(Command.create({'product_id': proof_product.id, 'product_uom_qty': 1.0}))
        return {
            'type': 'ir.actions.act_window',
            'name': _('New Release'),
            'res_model': 'sale.order',
            'view_mode': 'form',
            'target': 'current',
            'context': {
                'default_program_type': 'release',
                'default_program_id': self.id,
                'default_partner_id': self.partner_id.id,
                'default_warehouse_id': self.warehouse_id.id,
                'default_pricelist_id': self.pricelist_id.id,
                'default_user_id': self.user_id.id,
                'default_team_id': self.team_id.id,
                'default_order_line': lines,
            },
        }

    def action_view_program_releases(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('bista_prepaid_program.action_program_releases')
        action['domain'] = [('program_id', '=', self.id)]
        action['context'] = {'default_program_type': 'release', 'default_program_id': self.id,
                             'default_partner_id': self.partner_id.id}
        return action

    def action_view_program_purchases(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('purchase.purchase_rfq')
        action['domain'] = [('program_id', '=', self.id)]
        action['context'] = {'create': False}
        return action

    def action_view_program_pickings(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('stock.action_picking_tree_all')
        action['domain'] = [('program_id', '=', self.id)]
        action['context'] = {'create': False}
        return action

    def action_view_release_productions(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('mrp.mrp_production_action')
        action['domain'] = [('release_id', '=', self.id)]
        action['context'] = {'create': False}
        return action

    def action_program_check_components(self):
        for program in self.filtered(lambda o: o.program_type == 'program'):
            program._program_replenish_components()
            program._program_update_state()
        return True

    def action_release_approve_proof(self):
        self._release_set_proof_approved()
        return True

    def action_program_close(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Close Program'),
            'res_model': 'program.close.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_program_id': self.id},
        }

    def action_program_reopen(self):
        if not self.env.user.has_group(PROGRAM_GROUP):
            raise UserError(_("Only a Program Manager can reopen a program."))
        for program in self.filtered(lambda p: p.program_state == 'closed'):
            if program.program_location_id:
                program.program_location_id.sudo().active = True
            program.program_state = 'awaiting_components'
            program._program_update_state()
            program.message_post(body=_("Program reopened by %s.", self.env.user.name))
        return True

    def action_print_program_ledger(self):
        return self.env.ref('bista_prepaid_program.action_report_program_ledger').report_action(self)

    @api.model
    def _cron_program_aging(self):
        """Remind the salesperson of programs with no release in 60 days or past expiry."""
        today = fields.Date.context_today(self)
        limit = fields.Datetime.subtract(fields.Datetime.now(), days=60)
        programs = self.search([('program_type', '=', 'program'), ('program_state', '=', 'active')])
        for program in programs:
            reason = False
            if program.program_expiry_date and program.program_expiry_date < today:
                reason = _("Program expired on %s.", program.program_expiry_date)
            elif (program.last_release_date or program.date_order) < limit:
                reason = _("No release in the last 60 days.")
            if reason and not program.activity_ids.filtered(lambda a: a.summary == _('Program follow-up')):
                program.activity_schedule(
                    'mail.mail_activity_data_todo', summary=_('Program follow-up'),
                    note=reason + ' ' + _("Remaining: %s.", program.remaining_qty),
                    user_id=program.user_id.id or self.env.uid)
