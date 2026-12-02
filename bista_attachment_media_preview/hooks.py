# -*- coding: utf-8 -*-


def _attachment_has_thumbnail_column(env):
    """True if ir_attachment.thumbnail exists in DB (from mail, after mail is installed/upgraded)."""
    env.cr.execute(
        """
        SELECT 1 FROM information_schema.columns
         WHERE table_name = 'ir_attachment'
           AND column_name = 'thumbnail'
        """
    )
    return bool(env.cr.fetchone())


def post_init_hook(env):
    """Mark non-media attachments so cron does not retry them forever."""
    Attachment = env['ir.attachment']
    attachments = Attachment.search([('type', '=', 'binary')])
    attachments._compute_preview_category()

    env.cr.execute(
        """
        UPDATE ir_attachment
           SET thumbnail_status = 'unsupported'
         WHERE thumbnail_status = 'pending'
           AND (type != 'binary'
                OR preview_category IS NULL
                OR preview_category = '')
        """
    )

    to_pending = Attachment.search([
        ('type', '=', 'binary'),
        ('preview_category', '!=', False),
        ('thumbnail_status', '=', 'unsupported'),
    ])
    if not to_pending:
        return

    vals = {'thumbnail_status': 'pending'}
    if _attachment_has_thumbnail_column(env):
        vals['thumbnail'] = False
    to_pending.write(vals)
