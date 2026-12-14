# -*- coding: utf-8 -*-
from odoo import _, models
from odoo.exceptions import UserError

from .sale_order import PROGRAM_GROUP


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _program_check_held_moves(self):
        """Stock may leave a program's held location only for that program:
        its release MOs, its own transfers, scraps or inventory adjustments."""
        if self.env.context.get('program_allow_held_move') or self.env.user.has_group(PROGRAM_GROUP):
            return
        for move in self:
            program = move.location_id.program_order_id
            if not program or move.location_dest_id == move.location_id:
                continue
            allowed = (
                move.is_inventory
                or move.scrap_id
                or move.raw_material_production_id.release_id.program_id == program
                or move.picking_id.program_id == program
            )
            if not allowed:
                raise UserError(_(
                    "%(product)s is held for program %(program)s and cannot be used by %(doc)s. "
                    "Only that program's releases may consume it.",
                    product=move.product_id.display_name, program=program.name,
                    doc=move.reference or move.origin or _('this operation')))

    def _action_done(self, cancel_backorder=False):
        self._program_check_held_moves()
        moves = super()._action_done(cancel_backorder=cancel_backorder)
        locations = moves.location_id | moves.location_dest_id
        programs = locations.program_order_id
        if programs:
            programs = programs.sudo()
            programs._program_update_state()
            programs._program_archive_location_if_empty()
        return moves
