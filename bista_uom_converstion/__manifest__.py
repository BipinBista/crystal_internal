# -*- coding: utf-8 -*-
{
    'name': 'UoM Weight Conversion',
    'version': '19.0.1.2.0',
    'category': 'Inventory/Inventory',
    'summary': 'kg ↔ lb conversion on stockable products (global weight setting)',
    'description': """
        For every stockable product, the Inventory → Logistics weight row shows the
        standard weight in the company unit (kg or lb from Settings) and a read-only
        converted value in the other unit (lb or kg).
    """,
    'author': 'Bista Solutions',
    'website': 'https://www.bistasolutions.com',
    'license': 'LGPL-3',
    'depends': [
        'product',
        'uom',
        'stock',
    ],
    'data': [
        'views/product_views.xml',
    ],
    'installable': True,
    'application': False,
}