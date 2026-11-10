# -*- coding: utf-8 -*-
# Module: Manufacturing & Job Work Management
# Description: Inherits Bill of Materials (BOM) to add BOM sequence number

from odoo import models, fields, api


class MrpBom(models.Model):
    _inherit = 'mrp.bom'

    # Auto generated BOM sequence number (e.g. BOM00001)
    bom_number = fields.Char(
        string='BOM Number',
        readonly=True,
        copy=False,
        default='New',
    )

    # Automatically set BOM Number using ir.sequence when creating new BOM
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('bom_number', 'New') == 'New':
                seq = self.env['ir.sequence'].next_by_code('mrp.bom.sequence')
                vals['bom_number'] = seq or 'New'
        return super(MrpBom, self).create(vals_list)
