# -*- coding: utf-8 -*-
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from odoo.addons.mail.tests.common import MailCommon, mail_new_test_user


@tagged('post_install', '-at_install')
class TestChatterPinMessage(MailCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.partner = cls.env['res.partner'].create({
            'name': 'Chatter Pin Partner',
            'company_id': cls.company.id,
        })
        cls.manager_group = cls.env.ref('chatter_pin_message.group_chatter_pin_manager')
        cls.pin_user = mail_new_test_user(
            cls.env,
            login='chatter_pin_user',
            groups='base.group_user,base.group_partner_manager',
            name='Chatter Pin User',
        )
        cls.other_user = mail_new_test_user(
            cls.env,
            login='chatter_pin_other',
            groups='base.group_user,base.group_partner_manager',
            name='Chatter Pin Other',
        )
        cls.portal_user = mail_new_test_user(
            cls.env,
            login='chatter_pin_portal',
            groups='base.group_portal',
            name='Chatter Pin Portal',
        )
        for user in (cls.pin_user, cls.other_user):
            user.write({
                'company_id': cls.company.id,
                'company_ids': [(6, 0, cls.company.ids)],
            })

    def _post_comment(self, record, body='Test message'):
        return record.message_post(
            body=body,
            message_type='comment',
            subtype_xmlid='mail.mt_comment',
        )

    def _post_internal_note(self, record, body='Internal note'):
        return record.message_post(
            body=body,
            message_type='comment',
            subtype_xmlid='mail.mt_note',
        )

    def test_write_user_can_pin(self):
        message = self._post_comment(self.partner)
        message.with_user(self.pin_user).action_pin_message()
        self.assertTrue(message.pinned_at)
        self.assertEqual(message.pinned_by_id, self.pin_user)

    def test_user_without_document_write_cannot_pin(self):
        if 'sale.order' not in self.env:
            self.skipTest('sale not installed')
        order = self.env['sale.order'].create({
            'partner_id': self.partner.id,
        })
        message = self._post_comment(order)
        self.assertFalse(message.with_user(self.other_user)._chatter_pin_can_pin())
        with self.assertRaises(AccessError):
            message.with_user(self.other_user).action_pin_message()

    def test_read_post_access_allows_read_only_user(self):
        from odoo.addons.mail.models.mail_thread import MailThread

        message = self._post_comment(self.partner)
        readonly_user = mail_new_test_user(
            self.env,
            login='chatter_pin_readonly',
            groups='base.group_user,base.group_partner_manager',
            name='Readonly Pin User',
        )
        readonly_user.write({
            'company_id': self.company.id,
            'company_ids': [(6, 0, self.company.ids)],
        })
        self.partner.message_subscribe(partner_ids=readonly_user.partner_id.ids)
        with patch.object(MailThread, '_mail_post_access', 'read'):
            self.assertTrue(message.with_user(readonly_user)._chatter_pin_can_pin())
            message.with_user(readonly_user).action_pin_message()
        self.assertTrue(message.pinned_at)

    def test_unpin_by_pinner_and_manager(self):
        message = self._post_comment(self.partner)
        message.with_user(self.pin_user).action_pin_message()
        with self.assertRaises(AccessError):
            message.with_user(self.other_user).action_unpin_message()
        message.with_user(self.pin_user).action_unpin_message()
        self.assertFalse(message.pinned_at)

        message.with_user(self.other_user).action_pin_message()
        self.pin_user.write({'group_ids': [(4, self.manager_group.id)]})
        message.with_user(self.pin_user).action_unpin_message()
        self.assertFalse(message.pinned_at)

    def test_unpin_archived_pinner_only_manager(self):
        message = self._post_comment(self.partner)
        archived = mail_new_test_user(
            self.env,
            login='chatter_pin_archived',
            groups='base.group_user,base.group_partner_manager',
            name='Archived Pinner',
        )
        archived.write({
            'company_id': self.company.id,
            'company_ids': [(6, 0, self.company.ids)],
        })
        message.with_user(archived).action_pin_message()
        archived.active = False
        with self.assertRaises(AccessError):
            message.with_user(self.pin_user).action_unpin_message()
        manager = mail_new_test_user(
            self.env,
            login='chatter_pin_mgr',
            groups='base.group_user',
            name='Pin Manager',
        )
        manager.write({'group_ids': [(4, self.manager_group.id)]})
        message.with_user(manager).action_unpin_message()
        self.assertFalse(message.pinned_at)

    def test_pin_cap_and_idempotent(self):
        self.env['ir.config_parameter'].sudo().set_param('chatter_pin_message.max_pins', '2')
        messages = [self._post_comment(self.partner, body=f'Msg {i}') for i in range(3)]
        messages[0].action_pin_message()
        messages[1].action_pin_message()
        with self.assertRaises(UserError):
            messages[2].action_pin_message()
        messages[0].action_pin_message()
        self.assertTrue(messages[0].pinned_at)

    def test_direct_write_blocked(self):
        message = self._post_comment(self.partner)
        with self.assertRaises(AccessError):
            message.write({'pinned_at': '2020-01-01 00:00:00'})
        with self.assertRaises(AccessError):
            message.write({'pinned_by_id': self.pin_user.id})

    def test_portal_does_not_see_pinned_internal_note(self):
        note = self._post_internal_note(self.partner)
        note.action_pin_message()
        pinned = self.env['mail.message'].with_user(self.portal_user)._chatter_pin_search_for_thread(
            self.partner
        )
        self.assertNotIn(note, pinned)

    def test_pagination_independent_pin_query(self):
        messages = []
        for i in range(65):
            messages.append(self._post_comment(self.partner, body=f'Bulk {i}'))
        oldest = messages[0]
        oldest.action_pin_message()
        pinned = self.env['mail.message']._chatter_pin_search_for_thread(self.partner)
        self.assertIn(oldest, pinned)
        fetched = self.env['mail.message']._message_fetch(
            domain=None,
            thread=self.partner,
            limit=30,
        )['messages']
        self.assertNotIn(oldest, fetched)
        self.assertIn(oldest, pinned)

    def test_delete_pinned_message(self):
        message = self._post_comment(self.partner)
        message.action_pin_message()
        message.unlink()
        pinned = self.env['mail.message']._chatter_pin_search_for_thread(self.partner)
        self.assertFalse(pinned)

    def test_on_mail_thread_models(self):
        self._post_comment(self.partner).action_pin_message()
        if 'sale.order' in self.env:
            order = self.env['sale.order'].create({'partner_id': self.partner.id})
            self._post_comment(order).action_pin_message()
        if 'project.task' in self.env:
            project = self.env['project.project'].create({'name': 'Pin Project'})
            task = self.env['project.task'].create({
                'name': 'Pin Task',
                'project_id': project.id,
            })
            self._post_comment(task).action_pin_message()
