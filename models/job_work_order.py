# -*- coding: utf-8 -*-
# Module: Manufacturing & Job Work Management
# Model: Job Work Order (job.work.order)
# Description: Main model to track outsourced job work processes

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class JobWorkOrder(models.Model):
    _name = 'job.work.order'
    _description = 'Job Work Order'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    # ---------------------------------------------------------
    # Basic Information Fields
    # ---------------------------------------------------------
    name = fields.Char(
        string='Job Work Number',
        required=True,
        copy=False,
        readonly=True,
        default='New',
        tracking=True,
    )
    partner_id = fields.Many2one(
        'res.partner',
        string='Job Worker / Subcontractor',
        required=True,
        tracking=True,
        help='Select the external vendor or job worker',
    )
    product_id = fields.Many2one(
        'product.product',
        string='Product',
        required=True,
        tracking=True,
        help='Product to be processed or manufactured',
    )
    quantity = fields.Float(
        string='Quantity',
        required=True,
        default=1.0,
        digits='Product Unit of Measure',
        tracking=True,
    )
    uom_id = fields.Many2one(
        'uom.uom',
        string='Unit of Measure',
        required=True,
        tracking=True,
    )
    production_id = fields.Many2one(
        'mrp.production',
        string='Manufacturing Order',
        tracking=True,
        help='Link to the related Manufacturing Order (Optional)',
    )
    source_document = fields.Char(
        string='Source Document',
        help='Reference document number (e.g. Sales Order, MO reference)',
    )
    job_work_date = fields.Date(
        string='Job Work Date',
        default=fields.Date.context_today,
        required=True,
        tracking=True,
    )
    expected_return_date = fields.Date(
        string='Expected Return Date',
        tracking=True,
    )
    actual_return_date = fields.Date(
        string='Actual Return Date',
        tracking=True,
    )
    user_id = fields.Many2one(
        'res.users',
        string='Responsible User',
        default=lambda self: self.env.user,
        tracking=True,
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company,
        required=True,
    )
    notes = fields.Html(
        string='Notes & Instructions',
        help='Special instructions or specifications for the job worker',
    )

    # ---------------------------------------------------------
    # Order Lifecycle State
    # ---------------------------------------------------------
    state = fields.Selection([
        ('draft', 'Draft'),
        ('sent', 'Sent'),
        ('material_sent', 'Material Sent'),
        ('in_process', 'In Process'),
        ('material_received', 'Material Received'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ], string='State', default='draft', required=True, tracking=True)

    # ---------------------------------------------------------
    # Related One2many Links & Stat Counters
    # ---------------------------------------------------------
    outward_ids = fields.One2many(
        'job.work.outward',
        'job_work_order_id',
        string='Outward Records',
    )
    outward_count = fields.Integer(
        string='Outward Count',
        compute='_compute_document_counts',
    )
    inward_ids = fields.One2many(
        'job.work.inward',
        'job_work_order_id',
        string='Inward Records',
    )
    inward_count = fields.Integer(
        string='Inward Count',
        compute='_compute_document_counts',
    )
    scrap_ids = fields.One2many(
        'job.work.scrap',
        'job_work_order_id',
        string='Scrap Records',
    )
    scrap_count = fields.Integer(
        string='Scrap Count',
        compute='_compute_document_counts',
    )

    # Quantities tracking
    total_qty_sent = fields.Float(
        string='Total Sent',
        compute='_compute_total_quantities',
        digits='Product Unit of Measure',
    )
    total_qty_received = fields.Float(
        string='Total Received',
        compute='_compute_total_quantities',
        digits='Product Unit of Measure',
    )
    scrap_quantity = fields.Float(
        string='Total Scrap',
        compute='_compute_total_quantities',
        digits='Product Unit of Measure',
    )

    # ---------------------------------------------------------
    # Validation Constraints
    # ---------------------------------------------------------
    @api.constrains('quantity')
    def _check_order_quantity(self):
        for record in self:
            if record.quantity <= 0:
                raise ValidationError(_('Job work quantity must be greater than 0!'))

    # ---------------------------------------------------------
    # Onchange Methods
    # ---------------------------------------------------------
    # When product is selected, auto-set its Unit of Measure
    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.uom_id = self.product_id.uom_id

    # When Manufacturing Order is selected, auto-populate details
    @api.onchange('production_id')
    def _onchange_production_id(self):
        if self.production_id:
            if not self.product_id:
                self.product_id = self.production_id.product_id
                self.uom_id = self.production_id.product_uom_id
                self.quantity = self.production_id.product_qty
            if not self.source_document:
                self.source_document = self.production_id.name

    # ---------------------------------------------------------
    # Compute Methods
    # ---------------------------------------------------------
    # Compute counts of outward, inward and scrap records for smart buttons
    @api.depends('outward_ids', 'inward_ids', 'scrap_ids')
    def _compute_document_counts(self):
        for record in self:
            record.outward_count = len(record.outward_ids)
            record.inward_count = len(record.inward_ids)
            record.scrap_count = len(record.scrap_ids)

    # Compute total sent, received, and scrap quantities
    @api.depends('outward_ids.state', 'outward_ids.line_ids.quantity_sent',
                 'inward_ids.state', 'inward_ids.line_ids.quantity_accepted',
                 'scrap_ids.state', 'scrap_ids.scrap_quantity')
    def _compute_total_quantities(self):
        for record in self:
            # Calculate total material sent
            sent = 0.0
            for out in record.outward_ids:
                if out.state == 'done':
                    for line in out.line_ids:
                        sent += line.quantity_sent
            record.total_qty_sent = sent

            # Calculate total material received
            received = 0.0
            for in_rec in record.inward_ids:
                if in_rec.state == 'done':
                    for line in in_rec.line_ids:
                        received += line.quantity_accepted
            record.total_qty_received = received

            # Calculate total scrap
            scrap = 0.0
            for sc in record.scrap_ids:
                if sc.state == 'done':
                    scrap += sc.scrap_quantity
            record.scrap_quantity = scrap

    # ---------------------------------------------------------
    # ORM Create Override for Sequence Number
    # ---------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                # Fetch next number from sequence JW00001
                seq = self.env['ir.sequence'].next_by_code('job.work.order.sequence')
                vals['name'] = seq or 'New'
        return super(JobWorkOrder, self).create(vals_list)

    # ---------------------------------------------------------
    # Workflow Button Actions
    # ---------------------------------------------------------
    # Button: Mark as Sent
    def action_send(self):
        for record in self:
            if record.state != 'draft':
                raise UserError(_('Only draft orders can be marked as Sent!'))
            record.state = 'sent'

    # Button: Material Sent
    def action_material_sent(self):
        for record in self:
            record.state = 'material_sent'

    # Button: In Process
    def action_in_process(self):
        for record in self:
            record.state = 'in_process'

    # Button: Material Received
    def action_material_received(self):
        for record in self:
            record.state = 'material_received'
            if not record.actual_return_date:
                record.actual_return_date = fields.Date.context_today(self)

    # Button: Complete
    def action_complete(self):
        for record in self:
            if record.state == 'cancelled':
                raise UserError(_('Cannot complete a cancelled order!'))
            # Check if any inward goods were received
            if record.inward_count == 0 and record.state not in ('material_received', 'in_process'):
                raise ValidationError(_('Please receive the material before completing the Job Work Order!'))
            record.state = 'completed'
            if not record.actual_return_date:
                record.actual_return_date = fields.Date.context_today(self)

    # Button: Cancel
    def action_cancel(self):
        for record in self:
            if record.state == 'completed':
                raise UserError(_('You cannot cancel an order that is already completed!'))
            record.state = 'cancelled'

    # Button: Set back to Draft
    def action_draft(self):
        for record in self:
            record.state = 'draft'

    # ---------------------------------------------------------
    # Smart Button Actions
    # ---------------------------------------------------------
    def action_view_outward(self):
        self.ensure_one()
        return {
            'name': _('Material Outward'),
            'type': 'ir.actions.act_window',
            'res_model': 'job.work.outward',
            'view_mode': 'list,form',
            'domain': [('job_work_order_id', '=', self.id)],
            'context': {
                'default_job_work_order_id': self.id,
                'default_partner_id': self.partner_id.id,
            },
        }

    def action_view_inward(self):
        self.ensure_one()
        return {
            'name': _('Material Inward'),
            'type': 'ir.actions.act_window',
            'res_model': 'job.work.inward',
            'view_mode': 'list,form',
            'domain': [('job_work_order_id', '=', self.id)],
            'context': {
                'default_job_work_order_id': self.id,
                'default_partner_id': self.partner_id.id,
            },
        }

    def action_view_scrap(self):
        self.ensure_one()
        return {
            'name': _('Scrap Records'),
            'type': 'ir.actions.act_window',
            'res_model': 'job.work.scrap',
            'view_mode': 'list,form',
            'domain': [('job_work_order_id', '=', self.id)],
            'context': {
                'default_job_work_order_id': self.id,
            },
        }

    def action_view_mo(self):
        self.ensure_one()
        if not self.production_id:
            raise UserError(_('No linked Manufacturing Order found.'))
        return {
            'name': _('Manufacturing Order'),
            'type': 'ir.actions.act_window',
            'res_model': 'mrp.production',
            'res_id': self.production_id.id,
            'view_mode': 'form',
            'target': 'current',
        }

    # ---------------------------------------------------------
    # Dashboard Data Method
    # ---------------------------------------------------------
    @api.model
    def get_dashboard_data(self):
        """Returns statistics counts for the dashboard cards"""
        mrp_model = self.env['mrp.production']
        outward_model = self.env['job.work.outward']
        inward_model = self.env['job.work.inward']
        scrap_model = self.env['job.work.scrap']

        # Manufacturing order statistics
        total_mo = mrp_model.search_count([])
        draft_mo = mrp_model.search_count([('state', '=', 'draft')])
        progress_mo = mrp_model.search_count([('state', 'in', ['confirmed', 'progress', 'to_close'])])
        done_mo = mrp_model.search_count([('state', '=', 'done')])
        cancel_mo = mrp_model.search_count([('state', '=', 'cancel')])

        # Job work statistics
        total_jw = self.search_count([])
        draft_jw = self.search_count([('state', '=', 'draft')])
        progress_jw = self.search_count([('state', 'in', ['sent', 'material_sent', 'in_process', 'material_received'])])
        completed_jw = self.search_count([('state', '=', 'completed')])
        cancelled_jw = self.search_count([('state', '=', 'cancelled')])

        # Movement counts
        material_sent_count = outward_model.search_count([('state', '=', 'done')])
        material_received_count = inward_model.search_count([('state', '=', 'done')])

        # Total scrap quantity
        scrap_records = scrap_model.search([('state', '=', 'done')])
        total_scrap_qty = sum(scrap_records.mapped('scrap_quantity'))

        # Recent 5 job work orders for table
        recent_jw = self.search_read(
            [],
            ['name', 'partner_id', 'product_id', 'quantity', 'uom_id', 'state', 'job_work_date'],
            limit=5,
            order='id desc',
        )

        # Recent 5 manufacturing orders for table
        recent_mo = mrp_model.search_read(
            [],
            ['name', 'product_id', 'product_qty', 'product_uom_id', 'state', 'date_start'],
            limit=5,
            order='id desc',
        )

        return {
            'total_mo': total_mo,
            'draft_mo': draft_mo,
            'progress_mo': progress_mo,
            'done_mo': done_mo,
            'cancel_mo': cancel_mo,
            'total_jw': total_jw,
            'draft_jw': draft_jw,
            'progress_jw': progress_jw,
            'completed_jw': completed_jw,
            'cancelled_jw': cancelled_jw,
            'material_sent_count': material_sent_count,
            'material_received_count': material_received_count,
            'total_scrap_qty': total_scrap_qty,
            'recent_jw': recent_jw,
            'recent_mo': recent_mo,
        }
