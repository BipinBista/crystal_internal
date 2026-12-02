# -*- coding: utf-8 -*-
from odoo import api, models


class DocumentsDocument(models.Model):
    _inherit = 'documents.document'

    @api.model
    def _pdf_split(self, new_files=None, open_files=None, vals=None):
        """Defer heavy sync thumbnails during PDF import/split (cron fills in later)."""
        return super(
            DocumentsDocument,
            self.with_context(bista_defer_media_thumbnail=True),
        )._pdf_split(new_files=new_files, open_files=open_files, vals=vals)

    @api.depends(
        'attachment_id.thumbnail',
        'attachment_id.thumbnail_status',
        'checksum',
        'shortcut_document_id.thumbnail',
        'shortcut_document_id.thumbnail_status',
        'shortcut_document_id.user_permission',
        'mimetype',
    )
    def _compute_thumbnail(self):
        super()._compute_thumbnail()
        for document in self:
            mimetype = document.mimetype or ''
            if mimetype.startswith('video/'):
                # Browser captures a real frame (ffmpeg often unavailable on Odoo.sh).
                document.thumbnail = False
                document.thumbnail_status = 'client_generated'
                continue
            attachment = document.attachment_id
            if (
                attachment
                and attachment.thumbnail_status == 'ok'
                and attachment.thumbnail
            ):
                document.thumbnail = attachment.thumbnail
                document.thumbnail_status = 'present'
