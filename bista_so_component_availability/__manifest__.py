# -*- coding: utf-8 -*-
{
    'name': 'Sales Order Component Availability',
    'version': '19.0.1.0.7',
    'category': 'Sales',
    'summary': 'Component availability for kit and manufactured products on sales orders',
    'description': """
        Shows first-level BOM component availability on sales order lines for kit
        (phantom) and manufactured products, with BOM Overview integration.
    """,
    'author': 'Bista Solutions',
    'website': 'https://www.bistasolutions.com',
    'license': 'LGPL-3',
    'depends': [
        'sale_stock',
        'mrp',
        'sale_mrp',
    ],
    'data': [
        'views/sale_order_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'bista_so_component_availability/static/src/**/*',
        ],
    },
    'installable': True,
    'application': False,
}
