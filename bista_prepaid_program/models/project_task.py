# -*- coding: utf-8 -*-
from odoo import fields, models


class ProjectTaskType(models.Model):
    _inherit = 'project.task.type'

    is_proof_approved_stage = fields.Boolean(
        string='Proof Approved Stage',
        help="Moving a release proof task into this stage approves the proof and "
             "releases the manufacturing order to production.")


class ProjectTask(models.Model):
    _inherit = 'project.task'

    def write(self, vals):
        res = super().write(vals)
        if 'stage_id' in vals:
            for task in self.filtered(lambda t: t.stage_id.is_proof_approved_stage):
                order = task.sudo().sale_order_id
                if order.program_type == 'release':
                    order._release_set_proof_approved(source=task)
        return res
