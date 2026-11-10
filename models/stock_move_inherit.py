# -*- coding: utf-8 -*-
# Module: Manufacturing & Job Work Management
# Description: Inherits stock.move to calculate stock availability, shortage, and remaining quantity

from odoo import models, fields, api


class StockMove(models.Model):
    _inherit = 'stock.move'

    # Relation to Job Work Outward
    job_work_outward_id = fields.Many2one(
        'job.work.outward',
        string='Job Work Outward',
    )
    
    # Relation to Job Work Inward
    job_work_inward_id = fields.Many2one(
        'job.work.inward',
        string='Job Work Inward',
    )

    # Computed fields for raw material components on MO
    stock_available = fields.Float(
        string='Stock Available',
        compute='_compute_component_stock_details',
        digits='Product Unit of Measure',
        help='Current available stock on hand',
    )
    stock_shortage = fields.Float(
        string='Stock Shortage',
        compute='_compute_component_stock_details',
        digits='Product Unit of Measure',
        help='Quantity deficit if available stock is less than required',
    )
    remaining_qty = fields.Float(
        string='Remaining Qty',
        compute='_compute_component_stock_details',
        digits='Product Unit of Measure',
        help='Quantity still remaining to be consumed',
    )

    # Compute method to calculate stock available, shortage and remaining
    @api.depends('product_id', 'product_uom_qty', 'quantity')
    def _compute_component_stock_details(self):
        for line in self:
            if line.product_id:
                # Get available stock of the product
                available_stock = line.product_id.qty_available or 0.0
                line.stock_available = available_stock

                # Consumed quantity
                consumed_qty = line.quantity or 0.0

                # Calculate remaining needed quantity
                if line.product_uom_qty > consumed_qty:
                    line.remaining_qty = line.product_uom_qty - consumed_qty
                else:
                    line.remaining_qty = 0.0

                # Calculate shortage if available stock is less than required
                if line.product_uom_qty > available_stock:
                    line.stock_shortage = line.product_uom_qty - available_stock
                else:
                    line.stock_shortage = 0.0
            else:
                line.stock_available = 0.0
                line.stock_shortage = 0.0
                line.remaining_qty = 0.0
