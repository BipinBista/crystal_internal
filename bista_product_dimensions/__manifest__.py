# -*- coding: utf-8 -*-
{
    'name': 'Product Dimensions',
    'version': '19.0.1.0.0',
    'category': 'Inventory/Inventory',
    'summary': 'Length, width and height (inches) on products',
    'description': """
        Adds optional length, width and height (in inches) to products and variants.
        The values are information only: they do not change stock, pricing, delivery
        rating or the standard volume field. They are the input of the Bista packing engine.
    """,
    'author': 'Bista Solutions',
    'website': 'https://www.bistasolutions.com',
    'license': 'LGPL-3',
    'depends': [
        'product',
        'stock',
        'delivery',
    ],
    'data': [
        'views/product_views.xml',
    ],
    'installable': True,
    'application': False,
}
