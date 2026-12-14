# -*- coding: utf-8 -*-
from odoo import _, models


class StockScrap(models.Model):
    _inherit = 'stock.scrap'

    def do_scrap(self):
        res = super().do_scrap()
        for scrap in self:
            program = scrap.location_id.program_order_id.sudo()
            if not program:
                continue
            policy = program.company_id.program_scrap_policy
            if policy == 'charge':
                note = _("charged to the program. Remaining: %s.", program.remaining_qty)
            else:
                note = _("absorbed: a replacement is moved from stock or purchased.")
            program.message_post(body=_("%(qty)s %(product)s scrapped from the held location (%(ref)s), %(note)s",
                                        qty=scrap.scrap_qty, product=scrap.product_id.display_name,
                                        ref=scrap.name, note=note))
            if policy == 'absorb':
                program._program_replenish_components()
            program._program_update_state()
        return res
