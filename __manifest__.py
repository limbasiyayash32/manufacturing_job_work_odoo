{
    'name': 'Manufacturing & Job Work Management',
    'version': '18.0.1.0.0',
    'category': 'Manufacturing',
    'summary': 'Complete Manufacturing (MRP) and Job Work Management',
    'description': """
Manufacturing & Job Work Management
====================================
Comprehensive module for Manufacturing and Job Work management:

* Manufacturing Order Management (extends standard MRP)
* Bill of Materials (BOM) Management
* Work Center Management
* Manufacturing Operations Tracking
* Job Work Order Management
* Material Outward / Inward Tracking
* Scrap Management
* Manufacturing + Job Work Dashboard
* PDF Reports for all documents
    """,
    'author': 'Custom',
    'website': '',
    'license': 'LGPL-3',
    'depends': [
        'base',
        'product',
        'stock',
        'mrp',
    ],
    'data': [
        # Security
        'security/security.xml',
        'security/ir.model.access.csv',
        # Data
        'data/sequence_data.xml',
        'data/stock_location_data.xml',
        # Views - Manufacturing
        'views/mrp_production_views.xml',
        'views/mrp_bom_views.xml',
        'views/mrp_workcenter_views.xml',
        # Views - Job Work
        'views/job_work_order_views.xml',
        'views/job_work_outward_views.xml',
        'views/job_work_inward_views.xml',
        'views/job_work_scrap_views.xml',
        # Views - Dashboard & Menus
        'views/dashboard_views.xml',
        'views/menus.xml',
        # Reports
        'report/report_actions.xml',
        'report/report_templates.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'manufacturing_job_work/static/src/css/dashboard.css',
            'manufacturing_job_work/static/src/js/dashboard.js',
            'manufacturing_job_work/static/src/xml/dashboard.xml',
        ],
    },
    'installable': True,
    'application': True,
    'auto_install': False,
}
