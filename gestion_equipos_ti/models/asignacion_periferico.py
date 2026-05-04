from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class AsignacionPeriferico(models.Model):
    _name = 'inventarios.asignacion_periferico'
    _description = 'Asignación de Periférico a Equipo'
    _order = 'fecha_asignacion desc, id desc'

    equipo_id = fields.Many2one(
        'gestion.equipo',
        string='Equipo',
        required=True,
        ondelete='cascade',
        tracking=True,
    )
    inventario_id = fields.Many2one(
        'inventarios.inventario',
        string='Periférico',
        required=True,
        tracking=True,
        domain="[('estado', '=', 'disponible'), ('activo', '=', True)]",
    )
    empleado_id = fields.Many2one(
        'hr.employee',
        string='Empleado',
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
    observacion = fields.Text(
        string='Observación',
    )

    _sql_constraints = [
        (
            'inventario_equipo_unico_activo',
            'unique(inventario_id, equipo_id, estado)',
            'Ya existe una asignación con este periférico, equipo y estado.'
        ),
    ]

    @api.onchange('inventario_id', 'equipo_id')
    def _onchange_inventario_id(self):
        for rec in self:
            rec.empleado_id = False
            if rec.equipo_id and rec.equipo_id.empleado_id:
                rec.empleado_id = rec.equipo_id.empleado_id
            elif rec.inventario_id and rec.inventario_id.empleado_id:
                rec.empleado_id = rec.inventario_id.empleado_id


    @api.constrains('inventario_id', 'estado')
    def _check_asignacion_unica(self):
        for asignacion in self:
            if asignacion.estado == 'asignado' and asignacion.inventario_id:
                other = self.search([
                    ('inventario_id', '=', asignacion.inventario_id.id),
                    ('estado', '=', 'asignado'),
                    ('id', '!=', asignacion.id),
                ], limit=1)
                if other:
                    raise ValidationError(
                        _("El periférico '%s' ya está asignado y no puede asignarse dos veces.")
                        % asignacion.inventario_id.display_name
                    )

    @api.constrains('fecha_asignacion', 'fecha_devolucion')
    def _check_fechas(self):
        for rec in self:
            if rec.fecha_asignacion and rec.fecha_devolucion and rec.fecha_devolucion < rec.fecha_asignacion:
                raise ValidationError(
                    _('La fecha de devolución no puede ser menor que la fecha de asignación.')
                )

    @api.constrains('estado', 'inventario_id')
    def _check_estado_inventario(self):
        for rec in self:
            if rec.estado == 'asignado' and rec.inventario_id and rec.inventario_id.estado != 'disponible':
                otros = self.search([
                    ('inventario_id', '=', rec.inventario_id.id),
                    ('estado', '=', 'asignado'),
                    ('id', '!=', rec.id),
                ], limit=1)
                if otros:
                    raise ValidationError(
                        _('El periférico seleccionado no está disponible para una nueva asignación.')
                    )

    @api.model
    def create(self, vals):
        if vals.get('estado') == 'asignado' and not vals.get('fecha_asignacion'):
            vals['fecha_asignacion'] = fields.Date.context_today(self)

        if vals.get('estado') == 'devuelto' and not vals.get('fecha_devolucion'):
            vals['fecha_devolucion'] = fields.Date.context_today(self)

        asignacion = super().create(vals)
        asignacion._sync_inventario()
        return asignacion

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

    def unlink(self):
        inventarios = self.mapped('inventario_id')
        res = super().unlink()
        for inv in inventarios:
            asignacion_activa = self.search([
                ('inventario_id', '=', inv.id),
                ('estado', '=', 'asignado'),
            ], limit=1)
            if not asignacion_activa:
                inv.write({
                    'estado': 'disponible',
                    'fecha_asignacion': False,
                    'fecha_devolucion': False,
                    'empleado_id': False,
                    'equipo_id': False,
                })
        return res

    def _sync_inventario(self):
        for asignacion in self:
            inv = asignacion.inventario_id
            if not inv:
                continue

            if asignacion.estado == 'asignado':
                inv.write({
                    'estado': 'asignado',
                    'fecha_asignacion': asignacion.fecha_asignacion or fields.Date.context_today(asignacion),
                    'fecha_devolucion': False,
                    'empleado_id': asignacion.empleado_id.id if asignacion.empleado_id else False,
                    'equipo_id': asignacion.equipo_id.id,
                })

            elif asignacion.estado == 'devuelto':
                inv.write({
                    'estado': 'disponible',
                    'fecha_devolucion': asignacion.fecha_devolucion or fields.Date.context_today(asignacion),
                    'empleado_id': False,
                    'equipo_id': False,
                    'fecha_asignacion': False,
                })

            elif asignacion.estado == 'disponible':
                inv.write({
                    'estado': 'disponible',
                    'empleado_id': False,
                    'equipo_id': False,
                    'fecha_asignacion': False,
                    'fecha_devolucion': False,
                })

    def action_asignar(self):
        for rec in self:
            rec.write({'estado': 'asignado'})

    def action_devolver(self):
        for rec in self:
            if rec.estado != 'asignado':
                raise ValidationError(_('Solo se pueden devolver asignaciones que estén en estado asignado.'))
            rec.write({'estado': 'devuelto'})

    def action_marcar_disponible(self):
        for rec in self:
            rec.write({'estado': 'disponible'})