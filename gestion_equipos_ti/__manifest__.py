{
    'name': 'Gestión de Equipos TI',
    'summary': 'Módulo para el manejo y control del área de TI.',
    'description': """
        <p><b>Gestión de Equipos de Tecnología de la Información (TI)</b></p>
        <p>Esta aplicación permite registrar, visualizar y administrar los equipos de cómputo
        de la organización, incluyendo su tipo, marca, estado y responsable asignado.</p>
    """,
    'author': 'Mateo Ramirez Alicardy',
    'website': 'https://www.viacotur.com',
    'category': 'IT/Assets',
    'version': '16.0.1.0.0',
    'depends': ['base', 'mail', 'maintenance', 'hr'],
    'data': [
        'security/ir.model.access.csv',
        'views/equipos_views.xml',
        'views/mantenimiento_ti_views.xml',
        'views/peticion_mantenimiento_views.xml',
        'views/configuracion_views.xml',
        'views/inventario_licencias_views.xml',
        'views/inventario_views.xml',
        'wizard/movimiento_toner_wizard_views.xml',
        'views/acta_entrega_report.xml',
        'views/report_acta_mantenimiento.xml',
        'views/dashboard_ti_view.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'gestion_equipos_ti/static/src/css/dashboard_ti.css',
        ],
    },
    'installable': True,
    'application': True,
    'license': 'LGPL-3',
}