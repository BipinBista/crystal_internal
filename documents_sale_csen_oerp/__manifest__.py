# See LICENSE file for full copyright and licensing details.


{
    "name": "Documents Sale CSEN Customisations",
    "author": "OERP Canada",
    "version": "19.0.1.1.4",
    "license": "Other proprietary",
    "category": "Productivity/Documents",
    "description": """
        #20274: Create Folder
        - Adds a Create Folder button to Quotations and Sales Orders to create a dedicated
        Documents folder using the order number.
        - Adds a configurable Default SO Folder and stores the created folder link directly
        on the Sales Order for easy access.
        - Extends the Documents functionality to reuse the attachment_filename field
        for managing Sales Order-related documents.
    """,
    "website": "https://www.oerp.ca/",
    "data": [
        # data
        "data/documents_document_data.xml",
        "data/res_company_data.xml",
        "data/ir_cron.xml",
        "data/migration_sale_year_folders.xml",
        # views
        "views/documents_document_views.xml",
        "views/sale_order_views.xml",
        "views/mrp_production_views.xml",
        "views/project_task_views.xml",
        "views/stock_picking_views.xml",
        "views/res_config_settings_views.xml",
    ],
    "depends": [
        "documents",
        "sale",
        "sale_project_csen_oerp",
        "sale_stock_csen_oerp",
    ],
    "post_init_hook": "_documents_sale_post_init",
    "assets": {
        "web.assets_backend": [
            "documents_sale_csen_oerp/static/src/js/documents_search_navigation.js",
            "documents_sale_csen_oerp/static/src/xml/documents_search_bar.xml",
            "documents_sale_csen_oerp/static/src/js/documents_search_bar_patch.js",
            "documents_sale_csen_oerp/static/src/js/documents_search_model_patch.js",
        ],
    },
}
