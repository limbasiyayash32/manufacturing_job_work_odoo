# -*- coding: utf-8 -*-
# Module: Manufacturing & Job Work Management
# Description: Inherits Work Center to add daily working hours

from odoo import models, fields


class MrpWorkcenter(models.Model):
    _inherit = 'mrp.workcenter'

    # Daily working hours for this work center (default 8 hours)
    working_hours = fields.Float(
        string='Working Hours / Day',
        default=8.0,
        help='Normal productive working hours per day',
    )
