# -*- coding: utf-8 -*-
from odoo import models
from odoo.addons.mail.tools.discuss import Store


class MailThread(models.AbstractModel):
    _inherit = 'mail.thread'

    def _thread_to_store(self, store: Store, fields, *, request_list=None):
        super()._thread_to_store(store, fields, request_list=request_list)
        request_list = request_list or []
        if 'chatterPinnedMessages' not in request_list:
            return
        Message = self.env['mail.message']
        for thread in self:
            pinned = Message._chatter_pin_search_for_thread(thread)
            if pinned:
                store.add(pinned)
            store.add(
                thread,
                {'chatterPinnedMessages': Store.Many(pinned)},
                as_thread=True,
            )
