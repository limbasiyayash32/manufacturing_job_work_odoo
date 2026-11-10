# -*- coding: utf-8 -*-
# Module: Manufacturing & Job Work Management
# Description: Custom extension for Manufacturing (MRP) orders

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    # Expected completion date for the manufacturing order
    expected_completion_date = fields.Date(
        string='Expected Completion Date',
        tracking=True,
        help='Target date to finish production',
    )

    # Link to Job Work orders if any work is outsourced
    job_work_order_ids = fields.One2many(
        'job.work.order',
        'production_id',
        string='Job Work Orders',
    )
    
    # Count of job work orders for the smart button
    job_work_count = fields.Integer(
        string='Job Work Count',
        compute='_compute_job_work_count',
    )

    # Warning flag if any component is out of stock
    has_stock_warning = fields.Boolean(
        string='Stock Shortage Warning',
        compute='_compute_has_stock_warning',
    )

    # Compute count of related Job Work Orders
    @api.depends('job_work_order_ids')
    def _compute_job_work_count(self):
        for record in self:
            record.job_work_count = len(record.job_work_order_ids)

    # Check if any raw material has less stock than required
    @api.depends('move_raw_ids', 'move_raw_ids.product_id', 'move_raw_ids.product_uom_qty')
    def _compute_has_stock_warning(self):
        for record in self:
            warning_found = False
            for line in record.move_raw_ids:
                if line.product_id:
                    # Check available quantity on hand
                    if line.product_id.qty_available < line.product_uom_qty:
                        warning_found = True
                        break
            record.has_stock_warning = warning_found

    # Smart button click to open related Job Work Orders
    def action_view_job_work_orders(self):
        self.ensure_one()
        action = {
            'name': _('Job Work Orders'),
            'type': 'ir.actions.act_window',
            'res_model': 'job.work.order',
            'view_mode': 'list,form',
            'domain': [('production_id', '=', self.id)],
            'context': {
                'default_production_id': self.id,
                'default_product_id': self.product_id.id,
                'default_quantity': self.product_qty,
            },
        }
        # If only one order exists, open it directly in form view
        if self.job_work_count == 1:
            action['view_mode'] = 'form'
            action['res_id'] = self.job_work_order_ids[0].id
        return action
