# -*- coding: utf-8 -*-
{
    'name': 'Prepaid Programs & Releases',
    'version': '19.0.1.0.0',
    'category': 'Sales/Sales',
    'summary': 'Prepaid program sales orders with held components and release orders '
               '(proof task, manufacturing order, delivery) drawn from the program',
    'description': """
Prepaid Program Sales Orders
============================
* Program SO: customer prepays the full quantity of a finished SKU.
  Confirmation requires the online payment (100 % prepayment) or a Program Manager.
* On confirmation: a held location is created for the program, free BOM components
  are moved into it and an RFQ is created for the shortfall, received straight into
  the held location.
* Release SO: created from the program, $0 product line, engraving / artwork,
  client PO and shipping address. Confirming it creates the proof task, a
  manufacturing order that consumes components only from the program's held
  location (blocked until the proof is approved) and the delivery.
* Program balances, ledger report, close wizard (ship / return + credit / keep).
    """,
    'author': 'Bista Solutions',
    'website': 'https://www.bistasolutions.com',
    'license': 'LGPL-3',
    'depends': [
        'sale_management',
        'sale_stock',
        'sale_mrp',
        'sale_project',
        'purchase_stock',
        'mrp',
    ],
    'data': [
        'security/program_security.xml',
        'security/ir.model.access.csv',
        'data/program_data.xml',
        'report/program_ledger_report.xml',
        'wizard/program_close_wizard_views.xml',
        'views/sale_order_views.xml',
        'views/mrp_production_views.xml',
        'views/purchase_order_views.xml',
        'views/stock_views.xml',
        'views/project_views.xml',
        'views/res_config_settings_views.xml',
        'views/menus.xml',
    ],
    'installable': True,
    'application': False,
}
