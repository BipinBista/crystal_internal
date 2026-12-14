# -*- coding: utf-8 -*-
from odoo import models


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    def _eligible_for_stock_account(self):
        """The upfront program invoice (and its close-out credit note) sells a
        prepaid balance, not goods leaving stock: no COGS there. Cost of goods
        is posted by the release invoices, which follow the actual deliveries."""
        if any(order.program_type == 'program' for order in self.sale_line_ids.order_id):
            return False
        return super()._eligible_for_stock_account()
