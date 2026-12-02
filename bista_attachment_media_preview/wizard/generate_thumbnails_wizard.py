# -*- coding: utf-8 -*-
from odoo import fields, models


class AttachmentGenerateThumbnailsWizard(models.TransientModel):
    _name = 'attachment.generate.thumbnails.wizard'
    _description = 'Generate attachment media thumbnails'

    only_missing = fields.Boolean(
        string='Only attachments without thumbnails',
        default=True,
    )
    include_errors = fields.Boolean(
        string='Retry failed generations',
        default=True,
    )

    def action_generate(self):
        domain = [
            ('type', '=', 'binary'),
            ('preview_category', '!=', False),
        ]
        if self.only_missing:
            statuses = ['pending']
            if self.include_errors:
                statuses.append('error')
            domain.append(('thumbnail_status', 'in', statuses))
        attachments = self.env['ir.attachment'].search(domain, order='id')
        attachments._sudo_write_media({'thumbnail_status': 'pending', 'thumbnail': False})
        attachments._generate_thumbnails_job()
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': self.env._('Thumbnails'),
                'message': self.env._(
                    'Queued thumbnail generation for %s attachment(s).',
                    len(attachments),
                ),
                'type': 'success',
            },
        }
