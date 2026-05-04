from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from datetime import timedelta
import logging
import base64
import csv
from io import StringIO


_logger = logging.getLogger(__name__)


class Equipos(models.Model):
    _name = 'gestion.equipo'
    _description = 'Equipos de TI'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'codigo_interno, numero_serie'

    # -------------------------------------------------------------------------
    # CAMPOS BÁSICOS
    # -------------------------------------------------------------------------
    numero_serie = fields.Char('Número de Serie', tracking=True)

    marca_id = fields.Many2one(
        'gestion.marca_equipo',
        string='Marca de Equipo',
        tracking=True,
    )

    modelo = fields.Char('Modelo', tracking=True)
    procesador = fields.Char('Procesador', tracking=True)

    ram = fields.Selection(
        [
            ('4', '4 GB'),
            ('8', '8 GB'),
            ('12', '12 GB'),
            ('16', '16 GB'),
            ('24', '24 GB'),
            ('32', '32 GB'),
            ('64', '64 GB'),
            ('128', '128 GB'),
        ],
        string='RAM',
        tracking=True,
    )

    equipo_antiguedad = fields.Boolean(
        string='¿Equipo nuevo?',
        default=False,
        tracking=True,
    )

    tipo_mantenimiento_id = fields.Many2one(
        'gestion.tipo_mantenimiento',
        string='Tipo Mantenimiento',
        tracking=True,
    )

    disco = fields.Selection(
        [
            ('m2', 'M.2'),
            ('ssd', 'SSD'),
            ('hdd', 'HDD'),
        ],
        string='Disco',
        tracking=True,
    )

    tamano_disco_id = fields.Many2one(
        'gestion.tamano_disco',
        string='Tamaño de Disco',
        tracking=True,
    )

    mac = fields.Char('Dirección MAC', tracking=True)
    fecha_acta = fields.Date('Fecha Acta', tracking=True)

    estado_id = fields.Many2one(
        'gestion.estado_equipo',
        string='Estado de Equipo',
        tracking=True,
        default=lambda self: self.env['gestion.estado_equipo'].search(
            [('name', '=', 'Disponible')], limit=1
        ),
    )

    empleado_id = fields.Many2one(
        'hr.employee',
        string='Empleado Asignado',
        tracking=True,
    )

    observaciones = fields.Text('Observaciones')

    imagen = fields.Binary(
        string='Imagen del Equipo',
        attachment=True,
    )

    # -------------------------------------------------------------------------
    # RELACIONES
    # -------------------------------------------------------------------------
    asignacion_ids = fields.One2many(
        'gestion.asignacion',
        'equipo_id',
        string='Asignaciones',
    )

    total_asignaciones = fields.Integer(
        string='Total de Asignaciones',
        compute='_compute_total_asignaciones',
        store=True,
    )

    fecha_ultimo_mantenimiento = fields.Date(
        string='Último mantenimiento',
        tracking=True,
    )

    proxima_fecha_mantenimiento = fields.Date(
        string='Próximo mantenimiento',
        compute='_compute_proxima_fecha_mantenimiento',
        store=True,
    )

    tipo_equipo_id = fields.Many2one(
        'gestion.tipo_equipo',
        string='Tipo de Equipo',
        required=True,
        tracking=True,
    )

    inventario_ids = fields.Many2many(
        'inventarios.inventario',
        string='Inventarios Asignados',
        tracking=True,
        domain="""
            [
                ('estado', '=', 'disponible'),
                ('activo', '=', True),
                '|',
                    '&', ('es_toner', '=', True), ('cantidad', '>', 0),
                    '&', ('es_toner', '=', False), ('cantidad_inventario', '>', 0)
            ]
        """,
    )

    licencia_ids = fields.One2many(
        'gestion.licencia',
        'equipo_id',
        string='Licencias',
    )

    asignacion_periferico_ids = fields.One2many(
        'inventarios.asignacion_periferico',
        'equipo_id',
        string='Periféricos asignados',
    )

    # -------------------------------------------------------------------------
    # MANTENIMIENTO / CREDENCIALES
    # -------------------------------------------------------------------------
    frecuencia_mantenimiento = fields.Selection(
        [
            ('mensual', 'Mensual'),
            ('trimestral', 'Trimestral'),
            ('semestral', 'Semestral'),
            ('anual', 'Anual'),
            ('manual', 'Manual'),
        ],
        string='Frecuencia de Mantenimiento',
        tracking=True,
        compute='_compute_frecuencia_mantenimiento',
        store=True,
        readonly=True,
    )

    usuario_so = fields.Char('Usuario SO')
    contrasena_so = fields.Char('Contraseña SO')

    employee_signature = fields.Binary(
        string='Firma Empleado',
        attachment=True,
        help='Firma de aceptación del equipo',
    )

    # -------------------------------------------------------------------------
    # CÓDIGOS / ARCHIVOS
    # -------------------------------------------------------------------------
    codigo_interno = fields.Char(
        string='Código Interno',
        readonly=True,
        copy=False,
        tracking=True,
    )

    numero_acta_entrega = fields.Char(
        string='Número Acta Entrega',
        copy=False,
        tracking=True,
        readonly=True,
    )

    hardware_csv = fields.Binary(
        string='Archivo CSV Hardware',
        help='Archivo CSV exportado del equipo para autocompletar datos',
    )

    hardware_filename = fields.Char(
        string='Nombre archivo CSV',
    )

    # -------------------------------------------------------------------------
    # SQL CONSTRAINTS
    # -------------------------------------------------------------------------
    _sql_constraints = [
        (
            'codigo_interno_unique',
            'unique(codigo_interno)',
            'El código interno de equipo debe ser único.',
        ),
    ]

    # -------------------------------------------------------------------------
    # COMPUTES
    # -------------------------------------------------------------------------
    @api.depends('equipo_antiguedad', 'tipo_equipo_id', 'tipo_equipo_id.frecuencia_mantenimiento')
    def _compute_frecuencia_mantenimiento(self):
        for rec in self:
            if rec.equipo_antiguedad:
                rec.frecuencia_mantenimiento = 'anual'
            elif rec.tipo_equipo_id:
                rec.frecuencia_mantenimiento = rec.tipo_equipo_id.frecuencia_mantenimiento
            else:
                rec.frecuencia_mantenimiento = 'manual'

    @api.depends('asignacion_ids')
    def _compute_total_asignaciones(self):
        for equipo in self:
            equipo.total_asignaciones = len(equipo.asignacion_ids)

    @api.depends('fecha_ultimo_mantenimiento', 'frecuencia_mantenimiento')
    def _compute_proxima_fecha_mantenimiento(self):
        for rec in self:
            if rec.fecha_ultimo_mantenimiento and rec.frecuencia_mantenimiento:
                rec.proxima_fecha_mantenimiento = rec._calcular_fecha_prevista(
                    rec.fecha_ultimo_mantenimiento,
                    rec.frecuencia_mantenimiento,
                )
            else:
                rec.proxima_fecha_mantenimiento = False

    # -------------------------------------------------------------------------
    # CONSTRAINTS
    # -------------------------------------------------------------------------
    @api.constrains('fecha_ultimo_mantenimiento', 'proxima_fecha_mantenimiento')
    def _check_fechas_mantenimiento(self):
        for rec in self:
            if (
                rec.fecha_ultimo_mantenimiento
                and rec.proxima_fecha_mantenimiento
                and rec.proxima_fecha_mantenimiento < rec.fecha_ultimo_mantenimiento
            ):
                raise ValidationError(
                    _('La próxima fecha de mantenimiento no puede ser anterior al último mantenimiento.')
                )

    # -------------------------------------------------------------------------
    # CREATE
    # -------------------------------------------------------------------------
    @api.model
    def create(self, vals):
        equipo = super().create(vals)

        if equipo.tipo_equipo_id and not equipo.codigo_interno:
            codigo = self.env['gestion.formato_control'].generar_codigo_para_equipo(
                equipo.tipo_equipo_id.id
            )
            if codigo:
                equipo.codigo_interno = codigo

        if (vals.get('empleado_id') or equipo.empleado_id) and not equipo.numero_acta_entrega:
            codigo_acta = self.env['gestion.formato_control'].generar_codigo_para_acta_entrega()
            if codigo_acta:
                equipo.numero_acta_entrega = codigo_acta

        if equipo.numero_serie:
            equipo._crear_mantenimiento_preventivo()

        return equipo

    # -------------------------------------------------------------------------
    # WRITE
    # -------------------------------------------------------------------------
    def write(self, vals):
        old_inventarios_por_equipo = {
            equipo.id: set(equipo.inventario_ids.ids) for equipo in self
        }

        res = super().write(vals)

        Inventario = self.env['inventarios.inventario']

        for equipo in self:
            old_ids = old_inventarios_por_equipo.get(equipo.id, set())
            new_ids = set(equipo.inventario_ids.ids)
            ids_desasignados = list(old_ids - new_ids)
            ids_asignados = list(new_ids - old_ids)

            if ids_desasignados:
                inventarios_a_liberar = Inventario.browse(ids_desasignados)
                inventarios_a_liberar.write({'estado': 'disponible'})

            if ids_asignados:
                inventarios_a_asignar = Inventario.browse(ids_asignados)
                inventarios_a_asignar.write({'estado': 'asignado'})

        if 'numero_serie' in vals:
            for equipo in self:
                if equipo.numero_serie:
                    existing = self.env['gestion.mantenimiento_ti'].search([
                        ('equipo_id', '=', equipo.id),
                        ('tipo_mantenimiento', '=', 'preventivo'),
                    ], limit=1)
                    if not existing:
                        equipo._crear_mantenimiento_preventivo()

        if 'empleado_id' in vals:
            for equipo in self:
                if vals.get('empleado_id') and not equipo.numero_acta_entrega:
                    codigo_acta = self.env['gestion.formato_control'].generar_codigo_para_acta_entrega()
                    if codigo_acta:
                        equipo.numero_acta_entrega = codigo_acta

        return res

    # -------------------------------------------------------------------------
    # LÓGICA MANTENIMIENTO
    # -------------------------------------------------------------------------
    def _crear_mantenimiento_preventivo(self):
        self.ensure_one()

        estado_nuevo = self.env['gestion.estado_mantenimiento'].search(
            [('name', '=', 'Nuevo')],
            limit=1
        )

        frecuencia = self.frecuencia_mantenimiento or 'manual'
        fecha_base = self.fecha_ultimo_mantenimiento or fields.Date.context_today(self)
        fecha_prevista = self._calcular_fecha_prevista(fecha_base, frecuencia)

        self.env['gestion.mantenimiento_ti'].create({
            'name': f'Mantenimiento preventivo {self.display_name}',
            'equipo_id': self.id,
            'tipo_mantenimiento': 'preventivo',
            'frecuencia': frecuencia,
            'fecha_solicitud': fields.Date.context_today(self),
            'fecha_prevista': fecha_prevista,
            'estado_mantenimiento_id': estado_nuevo.id if estado_nuevo else False,
        })

    # -------------------------------------------------------------------------
    # UTILIDADES
    # -------------------------------------------------------------------------
    def _calcular_fecha_prevista(self, fecha_solicitud, frecuencia):
        frecuencias = {
            'anual': 365,
            'semestral': 180,
            'trimestral': 90,
            'mensual': 30,
            'manual': 0,
        }
        dias = frecuencias.get(frecuencia, 0)

        if dias:
            return fields.Date.from_string(fecha_solicitud) + timedelta(days=dias)
        return fecha_solicitud

    @api.onchange('inventario_ids')
    def _onchange_asignar_inventarios(self):
        for inv in self.inventario_ids:
            if inv.estado == 'disponible':
                inv.estado = 'asignado'

    def name_get(self):
        result = []
        for record in self:
            serial = record.numero_serie or 'Sin Serial'
            empleado = record.empleado_id.name if record.empleado_id else ''
            nombre = f"{serial} - {empleado}" if empleado else serial
            result.append((record.id, nombre))
        return result

    # -------------------------------------------------------------------------
    # ACCIONES
    # -------------------------------------------------------------------------
    def action_imprimir_acta(self):
        for equipo in self:
            asignacion_activa = equipo.asignacion_ids.filtered(
                lambda x: x.estado == 'asignado'
            )[:1]

            if not asignacion_activa:
                raise UserError(_('No hay una asignación activa para generar el acta de este equipo.'))

            if not equipo.empleado_id:
                raise UserError(_('El equipo no tiene un empleado asignado. Verifica la asignación.'))

            if not equipo.numero_acta_entrega:
                codigo_acta = self.env['gestion.formato_control'].generar_codigo_para_acta_entrega()
                if not codigo_acta:
                    raise UserError(
                        _('No existe un formato de control activo para acta de entrega.')
                    )
                equipo.numero_acta_entrega = codigo_acta

        return self.env.ref('gestion_equipos_ti.report_acta_entrega').report_action(self)

    def action_cargar_desde_csv(self):
        for equipo in self:
            if not equipo.hardware_csv:
                raise UserError(_('Debe adjuntar un archivo CSV antes de ejecutar esta acción.'))

            data = base64.b64decode(equipo.hardware_csv)
            text = data.decode('utf-8', errors='ignore')
            reader = csv.reader(StringIO(text))
            info = {}

            for row in reader:
                if len(row) >= 2:
                    raw_key = row[0].strip()
                    raw_val = row[1].strip()
                    key = raw_key.strip().strip(' "\':').lower()
                    value = raw_val.strip(' "')
                    info[key] = value

            _logger.info("=== CLAVES CSV EQUIPO %s === %s", equipo.id, list(info.keys()))

            serie_key = next(
                (
                    k for k in info.keys()
                    if 'nmero de serie del producto' in k
                    or 'nmero de serie de la placa base' in k
                ),
                None,
            )
            if serie_key:
                equipo.numero_serie = info[serie_key]

            procesador = info.get('processor version')
            if procesador:
                equipo.procesador = procesador

            mem_total = info.get('tamao de memoria total')
            if mem_total:
                ram_gb = mem_total.split()[0]
                if ram_gb in dict(self._fields['ram'].selection):
                    equipo.ram = ram_gb

            mac_key = next(
                (k for k in info.keys() if 'direccin mac' in k),
                None,
            )
            if mac_key:
                equipo.mac = info[mac_key]

            fabricante = info.get('fabricante del sistema')
            modelo_prod = info.get('nombre del producto')

            if fabricante:
                Marca = self.env['gestion.marca_equipo']
                marca = Marca.search([('name', '=', fabricante)], limit=1)
                if not marca:
                    marca = Marca.create({'name': fabricante})
                equipo.marca_id = marca.id

            if modelo_prod:
                equipo.modelo = modelo_prod

            so = info.get('sistema operativo')
            notas = []
            if so:
                notas.append(f"Sistema operativo: {so}")
            if fabricante:
                notas.append(f"Fabricante: {fabricante}")
            if modelo_prod:
                notas.append(f"Modelo HW: {modelo_prod}")

            if notas:
                equipo.observaciones = (equipo.observaciones or '') + '\n' + '\n'.join(notas)