# -*- coding: utf-8 -*-
import base64
import logging

from odoo import api, fields, models

from .thumbnail_generator import generate_thumbnail, preview_category

_logger = logging.getLogger(__name__)

# Max attachments generated synchronously per request (Odoo.sh-safe; no background threads).
_SYNC_THUMBNAIL_LIMIT = 10
# Larger PDFs are deferred to cron to avoid request timeouts / memory spikes on import.
_SYNC_PDF_MAX_BYTES = 20 * 1024 * 1024


class IrAttachment(models.Model):
    _inherit = 'ir.attachment'

    thumbnail_status = fields.Selection(
        [
            ('pending', 'Pending'),
            ('ok', 'Generated'),
            ('error', 'Failed'),
            ('unsupported', 'Unsupported'),
        ],
        string='Thumbnail Status',
        default='pending',
        index=True,
    )
    preview_category = fields.Char(
        compute='_compute_preview_category',
        store=True,
        index=True,
    )

    @api.depends('mimetype', 'name')
    def _compute_preview_category(self):
        for attachment in self:
            attachment.preview_category = preview_category(
                attachment.mimetype, attachment.name
            ) or False

    @api.model
    def _filter_thumbnail_field_vals(self, vals):
        """Drop thumbnail keys when mail has not created ir_attachment.thumbnail yet."""
        if 'thumbnail' in vals and 'thumbnail' not in self._fields:
            vals = dict(vals)
            vals.pop('thumbnail')
        return vals

    def _sudo_write_media(self, vals):
        self.sudo().with_context(bista_skip_media_thumbnail=True).write(
            self._filter_thumbnail_field_vals(vals),
        )

    def _is_media_thumbnail_candidate(self):
        """Real uploaded files only — not binary/Image field storage rows."""
        self.ensure_one()
        return self.type == 'binary' and not self.res_field

    def _media_thumbnail_candidates(self):
        return self.filtered(lambda a: a._is_media_thumbnail_candidate())

    @api.model_create_multi
    def create(self, vals_list):
        attachments = super().create(vals_list)
        candidates = attachments._media_thumbnail_candidates()
        if not candidates:
            return attachments
        candidates._compute_preview_category()
        unsupported = candidates.filtered(lambda a: not a.preview_category)
        unsupported._sudo_write_media({'thumbnail_status': 'unsupported'})
        candidates.filtered('preview_category')._schedule_thumbnail_generation()
        return attachments

    def write(self, vals):
        res = super().write(vals)
        if self.env.context.get('bista_skip_media_thumbnail'):
            return res
        if not {'raw', 'datas', 'mimetype', 'name', 'type'} & set(vals):
            return res
        candidates = self._media_thumbnail_candidates()
        if not candidates:
            return res
        candidates.invalidate_recordset(['preview_category'])
        unsupported = candidates.filtered(lambda a: not a.preview_category)
        unsupported._sudo_write_media({
            'thumbnail_status': 'unsupported',
            'thumbnail': False,
        })
        supported = candidates.filtered('preview_category')
        supported._mark_thumbnail_pending()
        supported._schedule_thumbnail_generation()
        return res

    def _mark_thumbnail_pending(self):
        self._sudo_write_media({
            'thumbnail_status': 'pending',
            'thumbnail': False,
        })

    def _schedule_thumbnail_generation(self):
        """Generate thumbnails in-process (reliable on Odoo.sh multi-worker)."""
        registry = self.env.registry
        if not getattr(registry, 'ready', True) or getattr(registry, '_init', False):
            return
        if self.env.context.get('install_mode') or self.env.context.get('module'):
            return
        if self.env.context.get('bista_defer_media_thumbnail'):
            return
        if self.env.context.get('bista_skip_media_thumbnail'):
            return
        todo = self._media_thumbnail_candidates().filtered(
            lambda a: a.preview_category
            and a.thumbnail_status in ('pending', 'error')
            and not a._defer_sync_thumbnail()
        )
        if not todo:
            return
        batch = todo[:_SYNC_THUMBNAIL_LIMIT]
        batch._generate_thumbnails_job()
        if len(todo) > _SYNC_THUMBNAIL_LIMIT:
            _logger.info(
                'Thumbnail cron will process %s remaining attachment(s)',
                len(todo) - _SYNC_THUMBNAIL_LIMIT,
            )

    def _defer_sync_thumbnail(self):
        """True when sync generation should be skipped (cron will retry)."""
        self.ensure_one()
        if self.preview_category != 'pdf':
            return False
        raw = self.raw
        return bool(raw) and len(raw) > _SYNC_PDF_MAX_BYTES

    @api.model
    def _generate_thumbnails_job(self):
        for attachment in self.exists():
            try:
                attachment._generate_thumbnail_safe()
            except Exception as exc:
                _logger.exception(
                    'Thumbnail job failed for attachment %s (%s)',
                    attachment.id, attachment.name,
                )
                try:
                    attachment._sudo_write_media({'thumbnail_status': 'error', 'thumbnail': False})
                except Exception:
                    pass

    def _generate_thumbnail_safe(self):
        self.ensure_one()
        try:
            if 'thumbnail' not in self._fields:
                _logger.warning(
                    'mail thumbnail field missing on ir.attachment; upgrade the Mail app'
                )
                return
            if self.type != 'binary' or not self.preview_category:
                self._sudo_write_media({'thumbnail_status': 'unsupported', 'thumbnail': False})
                return
            raw = self.raw
            if not raw:
                self._sudo_write_media({'thumbnail_status': 'error', 'thumbnail': False})
                return
            mimetype = self.mimetype or ''
            name = self.name or 'file'
            thumb_bytes, err = generate_thumbnail(raw, mimetype, name)
            if thumb_bytes:
                self._sudo_write_media({
                    'thumbnail': base64.b64encode(thumb_bytes),
                    'thumbnail_status': 'ok',
                })
                self._invalidate_documents_thumbnails()
            else:
                self._sudo_write_media({'thumbnail_status': 'error', 'thumbnail': False})
                _logger.info(
                    'No thumbnail for attachment %s (%s): %s',
                    self.id, self.name, err,
                )
        except Exception as exc:
            _logger.exception(
                'Thumbnail generation error for attachment %s (%s)',
                self.id, self.name,
            )
            try:
                self._sudo_write_media({'thumbnail_status': 'error', 'thumbnail': False})
            except Exception:
                pass

    def _invalidate_documents_thumbnails(self):
        if 'documents.document' not in self.env:
            return
        documents = self.env['documents.document'].search([
            ('attachment_id', 'in', self.ids),
        ])
        if documents:
            documents.invalidate_recordset(['thumbnail', 'thumbnail_status'])

    def action_generate_media_thumbnails(self):
        """Server action / wizard entry: (re)generate thumbnails."""
        candidates = self._media_thumbnail_candidates().filtered('preview_category')
        candidates._sudo_write_media({'thumbnail_status': 'pending', 'thumbnail': False})
        candidates._generate_thumbnails_job()
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': self.env._('Thumbnails'),
                'message': self.env._(
                    'Processed %s attachment(s). Refresh the view to see new previews.',
                    len(candidates),
                ),
                'type': 'success',
                'sticky': False,
            },
        }

    @api.model
    def cron_generate_missing_thumbnails(self, limit=200):
        domain = [
            ('type', '=', 'binary'),
            ('res_field', '=', False),
            ('preview_category', '!=', False),
            ('thumbnail_status', 'in', ('pending', 'error')),
        ]
        attachments = self.search(domain, limit=limit, order='id')
        attachments._generate_thumbnails_job()
        return len(attachments)

    def _to_store_defaults(self, target):
        defaults = super()._to_store_defaults(target)
        defaults.extend(['preview_category', 'thumbnail_status'])
        return defaults

    def init(self):
        super().init()
        self.env.cr.execute(
            """
            UPDATE ir_attachment
               SET thumbnail_status = 'unsupported'
             WHERE thumbnail_status = 'pending'
               AND (type != 'binary'
                    OR preview_category IS NULL
                    OR preview_category = '')
            """
        )
