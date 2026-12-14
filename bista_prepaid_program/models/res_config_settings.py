# -*- coding: utf-8 -*-
from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    program_scrap_policy = fields.Selection(
        related='company_id.program_scrap_policy', readonly=False)
