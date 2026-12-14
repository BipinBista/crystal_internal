# -*- coding: utf-8 -*-
from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare, float_is_zero

from ..models.sale_order import PROGRAM_GROUP


class ProgramCloseWizard(models.TransientModel):
    _name = 'program.close.wizard'
    _description = 'Close Prepaid Program'

    program_id = fields.Many2one('sale.order', required=True, readonly=True,
                                 domain=[('program_type', '=', 'program')])
    currency_id = fields.Many2one(related='program_id.currency_id')
    remaining_qty = fields.Float(related='program_id.remaining_qty', digits='Product Unit')
    prepaid_balance = fields.Monetary(related='program_id.prepaid_balance')
    held_summary = fields.Text(string='Held Components', compute='_compute_held_summary')
    leftover_action = fields.Selection(
        [('ship', 'Ship leftover components to the customer'),
         ('return_credit', 'Return leftovers to stock and credit the customer'),
         ('return', 'Return leftovers to stock, no credit')],
        string='Leftovers', required=True, default='return_credit')
    credit_qty = fields.Float(string='Quantity to Credit', digits='Product Unit')
    credit_amount = fields.Monetary(string='Credit Amount', compute='_compute_credit_amount')
    reason = fields.Text(string='Reason', required=True)

    @api.depends('program_id')
    def _compute_held_summary(self):
        for wizard in self:
            held = wizard.program_id._program_held_quantities() if wizard.program_id else {}
            wizard.held_summary = '\n'.join(
                '%s %s %s' % (qty, product.uom_id.name, product.display_name)
                for product, qty in held.items() if qty) or _('Nothing held.')

    @api.depends('credit_qty', 'program_id')
    def _compute_credit_amount(self):
        for wizard in self:
            wizard.credit_amount = wizard.credit_qty * wizard.program_id.program_price_unit

    @api.onchange('leftover_action')
    def _onchange_leftover_action(self):
        self.credit_qty = max(0.0, self.remaining_qty) if self.leftover_action == 'return_credit' else 0.0

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        program = self.env['sale.order'].browse(res.get('program_id'))
        if program and 'credit_qty' in fields_list:
            res['credit_qty'] = max(0.0, program.remaining_qty)
        return res

    def action_close(self):
        self.ensure_one()
        if not self.env.user.has_group(PROGRAM_GROUP):
            raise UserError(_("Only a Program Manager can close a program."))
        program = self.program_id
        program.invalidate_recordset(program.PROGRAM_QTY_FIELDS)
        if program.program_state not in ('active', 'awaiting_components'):
            raise UserError(_("Only open programs can be closed."))
        open_releases = program.release_ids.filtered(lambda r: r.state in ('draft', 'sent'))
        if open_releases:
            raise UserError(_("Confirm or cancel the draft releases first: %s",
                              ', '.join(open_releases.mapped('name'))))
        unfinished = program.release_ids.sudo().release_production_ids.filtered(
            lambda p: p.state not in ('done', 'cancel'))
        if unfinished:
            raise UserError(_("Finish or cancel the release manufacturing orders first: %s",
                              ', '.join(unfinished.mapped('name'))))
        rounding = program.program_product_id.uom_id.rounding
        if self.leftover_action == 'return_credit':
            if float_compare(self.credit_qty, 0.0, precision_rounding=rounding) <= 0:
                raise UserError(_("Set the quantity to credit."))
            if float_compare(self.credit_qty, program.remaining_qty, precision_rounding=rounding) > 0:
                raise UserError(_("You cannot credit more than the remaining quantity (%s).",
                                  program.remaining_qty))

        # Pending component purchases are no longer needed.
        program.sudo().program_purchase_ids.filtered(lambda po: po.state in ('draft', 'sent')).button_cancel()

        held = program._program_held_quantities()
        warehouse = program.warehouse_id
        picking_note = ''
        if held:
            if self.leftover_action == 'ship':
                program._program_transfer(
                    held, program.program_location_id, program.partner_shipping_id.property_stock_customer,
                    validate=False, picking_type=warehouse.out_type_id, partner=program.partner_shipping_id)
                picking_note = _("Delivery of leftover components created; validate it to ship.")
            else:
                program._program_transfer(held, program.program_location_id, warehouse.lot_stock_id, validate=True)
                picking_note = _("Leftover components returned to %s.", warehouse.lot_stock_id.display_name)

        invoice_note = ''
        if self.leftover_action == 'return_credit':
            line = program.program_line_id
            was_locked = program.locked
            if was_locked:
                program.sudo().action_unlock()
            credit_line_qty = program.program_product_id.uom_id._compute_quantity(self.credit_qty, line.product_uom_id)
            line.sudo().with_context(program_skip_qty_check=True).product_uom_qty = \
                line.product_uom_qty - credit_line_qty
            program.program_credited_qty += self.credit_qty
            credit_notes = program.sudo()._create_invoices(final=True)
            if was_locked:
                program.sudo().action_lock()
            invoice_note = _("Credit note %s created for review.", ', '.join(credit_notes.mapped('display_name')))

        program.write({
            'program_state': 'closed',
            'program_close_note': self.reason,
        })
        program._program_archive_location_if_empty()
        labels = dict(self._fields['leftover_action']._description_selection(self.env))
        program.message_post(body=Markup('<br/>').join([
            _("Program closed by %s.", self.env.user.name),
            _("Leftovers: %s", labels[self.leftover_action]),
            _("Reason: %s", self.reason),
            picking_note, invoice_note,
        ]))
        return {'type': 'ir.actions.act_window_close'}
