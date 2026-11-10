# -*- coding: utf-8 -*-
# Module: Manufacturing & Job Work Management
# Model: Job Work Material Inward (job.work.inward)
# Description: Handles receiving processed/finished items back from the job worker into internal stock

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class JobWorkInward(models.Model):
    _name = 'job.work.inward'
    _description = 'Job Work Material Inward'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    # ---------------------------------------------------------
    # Inward Header Fields
    # ---------------------------------------------------------
    name = fields.Char(
        string='Inward Number',
        required=True,
        copy=False,
        readonly=True,
        default='New',
        tracking=True,
    )
    job_work_order_id = fields.Many2one(
        'job.work.order',
        string='Job Work Order',
        required=True,
        tracking=True,
    )
    partner_id = fields.Many2one(
        'res.partner',
        string='Job Worker',
        related='job_work_order_id.partner_id',
        store=True,
        readonly=True,
    )
    date = fields.Date(
        string='Receipt Date',
        default=fields.Date.context_today,
        required=True,
        tracking=True,
    )
    location_id = fields.Many2one(
        'stock.location',
        string='Source Location (Job Worker)',
        required=True,
        help='Job worker subcontractor location where processing happened',
    )
    location_dest_id = fields.Many2one(
        'stock.location',
        string='Destination Location (Stock)',
        required=True,
        domain=[('usage', '=', 'internal')],
        help='Internal stock location receiving the goods',
    )
    line_ids = fields.One2many(
        'job.work.inward.line',
        'inward_id',
        string='Inward Lines',
    )
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('done', 'Done'),
        ('cancelled', 'Cancelled'),
    ], string='State', default='draft', required=True, tracking=True)

    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company,
        required=True,
    )
    stock_move_ids = fields.One2many(
        'stock.move',
        'job_work_inward_id',
        string='Stock Moves',
    )

    # ---------------------------------------------------------
    # Default Values for Locations
    # ---------------------------------------------------------
    @api.model
    def default_get(self, fields_list):
        res = super(JobWorkInward, self).default_get(fields_list)
        # Find default warehouse stock location
        warehouse = self.env['stock.warehouse'].search([
            ('company_id', '=', self.env.company.id)
        ], limit=1)
        if warehouse and 'location_dest_id' in fields_list and not res.get('location_dest_id'):
            res['location_dest_id'] = warehouse.lot_stock_id.id

        # Find dedicated job worker location
        jw_loc = self.env.ref('manufacturing_job_work.stock_location_job_worker', raise_if_not_found=False)
        if jw_loc and 'location_id' in fields_list and not res.get('location_id'):
            res['location_id'] = jw_loc.id
        return res

    # ---------------------------------------------------------
    # Auto-load finished product when Job Work Order is selected
    # ---------------------------------------------------------
    @api.onchange('job_work_order_id')
    def _onchange_job_work_order_id(self):
        if self.job_work_order_id:
            self.line_ids = [(0, 0, {
                'product_id': self.job_work_order_id.product_id.id,
                'quantity_received': self.job_work_order_id.quantity,
                'quantity_rejected': 0.0,
                'uom_id': self.job_work_order_id.uom_id.id,
            })]

    # ---------------------------------------------------------
    # Create Override for Sequence
    # ---------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                seq = self.env['ir.sequence'].next_by_code('job.work.inward.sequence')
                vals['name'] = seq or 'New'
        return super(JobWorkInward, self).create(vals_list)

    # ---------------------------------------------------------
    # Workflow Actions
    # ---------------------------------------------------------
    # Button: Confirm Inward
    def action_confirm(self):
        for record in self:
            if not record.line_ids:
                raise ValidationError(_('Please add at least one line before confirming!'))
            for line in record.line_ids:
                if line.quantity_received <= 0:
                    raise ValidationError(_('Received quantity must be greater than 0!'))
                if line.quantity_rejected > line.quantity_received:
                    raise ValidationError(_('Rejected quantity cannot exceed received quantity!'))
            record.state = 'confirmed'

    # Button: Receive Goods & Update Stock
    def action_done(self):
        for record in self:
            if record.state == 'done':
                continue
            if not record.line_ids:
                raise ValidationError(_('No inward lines found to process!'))

            # Process stock movements
            for line in record.line_ids:
                # 1. Move Accepted items to Internal Warehouse
                if line.quantity_accepted > 0:
                    move = self.env['stock.move'].create({
                        'name': f"{record.name}: {line.product_id.name}",
                        'product_id': line.product_id.id,
                        'product_uom_qty': line.quantity_accepted,
                        'product_uom': line.uom_id.id,
                        'location_id': record.location_id.id,
                        'location_dest_id': record.location_dest_id.id,
                        'company_id': record.company_id.id,
                        'origin': record.name,
                        'job_work_inward_id': record.id,
                    })
                    move._action_confirm()
                    move._action_assign()
                    move.quantity = line.quantity_accepted
                    move._action_done()

                # 2. Move Rejected items to Scrap Location (if any)
                if line.quantity_rejected > 0:
                    scrap_loc = self.env['stock.location'].search([
                        ('scrap_location', '=', True),
                        ('company_id', 'in', [False, record.company_id.id])
                    ], limit=1)
                    if scrap_loc:
                        move_rej = self.env['stock.move'].create({
                            'name': f"{record.name} (Rejected): {line.product_id.name}",
                            'product_id': line.product_id.id,
                            'product_uom_qty': line.quantity_rejected,
                            'product_uom': line.uom_id.id,
                            'location_id': record.location_id.id,
                            'location_dest_id': scrap_loc.id,
                            'company_id': record.company_id.id,
                            'origin': f"{record.name}-REJECTED",
                            'job_work_inward_id': record.id,
                        })
                        move_rej._action_confirm()
                        move_rej._action_assign()
                        move_rej.quantity = line.quantity_rejected
                        move_rej._action_done()

            record.state = 'done'

            # Auto-update status on parent Job Work Order
            if record.job_work_order_id.state in ('draft', 'sent', 'material_sent', 'in_process'):
                record.job_work_order_id.action_material_received()

    # Button: Cancel
    def action_cancel(self):
        for record in self:
            if record.state == 'done':
                raise UserError(_('Cannot cancel an inward receipt that has already been validated!'))
            record.state = 'cancelled'

    # Button: Reset to Draft
    def action_draft(self):
        for record in self:
            record.state = 'draft'


class JobWorkInwardLine(models.Model):
    _name = 'job.work.inward.line'
    _description = 'Job Work Inward Line'

    inward_id = fields.Many2one(
        'job.work.inward',
        string='Inward Reference',
        required=True,
        ondelete='cascade',
    )
    product_id = fields.Many2one(
        'product.product',
        string='Finished Product',
        required=True,
    )
    quantity_received = fields.Float(
        string='Quantity Received',
        required=True,
        default=1.0,
        digits='Product Unit of Measure',
    )
    quantity_rejected = fields.Float(
        string='Quantity Rejected',
        default=0.0,
        digits='Product Unit of Measure',
    )
    quantity_accepted = fields.Float(
        string='Quantity Accepted',
        compute='_compute_quantity_accepted',
        store=True,
        digits='Product Unit of Measure',
    )
    uom_id = fields.Many2one(
        'uom.uom',
        string='Unit of Measure',
        required=True,
    )

    # Set UoM on product change
    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.uom_id = self.product_id.uom_id

    # Compute accepted quantity = received - rejected
    @api.depends('quantity_received', 'quantity_rejected')
    def _compute_quantity_accepted(self):
        for line in self:
            if line.quantity_received > line.quantity_rejected:
                line.quantity_accepted = line.quantity_received - line.quantity_rejected
            else:
                line.quantity_accepted = 0.0
