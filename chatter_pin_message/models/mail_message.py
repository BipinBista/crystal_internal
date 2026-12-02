# -*- coding: utf-8 -*-
from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.mail.tools.discuss import Store


class MailMessage(models.Model):
    _inherit = 'mail.message'

    pinned_by_id = fields.Many2one(
        'res.users',
        string='Pinned By',
        copy=False,
        ondelete='set null',
        index='btree_not_null',
    )

    # -------------------------------------------------------------------------
    # Configuration and helpers
    # -------------------------------------------------------------------------

    @api.model
    def _chatter_pin_max_pins(self):
        return int(
            self.env['ir.config_parameter'].sudo().get_param('chatter_pin_message.max_pins', '5')
        )

    def _chatter_pin_is_record_thread_message(self):
        self.ensure_one()
        return bool(self.model and self.res_id and self.model != 'discuss.channel')

    def _chatter_pin_get_thread(self):
        self.ensure_one()
        if not self._chatter_pin_is_record_thread_message():
            return self.env[self.model]
        return self.env[self.model].browse(self.res_id).exists()

    def _chatter_pin_message_is_internal(self):
        self.ensure_one()
        if self.is_internal:
            return True
        return bool(self.subtype_id and self.subtype_id.internal)

    def _chatter_pin_can_pin(self):
        self.ensure_one()
        if not self._chatter_pin_is_record_thread_message():
            return False
        thread = self._chatter_pin_get_thread()
        if not thread:
            return False
        access_mode = thread._mail_get_operation_for_mail_message_operation('create')[thread]
        if not access_mode:
            return False
        try:
            thread.check_access(access_mode)
        except AccessError:
            return False
        try:
            self.check_access('read')
        except AccessError:
            return False
        return True

    def _chatter_pin_can_unpin(self):
        self.ensure_one()
        if not self.pinned_at:
            return False
        if self.env.user.has_group('chatter_pin_message.group_chatter_pin_manager'):
            return True
        pinner = self.pinned_by_id
        if not pinner or not pinner.active:
            return False
        return pinner == self.env.user

    @api.model
    def _chatter_pin_search_for_thread(self, thread):
        """Pinned messages for a record thread, with normal mail.message access rules."""
        limit = self._chatter_pin_max_pins()
        return self.search(
            [
                ('model', '=', thread._name),
                ('res_id', '=', thread.id),
                ('pinned_at', '!=', False),
            ],
            order='pinned_at desc, id desc',
            limit=limit,
        )

    def _chatter_pin_post_system_note(self, *, pinned):
        self.ensure_one()
        thread = self._chatter_pin_get_thread()
        if not thread:
            return
        user_link = self.env.user.partner_id._get_html_link(title=self.env.user.display_name)
        if pinned:
            body = Markup(_('%(user)s pinned a message.', user=user_link))
        else:
            body = Markup(_('%(user)s unpinned a message.', user=user_link))
        thread.sudo().message_post(
            body=body,
            message_type='notification',
            subtype_xmlid='mail.mt_note',
            is_internal=self._chatter_pin_message_is_internal(),
        )

    def _chatter_pin_store_fields(self):
        return [
            'pinned_at',
            Store.One('pinned_by_id', ['display_name']),
            Store.Attr('can_chatter_pin', value=lambda m: m._chatter_pin_can_pin()),
            Store.Attr('can_chatter_unpin', value=lambda m: m._chatter_pin_can_unpin()),
        ]

    def _chatter_pin_action_store_result(self):
        """Immediate mail.store payload for the user who pinned/unpinned (no page reload)."""
        store = Store()
        threads = {}
        ctx = dict(allowed_company_ids=[])
        for message in self:
            thread = message._chatter_pin_get_thread()
            if not thread:
                continue
            threads[thread] = True
            store.add(
                message.with_user(self.env.user).with_context(**ctx),
                self._chatter_pin_store_fields(),
            )
        for thread in threads:
            pinned = self._chatter_pin_search_for_thread(thread)
            if pinned:
                store.add(pinned.with_user(self.env.user).with_context(**ctx))
            store.add(
                thread,
                {
                    'chatterPinnedMessages': Store.Many(
                        pinned.with_user(self.env.user).with_context(**ctx)
                    ),
                },
                as_thread=True,
            )
        return store.get_result()

    def _chatter_pin_bus_notify(self):
        store_fields = self._chatter_pin_store_fields()
        threads = {}
        for message in self:
            thread = message._chatter_pin_get_thread()
            if thread:
                threads.setdefault(thread, self.env['mail.message'])
                threads[thread] |= message
        notified_users = self.env['res.users']
        for thread, messages in threads.items():
            pinned = self._chatter_pin_search_for_thread(thread)
            followers = self.env['mail.followers'].sudo().search([
                ('res_model', '=', thread._name),
                ('res_id', '=', thread.id),
            ])
            users = followers.partner_id.main_user_id.filtered(lambda u: u and u._is_internal())
            users |= self.env.user
            users = users - notified_users
            notified_users |= users
            for user in users:
                with_user = messages.with_user(user).with_context(allowed_company_ids=[])
                pinned_for_user = pinned.with_user(user).with_context(allowed_company_ids=[])
                Store(bus_channel=user).add(
                    with_user,
                    store_fields,
                ).add(
                    thread,
                    {'chatterPinnedMessages': Store.Many(pinned_for_user)},
                    as_thread=True,
                ).bus_send()

    # -------------------------------------------------------------------------
    # Actions
    # -------------------------------------------------------------------------

    def action_pin_message(self):
        for message in self:
            if not message._chatter_pin_is_record_thread_message():
                raise UserError(_('Only messages on a document thread can be pinned.'))
            if not message._chatter_pin_can_pin():
                raise AccessError(_('You are not allowed to pin this message.'))
            if message.pinned_at:
                continue
            thread = message._chatter_pin_get_thread()
            current_pins = self._chatter_pin_search_for_thread(thread)
            if len(current_pins) >= self._chatter_pin_max_pins():
                raise UserError(_(
                    'This document already has the maximum number of pinned messages (%(max)s).',
                    max=self._chatter_pin_max_pins(),
                ))
            message.sudo().with_context(chatter_pin_message_sudo_write=True).write({
                'pinned_at': fields.Datetime.now(),
                'pinned_by_id': self.env.user.id,
            })
            message._chatter_pin_post_system_note(pinned=True)
        self.flush_recordset(['pinned_at', 'pinned_by_id'])
        store_result = self._chatter_pin_action_store_result()
        self._chatter_pin_bus_notify()
        return store_result

    def action_unpin_message(self):
        for message in self:
            if not message.pinned_at:
                continue
            if not message._chatter_pin_can_unpin():
                raise AccessError(_('You are not allowed to unpin this message.'))
            message.sudo().with_context(chatter_pin_message_sudo_write=True).write({
                'pinned_at': False,
                'pinned_by_id': False,
            })
            message._chatter_pin_post_system_note(pinned=False)
        self.flush_recordset(['pinned_at', 'pinned_by_id'])
        store_result = self._chatter_pin_action_store_result()
        self._chatter_pin_bus_notify()
        return store_result

    # -------------------------------------------------------------------------
    # CRUD
    # -------------------------------------------------------------------------

    def write(self, vals):
        pin_keys = {'pinned_at', 'pinned_by_id'}
        if pin_keys & set(vals) and not self.env.context.get('chatter_pin_message_sudo_write'):
            raise AccessError(_('Pinned message fields cannot be modified directly.'))
        return super().write(vals)

    def unlink(self):
        threads = {}
        for message in self.filtered('pinned_at'):
            thread = message._chatter_pin_get_thread()
            if thread:
                threads.setdefault(thread, self.env['mail.message'])
        res = super().unlink()
        for thread in threads:
            pinned = self._chatter_pin_search_for_thread(thread)
            followers = self.env['mail.followers'].sudo().search([
                ('res_model', '=', thread._name),
                ('res_id', '=', thread.id),
            ])
            users = followers.partner_id.main_user_id.filtered(lambda u: u and u._is_internal())
            users |= self.env.user
            for user in users:
                Store(bus_channel=user).add(
                    thread,
                    {'chatterPinnedMessages': Store.Many(
                        pinned.with_user(user).with_context(allowed_company_ids=[])
                    )},
                    as_thread=True,
                ).bus_send()
        return res

    # -------------------------------------------------------------------------
    # Store
    # -------------------------------------------------------------------------

    def _to_store_defaults(self, target):
        fields_list = super()._to_store_defaults(target)
        fields_list.extend([
            Store.One('pinned_by_id', ['display_name']),
            Store.Attr('can_chatter_pin', value=lambda m: m._chatter_pin_can_pin()),
            Store.Attr('can_chatter_unpin', value=lambda m: m._chatter_pin_can_unpin()),
        ])
        return fields_list
