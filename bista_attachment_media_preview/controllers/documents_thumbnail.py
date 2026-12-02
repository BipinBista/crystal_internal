# -*- coding: utf-8 -*-
from odoo import http
from odoo.http import request
from odoo.addons.documents.controllers.documents import ShareRoute


class BistaDocumentsShareRoute(ShareRoute):

    @http.route(['/documents/document/<int:document_id>/update_thumbnail'], type='jsonrpc', auth='user')
    def documents_update_thumbnail(self, document_id, thumbnail):
        document = request.env['documents.document'].browse(document_id)
        res = super().documents_update_thumbnail(document_id, thumbnail)
        if thumbnail and document.exists() and document.attachment_id:
            attachment = document.attachment_id.sudo().with_context(
                bista_skip_media_thumbnail=True,
            )
            if 'thumbnail' in attachment._fields:
                attachment.write({
                    'thumbnail': thumbnail,
                    'thumbnail_status': 'ok',
                })
        return res
