# -*- coding: utf-8 -*-
from markupsafe import Markup, escape

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare

from .sale_order import PROGRAM_GROUP


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    engraving_text = fields.Text(
        string='Engraving / Personalization',
        help="Engraving text or personalization instructions for this release. "
             "Copied to the proof task and the manufacturing order.")
    is_program_release_line = fields.Boolean(compute='_compute_is_program_release_line')

    @api.depends('order_id.program_type', 'order_id.program_id', 'product_id')
    def _compute_is_program_release_line(self):
        for line in self:
            order = line.order_id
            line.is_program_release_line = bool(
                order.program_type == 'release' and order.program_id
                and line.product_id and line.product_id == order.program_id.program_product_id)

    # ------------------------------------------------------------------
    # Prices: release lines of the program product are always $0
    # ------------------------------------------------------------------
    @api.depends('product_id', 'product_uom_id', 'product_uom_qty',
                 'order_id.program_type', 'order_id.program_id')
    def _compute_price_unit(self):
        super()._compute_price_unit()
        for line in self:
            if line.is_program_release_line:
                line.technical_price_unit = 0.0
                line.price_unit = 0.0

    @api.constrains('price_unit', 'product_id', 'order_id')
    def _check_program_release_price(self):
        if self.env.su or self.env.user.has_group(PROGRAM_GROUP):
            return
        for line in self:
            if line.is_program_release_line and line.price_unit:
                raise UserError(_("The program product is prepaid: its price on a release must stay 0. "
                                  "Only a Program Manager can change it."))

    # ------------------------------------------------------------------
    # Invoicing: the program line is always invoiced on ordered quantity
    # ------------------------------------------------------------------
    def _compute_qty_to_invoice(self):
        super()._compute_qty_to_invoice()
        for line in self:
            if (line.order_id.program_type == 'program' and line.state == 'sale'
                    and not line.display_type and line.product_id.is_storable):
                line.qty_to_invoice = line.product_uom_qty - line.qty_invoiced

    # ------------------------------------------------------------------
    # Procurement: the program line itself never creates MO / delivery
    # ------------------------------------------------------------------
    def _action_launch_stock_rule(self, **kwargs):
        lines = self.filtered(lambda l: l.order_id.program_type != 'program')
        return super(SaleOrderLine, lines)._action_launch_stock_rule(**kwargs)

    def write(self, vals):
        res = super().write(vals)
        if 'product_uom_qty' in vals and not self.env.context.get('program_skip_qty_check'):
            releases = self.filtered(lambda l: l.is_program_release_line and l.state == 'sale').order_id
            for release in releases:
                program = release.program_id
                program.invalidate_recordset(program.PROGRAM_QTY_FIELDS)
                if float_compare(program.remaining_qty, 0.0,
                                 precision_rounding=program.program_product_id.uom_id.rounding) < 0 \
                        and not self.env.user.has_group(PROGRAM_GROUP):
                    raise UserError(_("This change makes releases exceed the remaining quantity of "
                                      "program %s. Ask a Program Manager.", program.name))
                program.message_post(body=_("Quantity changed on confirmed release %(release)s. "
                                            "Remaining: %(rem)s.", release=release.name,
                                            rem=program.remaining_qty))
                program._program_replenish_components()
                program._program_update_state()
        return res

    # ------------------------------------------------------------------
    # Proof task: carry engraving, artwork and client PO
    # ------------------------------------------------------------------
    def _timesheet_create_task_prepare_values(self, project):
        values = super()._timesheet_create_task_prepare_values(project)
        order = self.order_id
        if order.program_type != 'release':
            return values
        parts = []
        if values.get('description'):
            parts.append(Markup(values['description']))
        parts.append(Markup('<b>%s</b> %s') % (_('Program:'), order.program_id.name or ''))
        parts.append(Markup('<b>%s</b> %s') % (_('Client PO:'), order.client_order_ref or '-'))
        for line in order.order_line.filtered('is_program_release_line'):
            parts.append(Markup('<b>%s</b> %s × %s') % (_('Item:'), line.product_uom_qty,
                                                         line.product_id.display_name))
            if line.engraving_text:
                parts.append(Markup('<b>%s</b><br/>%s') % (
                    _('Engraving:'), Markup('<br/>').join(escape(t) for t in line.engraving_text.splitlines())))
        parts.append(Markup('<b>%s</b> %s') % (_('Ship to:'), order.partner_shipping_id.display_name))
        values['description'] = Markup('<br/>').join(parts)
        return values

    def _timesheet_create_task(self, project):
        task = super()._timesheet_create_task(project)
        order = self.order_id
        if order.program_type == 'release' and order.artwork_attachment_ids:
            for attachment in order.artwork_attachment_ids:
                attachment.copy({'res_model': 'project.task', 'res_id': task.id})
        return task
