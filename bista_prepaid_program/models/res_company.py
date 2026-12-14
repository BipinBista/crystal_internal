# -*- coding: utf-8 -*-
from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    program_scrap_policy = fields.Selection(
        [('absorb', 'Absorbed by us (replace the component)'),
         ('charge', 'Charged to the program (reduces remaining quantity)')],
        string='Program Spoilage Policy', default='absorb', required=True,
        help="What happens when a held component is scrapped during a release.\n"
             "Absorbed: the program keeps its quantity and a replacement is moved "
             "from stock or purchased.\n"
             "Charged: the program's remaining quantity is reduced.")
