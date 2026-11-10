# -*- coding: utf-8 -*-
# Module: Manufacturing & Job Work Management
# Model: Job Work Scrap (job.work.scrap)
# Description: Allows reporting and tracking defective or scrapped material during job work

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class JobWorkScrap(models.Model):
    _name = 'job.work.scrap'
    _description = 'Job Work Scrap'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    # ---------------------------------------------------------
    # Scrap Header Fields
    # ---------------------------------------------------------
    name = fields.Char(
        string='Scrap Number',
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
    product_id = fields.Many2one(
        'product.product',
        string='Scrapped Product',
        required=True,
        tracking=True,
    )
    scrap_quantity = fields.Float(
        string='Scrap Quantity',
        required=True,
        default=1.0,
        digits='Product Unit of Measure',
        tracking=True,
    )
    uom_id = fields.Many2one(
        'uom.uom',
        string='Unit of Measure',
        required=True,
    )
    scrap_reason = fields.Text(
        string='Scrap Reason',
        required=True,
        help='Reason why the material was rejected or damaged',
    )
    date = fields.Date(
        string='Scrap Date',
        default=fields.Date.context_today,
        required=True,
        tracking=True,
    )
    user_id = fields.Many2one(
        'res.users',
        string='Responsible User',
        default=lambda self: self.env.user,
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company,
        required=True,
    )
    location_id = fields.Many2one(
        'stock.location',
        string='Source Location',
        required=True,
        help='Location where scrap was generated (Job Worker Location)',
    )
    scrap_location_id = fields.Many2one(
        'stock.location',
        string='Scrap Location',
        required=True,
        domain=[('scrap_location', '=', True)],
        help='Virtual scrap destination location',
    )
    state = fields.Selection([
        ('draft', 'Draft'),
        ('done', 'Done'),
        ('cancelled', 'Cancelled'),
    ], string='State', default='draft', required=True, tracking=True)

    stock_move_id = fields.Many2one(
        'stock.move',
        string='Scrap Stock Move',
        readonly=True,
    )

    # ---------------------------------------------------------
    # Default Values for Locations
    # ---------------------------------------------------------
    @api.model
    def default_get(self, fields_list):
        res = super(JobWorkScrap, self).default_get(fields_list)
        # Job worker location
        jw_loc = self.env.ref('manufacturing_job_work.stock_location_job_worker', raise_if_not_found=False)
        if jw_loc and 'location_id' in fields_list and not res.get('location_id'):
            res['location_id'] = jw_loc.id

        # Scrap location
        scrap_loc = self.env['stock.location'].search([
            ('scrap_location', '=', True),
            ('company_id', 'in', [False, self.env.company.id])
        ], limit=1)
        if scrap_loc and 'scrap_location_id' in fields_list and not res.get('scrap_location_id'):
            res['scrap_location_id'] = scrap_loc.id
        return res

    # ---------------------------------------------------------
    # Auto-set UoM on product change
    # ---------------------------------------------------------
    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.uom_id = self.product_id.uom_id

    # ---------------------------------------------------------
    # Validation constraint for scrap quantity
    # ---------------------------------------------------------
    @api.constrains('scrap_quantity')
    def _check_scrap_quantity(self):
        for record in self:
            if record.scrap_quantity <= 0:
                raise ValidationError(_('Scrap quantity must be greater than 0!'))

    # ---------------------------------------------------------
    # Sequence generation on create
    # ---------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                seq = self.env['ir.sequence'].next_by_code('job.work.scrap.sequence')
                vals['name'] = seq or 'New'
        return super(JobWorkScrap, self).create(vals_list)

    # ---------------------------------------------------------
    # Workflow Actions
    # ---------------------------------------------------------
    # Button: Validate Scrap & Create Stock Movement
    def action_validate(self):
        for record in self:
            if record.state == 'done':
                continue
            if record.scrap_quantity <= 0:
                raise ValidationError(_('Scrap quantity must be greater than 0!'))

            # Create stock movement to scrap location
            move = self.env['stock.move'].create({
                'name': f"Scrap: {record.name} - {record.product_id.name}",
                'product_id': record.product_id.id,
                'product_uom_qty': record.scrap_quantity,
                'product_uom': record.uom_id.id,
                'location_id': record.location_id.id,
                'location_dest_id': record.scrap_location_id.id,
                'company_id': record.company_id.id,
                'origin': record.name,
                'scrapped': True,
            })
            move._action_confirm()
            move._action_assign()
            move.quantity = record.scrap_quantity
            move._action_done()

            record.stock_move_id = move.id
            record.state = 'done'

    # Button: Cancel
    def action_cancel(self):
        for record in self:
            if record.state == 'done':
                raise UserError(_('You cannot cancel a validated scrap entry!'))
            record.state = 'cancelled'

    # Button: Reset to Draft
    def action_draft(self):
        for record in self:
            record.state = 'draft'
