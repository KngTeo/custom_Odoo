from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class Inventario(models.Model):
    _name = 'inventarios.inventario'
    _description = 'Inventario General'
    _rec_name = 'name'
    _order = 'id desc'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char('Nombre del Equipo', required=True, tracking=True)

    empleado_id = fields.Many2one(
        'hr.employee',
        string='Empleado Asignado',
        tracking=True,
        ondelete='set null',
    )
    equipo_id = fields.Many2one(
        'gestion.equipo',
        string='Equipo Asignado',
        tracking=True,
        ondelete='set null',
    )
    tipo_id = fields.Many2one(
        'gestion.inventario_equipos',
        string='Tipo',
        required=True,
        tracking=True,
        ondelete='restrict',
    )

    es_celular = fields.Boolean(
        string='Es Celular',
        compute='_compute_es_celular',
        store=True,
    )
    es_toner = fields.Boolean(
        string='Es Tóner',
        tracking=True,
        help='Indica si este registro corresponde a un tóner o consumible.',
    )

    cantidad = fields.Integer(
        string='Unidades en Stock',
        default=0,
        tracking=True,
        help='Campo exclusivo para tóner. Se actualiza únicamente por movimientos.',
    )

    cantidad_inventario = fields.Integer(
        string='Cantidad Inventario',
        default=1,
        tracking=True,
        help='Cantidad física para periféricos o inventario general que no corresponde a tóner.',
    )

    numero_serie = fields.Char(
        'Número de Serie',
        tracking=True,
        copy=False,
    )

    modelo_equipo = fields.Integer(string='Modelo del Equipo')
    imei_1 = fields.Char(string='IMEI 1', tracking=True, copy=False)
    imei_2 = fields.Char(string='IMEI 2', tracking=True, copy=False)
    modelo_celular = fields.Char(string='Modelo del Celular', tracking=True)
    almacenamiento_gb = fields.Integer(string='Almacenamiento (GB)')
    memoria_ram_gb = fields.Integer(string='Memoria RAM (GB)')
    numero_celular = fields.Char(string='Número de Celular', tracking=True)
    operadora = fields.Char(string='Operadora', tracking=True)

    cargador_incluido = fields.Boolean(string='Incluye Cargador', default=False)
    funda_incluida = fields.Boolean(string='Incluye Funda', default=False)
    caja_incluida = fields.Boolean(string='Incluye Caja', default=False)
    observacion_dispositivo = fields.Text(string='Observaciones del Dispositivo')

    fecha_asignacion = fields.Date('Fecha de Asignación', tracking=True)
    fecha_devolucion = fields.Date('Fecha de Devolución', tracking=True)
    fecha_desecho = fields.Date('Fecha de Desecho', tracking=True)

    estado = fields.Selection(
        [
            ('disponible', 'Disponible'),
            ('asignado', 'Asignado'),
            ('devuelto', 'Devuelto'),
            ('desechado', 'Desechado'),
        ],
        string='Estado',
        default='disponible',
        tracking=True,
    )

    observacion = fields.Text('Observación')
    activo = fields.Boolean('Activo', default=True, tracking=True)

    durabilidad = fields.Integer(
        string='Durabilidad (días)',
        compute='_compute_durabilidad',
        store=True,
    )

    codigo_interno = fields.Char(
        'Código Interno',
        readonly=True,
        copy=False,
        tracking=True,
    )

    numero_acta_destruccion = fields.Char(
        'Número Acta Destrucción',
        copy=False,
        readonly=True,
        tracking=True,
    )

    movimiento_toner_ids = fields.One2many(
        'inventarios.movimiento_toner',
        'inventario_id',
        string='Movimientos de Tóner',
        copy=False,
    )

    toner_unidad_ids = fields.One2many(
        'inventarios.toner_unidad',
        'inventario_id',
        string='Unidades de Tóner',
        copy=False,
    )

    total_toner_unidades = fields.Integer(
        string='Total Unidades',
        compute='_compute_totales_toner',
        store=True,
    )
    total_toner_disponibles = fields.Integer(
        string='Tóneres Disponibles',
        compute='_compute_totales_toner',
        store=True,
    )
    total_toner_desechados = fields.Integer(
        string='Tóneres Desechados',
        compute='_compute_totales_toner',
        store=True,
    )

    _sql_constraints = [
        ('codigo_interno_unique', 'unique(codigo_interno)', 'El código interno debe ser único.'),
        ('cantidad_non_negative', 'CHECK(cantidad >= 0)', 'La cantidad de tóner no puede ser negativa.'),
        ('cantidad_inventario_non_negative', 'CHECK(cantidad_inventario >= 0)', 'La cantidad de inventario no puede ser negativa.'),
    ]

    @api.depends('tipo_id', 'tipo_id.name')
    def _compute_es_celular(self):
        for rec in self:
            rec.es_celular = bool(
                rec.tipo_id and rec.tipo_id.name and rec.tipo_id.name.strip().lower() == 'celular'
            )

    @api.depends('fecha_asignacion', 'fecha_devolucion')
    def _compute_durabilidad(self):
        for rec in self:
            if rec.fecha_asignacion:
                fin = rec.fecha_devolucion or fields.Date.context_today(rec)
                rec.durabilidad = (fin - rec.fecha_asignacion).days
            else:
                rec.durabilidad = 0

    @api.depends('toner_unidad_ids.estado')
    def _compute_totales_toner(self):
        for rec in self:
            unidades = rec.toner_unidad_ids
            rec.total_toner_unidades = len(unidades)
            rec.total_toner_disponibles = len(unidades.filtered(lambda x: x.estado == 'disponible'))
            rec.total_toner_desechados = len(unidades.filtered(lambda x: x.estado == 'desechado'))

    @api.constrains('cantidad', 'cantidad_inventario')
    def _check_cantidades(self):
        for rec in self:
            if rec.cantidad < 0:
                raise ValidationError(_('La cantidad de tóner no puede ser negativa.'))
            if rec.cantidad_inventario < 0:
                raise ValidationError(_('La cantidad de inventario no puede ser negativa.'))

            if rec.es_toner and rec.cantidad_inventario not in (0, 1):
                # Puedes dejar 0 o 1 según cómo quieras inicializar el campo
                pass

    @api.constrains('fecha_asignacion', 'fecha_devolucion', 'fecha_desecho')
    def _check_fechas(self):
        for rec in self:
            if rec.fecha_asignacion and rec.fecha_devolucion and rec.fecha_devolucion < rec.fecha_asignacion:
                raise ValidationError(_('La fecha de devolución no puede ser menor que la fecha de asignación.'))
            if rec.fecha_desecho and rec.fecha_asignacion and rec.fecha_desecho < rec.fecha_asignacion:
                raise ValidationError(_('La fecha de desecho no puede ser menor que la fecha de asignación.'))

    @api.constrains('estado', 'empleado_id', 'equipo_id', 'es_toner', 'cantidad', 'cantidad_inventario')
    def _check_consistencia_estado(self):
        for rec in self:
            if rec.es_toner:
                if rec.estado == 'asignado':
                    raise ValidationError(_('Un tóner no puede estar en estado asignado.'))
                if rec.estado == 'disponible' and rec.cantidad <= 0:
                    raise ValidationError(_('Un tóner disponible debe tener stock mayor a cero.'))
            else:
                if rec.estado == 'asignado' and not rec.empleado_id and not rec.equipo_id:
                    raise ValidationError(_('Un inventario asignado debe tener un empleado o un equipo relacionado.'))
                if rec.estado == 'disponible' and (rec.empleado_id or rec.equipo_id):
                    raise ValidationError(_('Un inventario disponible no debe tener empleado ni equipo asignado.'))
                if rec.cantidad_inventario <= 0 and rec.estado != 'desechado':
                    raise ValidationError(_('La cantidad de inventario debe ser mayor a cero para registros no tóner activos.'))

    @api.constrains('es_celular', 'imei_1', 'imei_2', 'almacenamiento_gb', 'memoria_ram_gb')
    def _check_datos_celular(self):
        for rec in self:
            if not rec.es_celular:
                continue

            if not rec.imei_1 and not rec.numero_serie:
                raise ValidationError(_(
                    'Para equipos de tipo celular debe registrar al menos el IMEI 1 o el número de serie.'
                ))

            for imei in filter(None, [rec.imei_1, rec.imei_2]):
                if not imei.isdigit():
                    raise ValidationError(_('El IMEI solo debe contener dígitos.'))
                if len(imei) not in (14, 15):
                    raise ValidationError(_('El IMEI debe tener 14 o 15 dígitos.'))

            if rec.almacenamiento_gb and rec.almacenamiento_gb < 0:
                raise ValidationError(_('El almacenamiento no puede ser negativo.'))
            if rec.memoria_ram_gb and rec.memoria_ram_gb < 0:
                raise ValidationError(_('La memoria RAM no puede ser negativa.'))

    @api.model
    def create(self, vals):
        estado = vals.get('estado')

        if estado == 'asignado' and not vals.get('fecha_asignacion'):
            vals['fecha_asignacion'] = fields.Date.context_today(self)
        if estado == 'devuelto' and not vals.get('fecha_devolucion'):
            vals['fecha_devolucion'] = fields.Date.context_today(self)
        if estado == 'desechado' and not vals.get('fecha_desecho'):
            vals['fecha_desecho'] = fields.Date.context_today(self)

        if vals.get('es_toner'):
            vals.setdefault('cantidad_inventario', 0)
        else:
            vals.setdefault('cantidad_inventario', 1)

        inventario = super().create(vals)

        if inventario.tipo_id and not inventario.codigo_interno:
            codigo = self.env['gestion.formato_control'].generar_codigo_para_inventario(inventario.tipo_id.id)
            if codigo:
                inventario.codigo_interno = codigo

        if inventario.estado == 'desechado' and not inventario.numero_acta_destruccion:
            codigo = self.env['gestion.formato_control'].generar_codigo_para_acta_destruccion('GENERAL')
            if codigo:
                inventario.numero_acta_destruccion = codigo

        return inventario

    def write(self, vals):
        if 'cantidad' in vals:
            toner_records = self.filtered('es_toner')
            if toner_records and not self.env.context.get('allow_toner_stock_write'):
                for rec in toner_records:
                    if vals.get('cantidad') != rec.cantidad:
                        raise UserError(_('El stock de un tóner solo puede modificarse mediante movimientos.'))

        if 'estado' in vals:
            nuevo_estado = vals['estado']
            if nuevo_estado == 'asignado':
                vals.setdefault('fecha_asignacion', fields.Date.context_today(self))
                vals.setdefault('fecha_devolucion', False)
                vals.setdefault('fecha_desecho', False)
            elif nuevo_estado == 'devuelto':
                vals.setdefault('fecha_devolucion', fields.Date.context_today(self))
            elif nuevo_estado == 'desechado':
                vals.setdefault('fecha_desecho', fields.Date.context_today(self))

        res = super().write(vals)

        if 'estado' in vals and vals['estado'] == 'disponible':
            asignaciones_model = self.env['inventarios.asignacion_periferico']
            for rec in self.filtered(lambda r: not r.es_toner):
                limpieza_vals = {
                    'empleado_id': False,
                    'equipo_id': False,
                    'fecha_asignacion': False,
                    'fecha_devolucion': False,
                }
                super(Inventario, rec).write(limpieza_vals)

                asignaciones = asignaciones_model.search([
                    ('inventario_id', '=', rec.id),
                    ('estado', '=', 'asignado'),
                ])
                if asignaciones:
                    asignaciones.write({'estado': 'devuelto'})

        if 'estado' in vals and vals['estado'] == 'desechado':
            for rec in self:
                if not rec.numero_acta_destruccion:
                    codigo = self.env['gestion.formato_control'].generar_codigo_para_acta_destruccion('GENERAL')
                    if codigo:
                        rec.numero_acta_destruccion = codigo

        return res

    def action_marcar_disponible(self):
        for rec in self:
            if rec.es_toner and rec.cantidad <= 0:
                raise UserError(_('No puede marcar como disponible un tóner sin stock.'))
            if not rec.es_toner and rec.cantidad_inventario <= 0:
                raise UserError(_('No puede marcar como disponible un inventario sin cantidad registrada.'))
            rec.write({'estado': 'disponible'})

    def action_marcar_devuelto(self):
        for rec in self:
            if rec.es_toner:
                raise UserError(_('La acción "Marcar Devuelto" no aplica para tóner.'))
            if not rec.fecha_asignacion:
                raise UserError(_('No se puede devolver un inventario que no ha sido asignado.'))
            rec.write({'estado': 'devuelto'})

    def action_abrir_wizard_entrada_toner(self):
        self.ensure_one()
        if not self.es_toner:
            raise UserError(_('Esta acción solo aplica para registros de tóner.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Registrar Entrada de Tóner'),
            'res_model': 'inventarios.movimiento_toner_wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_inventario_id': self.id,
                'default_tipo_movimiento': 'entrada',
            }
        }

    def action_abrir_wizard_salida_toner(self):
        self.ensure_one()
        if not self.es_toner:
            raise UserError(_('Esta acción solo aplica para registros de tóner.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Registrar Salida de Tóner'),
            'res_model': 'inventarios.movimiento_toner_wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_inventario_id': self.id,
                'default_tipo_movimiento': 'salida',
            }
        }

    def name_get(self):
        result = []
        for record in self:
            partes = []
            if record.name:
                partes.append(record.name)
            if record.numero_serie and not record.es_toner:
                partes.append(record.numero_serie)
            if record.codigo_interno:
                partes.append(record.codigo_interno)

            display = " - ".join(partes) if partes else _("Inventario")
            result.append((record.id, display))
        return result