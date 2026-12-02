# -*- coding: utf-8 -*-
{
    'name': 'Chatter Pin Message',
    'version': '19.0.1.0.3',
    'category': 'Productivity/Discuss',
    'summary': 'Pin messages on any mail.thread record chatter',
    'author': 'Bista Solutions',
    'license': 'LGPL-3',
    'depends': ['mail'],
    'data': [
        'security/security.xml',
        'data/ir_config_parameter.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'chatter_pin_message/static/src/js/chatter_pin_store.js',
            'chatter_pin_message/static/src/js/message_model_patch.js',
            'chatter_pin_message/static/src/js/message_actions_patch.js',
            'chatter_pin_message/static/src/js/thread_model_patch.js',
            'chatter_pin_message/static/src/js/chatter_patch.js',
            'chatter_pin_message/static/src/xml/pinned_strip.xml',
            'chatter_pin_message/static/src/scss/pinned_strip.scss',
        ],
    },
    'installable': True,
    'application': False,
}
