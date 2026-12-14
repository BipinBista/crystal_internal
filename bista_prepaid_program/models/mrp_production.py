# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    release_id = fields.Many2one(
        'sale.order', string='Program Release', index='btree_not_null', copy=False, readonly=True)
    program_id = fields.Many2one(
        related='release_id.program_id', string='Prepaid Program', store=True, index='btree_not_null')
    release_client_po = fields.Char(related='release_id.client_order_ref', string='Client PO')
    release_partner_shipping_id = fields.Many2one(
        related='release_id.partner_shipping_id', string='Ship To')
    proof_state = fields.Selection(related='release_id.proof_state', string='Proof')
    engraving_text = fields.Text(string='Engraving / Personalization', compute='_compute_engraving_text')
    artwork_attachment_ids = fields.Many2many(
        related='release_id.artwork_attachment_ids', string='Artwork')

    @api.depends('release_id.order_line.engraving_text', 'product_id')
    def _compute_engraving_text(self):
        for production in self:
            lines = production.release_id.order_line.filtered(
                lambda l: l.product_id == production.product_id and l.engraving_text)
            production.engraving_text = '\n\n'.join(lines.mapped('engraving_text')) or False

    @api.constrains('location_src_id', 'release_id')
    def _check_release_component_location(self):
        for production in self.filtered('release_id'):
            held = production.release_id.program_id.program_location_id
            if held and production.location_src_id != held:
                raise ValidationError(_(
                    "Manufacturing order %(mo)s belongs to release %(release)s: its components must "
                    "come from the program's held location %(loc)s.",
                    mo=production.name, release=production.release_id.name, loc=held.display_name))

    def _program_check_proof(self):
        waiting = self.filtered(lambda p: p.release_id and p.release_id.proof_state != 'approved')
        if waiting:
            raise UserError(_(
                "The proof is not approved yet for %s. Approve the proof task (or the release) "
                "before starting production.", ', '.join(waiting.mapped('release_id.name'))))

    def action_start(self):
        self._program_check_proof()
        return super().action_start()

    def button_mark_done(self):
        self._program_check_proof()
        return super().button_mark_done()


class MrpWorkorder(models.Model):
    _inherit = 'mrp.workorder'

    def button_start(self, raise_on_invalid_state=False):
        self.production_id._program_check_proof()
        return super().button_start(raise_on_invalid_state=raise_on_invalid_state)
