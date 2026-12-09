# See LICENSE file for full copyright and licensing details.

from . import models


def _documents_sale_post_init(env):
    env["res.company"].search([("documents_sale_folder_id", "=", False)]).documents_sale_folder_id = env.ref("documents_sale_csen_oerp.document_sale_order_folder")
