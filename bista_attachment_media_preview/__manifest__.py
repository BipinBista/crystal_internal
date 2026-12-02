# -*- coding: utf-8 -*-
{
    'name': 'Attachment Media Preview & Thumbnails',
    'version': '19.0.1.2.7',
    'category': 'Productivity',
    'summary': 'Thumbnails and rich previews for PDF, vector, 3D, and video attachments',
    'description': """
        Thumbnails for office (DOCX, XLS, RTF), vector (AI, EPS, SVG), video
        (MP4, MOV), 3D (STL, OBJ, DAE, FBX, STP), PDF, and images. Previews in
        chatter, Documents, and the file viewer.
    """,
    'author': 'Bista Solutions',
    'license': 'LGPL-3',
    'depends': ['mail', 'web', 'documents'],
    'data': [
        'security/ir.model.access.csv',
        'data/ir_cron.xml',
        'views/ir_attachment_views.xml',
        'wizard/generate_thumbnails_wizard_views.xml',
        'views/preview_templates.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'bista_attachment_media_preview/static/src/js/video_thumbnail_utils.js',
            'bista_attachment_media_preview/static/src/js/documents_client_thumbnail_patch.js',
            'bista_attachment_media_preview/static/src/js/file_model_patch.js',
            'bista_attachment_media_preview/static/src/js/attachment_model_patch.js',
            'bista_attachment_media_preview/static/src/xml/file_viewer_patch.xml',
            'bista_attachment_media_preview/static/src/scss/media_preview.scss',
        ],
    },
    'external_dependencies': {
        'python': [],
    },
    'installable': True,
    'application': False,
    'post_init_hook': 'post_init_hook',
}
