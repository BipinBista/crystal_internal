# -*- coding: utf-8 -*-
from odoo import http
from odoo.http import request
from odoo.tools.misc import limited_field_access_token, verify_limited_field_access_token


class AttachmentMediaPreviewController(http.Controller):

    @http.route(
        '/attachment_media_preview/3d/<int:attachment_id>',
        type='http',
        auth='public',
        website=False,
    )
    def preview_3d(self, attachment_id, access_token=None, **kwargs):
        attachment = request.env['ir.attachment'].sudo().browse(attachment_id).exists()
        if not attachment:
            return request.not_found()
        if not attachment.has_access('read'):
            if not (
                access_token
                and verify_limited_field_access_token(
                    attachment, 'id', access_token, scope='attachment_ownership'
                )
            ):
                return request.not_found()
        model_url = '/web/content/%s?download=true' % attachment.id
        if access_token:
            model_url += '&access_token=%s' % access_token
        ext = (attachment.name or '').rsplit('.', 1)[-1].lower()
        return request.render('bista_attachment_media_preview.media_3d_viewer', {
            'attachment_id': attachment.id,
            'model_url': model_url,
            'file_ext': ext or '',
            'attachment_name': attachment.name or '3D Preview',
        })
