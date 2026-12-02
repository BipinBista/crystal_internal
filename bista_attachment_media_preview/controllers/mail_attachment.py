# -*- coding: utf-8 -*-
from odoo import http
from odoo.http import request
from odoo.addons.mail.controllers.attachment import AttachmentController
from odoo.addons.mail.tools.discuss import Store


class BistaMailAttachmentController(AttachmentController):

    @http.route(
        "/bista_attachment_media_preview/mail/update_thumbnail",
        auth="public",
        methods=["POST"],
        type="jsonrpc",
    )
    def bista_mail_attachment_update_thumbnail(
        self, attachment_id, thumbnail=None, access_token=None,
    ):
        attachment = request.env["ir.attachment"].browse(int(attachment_id)).exists()
        if not attachment or (
            not attachment.has_access("write")
            and not attachment._has_attachments_ownership([access_token])
        ):
            raise request.not_found()
        mimetype = attachment.mimetype or ''
        if not mimetype.startswith('video/'):
            raise request.not_found()
        attachment.sudo().with_context(bista_skip_media_thumbnail=True).write({
            'thumbnail': thumbnail,
            'thumbnail_status': 'ok',
        })
        Store(bus_channel=attachment.sudo()).add(attachment, ["has_thumbnail"]).bus_send()
