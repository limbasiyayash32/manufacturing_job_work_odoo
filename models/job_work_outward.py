# -*- coding: utf-8 -*-
# Module: Manufacturing & Job Work Management
# Model: Job Work Material Outward (job.work.outward)
# Description: Handles issuing raw materials to the job worker and reducing internal stock

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class JobWorkOutward(models.Model):
    _name = 'job.work.outward'
    _description = 'Job Work Material Outward'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    # ---------------------------------------------------------
    # Outward Header Fields
    # ---------------------------------------------------------
    name = fields.Char(
        string='Outward Number',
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
    delivery_date = fields.Date(
        string='Delivery Date',
        default=fields.Date.context_today,
        required=True,
        tracking=True,
    )
    location_id = fields.Many2one(
        'stock.location',
        string='Source Location',
        required=True,
        domain=[('usage', '=', 'internal')],
        help='Internal warehouse location where raw materials are stored',
    )
    location_dest_id = fields.Many2one(
        'stock.location',
        string='Job Worker Location',
        required=True,
        help='Location representing goods in custody of the job worker',
    )
    line_ids = fields.One2many(
        'job.work.outward.line',
        'outward_id',
        string='Outward Lines',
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
        'job_work_outward_id',
        string='Stock Moves',
    )

    # ---------------------------------------------------------
    # Default Values for Locations
    # ---------------------------------------------------------
    @api.model
    def default_get(self, fields_list):
        res = super(JobWorkOutward, self).default_get(fields_list)
        # Find default warehouse stock location
        warehouse = self.env['stock.warehouse'].search([
            ('company_id', '=', self.env.company.id)
        ], limit=1)
        if warehouse and 'location_id' in fields_list and not res.get('location_id'):
            res['location_id'] = warehouse.lot_stock_id.id

        # Find dedicated job worker location
        jw_loc = self.env.ref('manufacturing_job_work.stock_location_job_worker', raise_if_not_found=False)
        if jw_loc and 'location_dest_id' in fields_list and not res.get('location_dest_id'):
            res['location_dest_id'] = jw_loc.id
        return res

    # ---------------------------------------------------------
    # Auto-load components when Job Work Order is selected
    # ---------------------------------------------------------
    @api.onchange('job_work_order_id')
    def _onchange_job_work_order_id(self):
        if self.job_work_order_id and self.job_work_order_id.production_id:
            # If linked to a Manufacturing Order, load BOM components
            mo = self.job_work_order_id.production_id
            lines_data = []
            for raw_move in mo.move_raw_ids:
                lines_data.append((0, 0, {
                    'product_id': raw_move.product_id.id,
                    'quantity_sent': raw_move.product_uom_qty,
                    'uom_id': raw_move.product_uom.id,
                }))
            self.line_ids = lines_data

    # ---------------------------------------------------------
    # Create Override for Sequence
    # ---------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                seq = self.env['ir.sequence'].next_by_code('job.work.outward.sequence')
                vals['name'] = seq or 'New'
        return super(JobWorkOutward, self).create(vals_list)

    # ---------------------------------------------------------
    # Workflow Actions
    # ---------------------------------------------------------
    # Button: Confirm Outward
    def action_confirm(self):
        for record in self:
            if not record.line_ids:
                raise ValidationError(_('Please add at least one material line before confirming!'))
            for line in record.line_ids:
                if line.quantity_sent <= 0:
                    raise ValidationError(_('Quantity sent must be greater than 0 for %s!') % line.product_id.name)
            record.state = 'confirmed'

    # Button: Validate & Send Material (Creates stock movements)
    def action_done(self):
        for record in self:
            if record.state == 'done':
                continue
            if not record.line_ids:
                raise ValidationError(_('No material lines found to send!'))

            # Loop through lines and create stock movements
            for line in record.line_ids:
                if line.quantity_sent <= 0:
                    raise ValidationError(_('Sent quantity cannot be zero or negative!'))

                # Create standard Odoo stock move (Internal Stock -> Job Worker Location)
                move = self.env['stock.move'].create({
                    'name': f"{record.name}: {line.product_id.name}",
                    'product_id': line.product_id.id,
                    'product_uom_qty': line.quantity_sent,
                    'product_uom': line.uom_id.id,
                    'location_id': record.location_id.id,
                    'location_dest_id': record.location_dest_id.id,
                    'company_id': record.company_id.id,
                    'origin': record.name,
                    'job_work_outward_id': record.id,
                })
                # Confirm and validate stock move
                move._action_confirm()
                move._action_assign()
                move.quantity = line.quantity_sent
                move._action_done()

            record.state = 'done'

            # Auto-update status on parent Job Work Order
            if record.job_work_order_id.state in ('draft', 'sent'):
                record.job_work_order_id.action_material_sent()

    # Button: Cancel
    def action_cancel(self):
        for record in self:
            if record.state == 'done':
                raise UserError(_('Cannot cancel an outward shipment that has already been validated and posted!'))
            record.state = 'cancelled'

    # Button: Reset to Draft
    def action_draft(self):
        for record in self:
            record.state = 'draft'


class JobWorkOutwardLine(models.Model):
    _name = 'job.work.outward.line'
    _description = 'Job Work Outward Line'

    outward_id = fields.Many2one(
        'job.work.outward',
        string='Outward Reference',
        required=True,
        ondelete='cascade',
    )
    product_id = fields.Many2one(
        'product.product',
        string='Component Product',
        required=True,
    )
    quantity_sent = fields.Float(
        string='Quantity Sent',
        required=True,
        default=1.0,
        digits='Product Unit of Measure',
    )
    quantity_consumed = fields.Float(
        string='Quantity Consumed',
        default=0.0,
        digits='Product Unit of Measure',
    )
    quantity_returned = fields.Float(
        string='Quantity Returned',
        default=0.0,
        digits='Product Unit of Measure',
    )
    scrap_quantity = fields.Float(
        string='Scrap Quantity',
        default=0.0,
        digits='Product Unit of Measure',
    )
    remaining_quantity = fields.Float(
        string='Remaining Quantity',
        compute='_compute_remaining_quantity',
        digits='Product Unit of Measure',
        store=True,
    )
    uom_id = fields.Many2one(
        'uom.uom',
        string='Unit of Measure',
        required=True,
    )

    # When product is changed, set UoM
    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.uom_id = self.product_id.uom_id

    # Compute remaining quantity at job worker
    @api.depends('quantity_sent', 'quantity_consumed', 'quantity_returned', 'scrap_quantity')
    def _compute_remaining_quantity(self):
        for line in self:
            used_qty = line.quantity_consumed + line.quantity_returned + line.scrap_quantity
            if line.quantity_sent > used_qty:
                line.remaining_quantity = line.quantity_sent - used_qty
            else:
                line.remaining_quantity = 0.0
