from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class Licencia(models.Model):
    _name = 'gestion.licencia'
    _description = 'Licencias asignadas a equipos TI'
    _rec_name = 'tipo_licencia_id'

    equipo_id = fields.Many2one(
        'gestion.equipo',
        string='Equipo',
        required=True,
        ondelete='cascade',
        tracking=True,
    )
    empleado_id = fields.Many2one(
        'hr.employee',
        string='Empleado Asignado',
        tracking=True,
    )
    tipo_licencia_id = fields.Many2one(
        'gestion.tipo_licencia',
        string='Tipo de Licencia',
        required=True,
        domain=[('activo', '=', True)],
        tracking=True,
    )
    inventario_id = fields.Many2one(
        'inventario.licencias',
        string='Licencia en Inventario',
        domain="[('estado', '=', 'disponible'), ('activo', '=', True), ('cantidad_stock', '>', 0)]",
        tracking=True,
    )
    cantidad = fields.Integer(
        string='Cantidad',
        default=1,
        tracking=True,
    )
    codigo_activacion = fields.Char(
        string='Código de Activación',
        tracking=True,
    )
    estado = fields.Selection(
        [
            ('disponible', 'Disponible'),
            ('asignado', 'Asignado'),
            ('devuelto', 'Devuelto'),
        ],
        string='Estado',
        default='asignado',
        tracking=True,
    )
    activo = fields.Boolean(
        string='Activo',
        default=True,
        tracking=True,
    )
    fecha_asignacion = fields.Date(
        string='Fecha de Asignación',
        default=lambda self: fields.Date.context_today(self),
        tracking=True,
    )
    fecha_devolucion = fields.Date(
        string='Fecha de Devolución',
        tracking=True,
    )
    durabilidad = fields.Integer(
        string='Durabilidad (días)',
        compute='_compute_durabilidad',
        store=True,
    )
    observacion = fields.Text(
        string='Observación',
    )

    _sql_constraints = [
        (
            'cantidad_positive',
            'CHECK(cantidad > 0)',
            'La cantidad debe ser mayor que cero.',
        ),
    ]

    @api.depends('fecha_asignacion', 'fecha_devolucion')
    def _compute_durabilidad(self):
        for rec in self:
            if rec.fecha_asignacion:
                fin = rec.fecha_devolucion or fields.Date.context_today(rec)
                rec.durabilidad = (fin - rec.fecha_asignacion).days
            else:
                rec.durabilidad = 0

    @api.onchange('equipo_id')
    def _onchange_equipo_id(self):
        for rec in self:
            if rec.equipo_id and rec.equipo_id.empleado_id:
                rec.empleado_id = rec.equipo_id.empleado_id.id

    @api.onchange('inventario_id')
    def _onchange_inventario_id(self):
        for rec in self:
            if rec.inventario_id:
                inv = rec.inventario_id
                rec.tipo_licencia_id = inv.tipo_licencia.id
                rec.codigo_activacion = inv.codigo_activacion
                rec.empleado_id = rec.empleado_id or inv.empleado_id.id
                if not rec.cantidad:
                    rec.cantidad = 1

    @api.constrains('fecha_asignacion', 'fecha_devolucion')
    def _check_fechas(self):
        for rec in self:
            if rec.fecha_asignacion and rec.fecha_devolucion and rec.fecha_devolucion < rec.fecha_asignacion:
                raise ValidationError(_('La fecha de devolución no puede ser menor que la fecha de asignación.'))

    @api.constrains('estado', 'empleado_id', 'equipo_id', 'inventario_id')
    def _check_estado_consistente(self):
        for rec in self:
            if rec.estado == 'asignado':
                if not rec.equipo_id and not rec.empleado_id:
                    raise ValidationError(_('Una licencia asignada debe estar ligada a un equipo o a un empleado.'))
                if not rec.inventario_id:
                    raise ValidationError(_('Debe seleccionar una licencia en inventario para asignarla.'))

            if rec.estado == 'disponible' and (rec.empleado_id or rec.equipo_id):
                raise ValidationError(_('Una licencia disponible no debe tener equipo ni empleado asignado.'))

    @api.model
    def create(self, vals):
        estado = vals.get('estado') or 'disponible'

        if estado == 'asignado' and not vals.get('fecha_asignacion'):
            vals['fecha_asignacion'] = fields.Date.context_today(self)

        if estado == 'devuelto' and not vals.get('fecha_devolucion'):
            vals['fecha_devolucion'] = fields.Date.context_today(self)

        record = super().create(vals)
        record._sync_inventario()
        return record

    def write(self, vals):
        if 'estado' in vals:
            nuevo_estado = vals['estado']

            if nuevo_estado == 'asignado':
                vals.setdefault('fecha_asignacion', fields.Date.context_today(self))
                if 'fecha_devolucion' not in vals:
                    vals['fecha_devolucion'] = False

            elif nuevo_estado == 'devuelto':
                vals.setdefault('fecha_devolucion', fields.Date.context_today(self))

            elif nuevo_estado == 'disponible':
                vals.setdefault('fecha_asignacion', False)
                vals.setdefault('fecha_devolucion', False)

        res = super().write(vals)
        self._sync_inventario()
        return res

    def _sync_inventario(self):
        """Sincroniza empleado, fechas, estado y stock en inventario.licencias."""
        for rec in self:
            inv = rec.inventario_id
            if not inv:
                continue

            updates = {}

            if rec.empleado_id:
                updates['empleado_id'] = rec.empleado_id.id

            if rec.fecha_asignacion:
                updates['fecha_asignacion'] = rec.fecha_asignacion

            if rec.fecha_devolucion:
                updates['fecha_devolucion'] = rec.fecha_devolucion

            if rec.estado == 'asignado':
                if inv.cantidad_stock < rec.cantidad:
                    raise ValidationError(_('No hay suficiente stock de esta licencia en inventario.'))
                updates['estado'] = 'asignado'
                updates['cantidad_stock'] = inv.cantidad_stock - rec.cantidad

            elif rec.estado == 'devuelto':
                updates['estado'] = 'disponible'
                updates['empleado_id'] = False
                updates['fecha_asignacion'] = False
                updates['cantidad_stock'] = inv.cantidad_stock + rec.cantidad

            elif rec.estado == 'disponible':
                updates['empleado_id'] = False

            if updates:
                inv.write(updates)

    def action_asignar(self):
        for rec in self:
            if rec.estado == 'asignado':
                continue
            if not rec.inventario_id:
                raise UserError(_('Debe seleccionar una licencia en inventario para asignarla.'))
            rec.write({'estado': 'asignado'})

    def action_devolver(self):
        for rec in self:
            if rec.estado != 'asignado':
                raise UserError(_('Solo se pueden devolver licencias que estén asignadas.'))
            rec.write({'estado': 'devuelto'})

    def action_marcar_disponible(self):
        for rec in self:
            rec.write({'estado': 'disponible'})

    def name_get(self):
        result = []
        for rec in self:
            partes = []
            if rec.tipo_licencia_id:
                partes.append(rec.tipo_licencia_id.name)
            if rec.equipo_id:
                partes.append(rec.equipo_id.display_name)
            if rec.empleado_id:
                partes.append(rec.empleado_id.name)
            display = " - ".join(partes) if partes else _('Licencia')
            result.append((rec.id, display))
        return result