from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class Asignacion(models.Model):
    _name = 'gestion.asignacion'
    _description = 'Asignaciones de Equipos de TI'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'fecha_asignacion desc, id desc'

    # Relaciones
    equipo_id = fields.Many2one(
        'gestion.equipo',
        string='Equipo',
        required=True,
        ondelete='cascade',
        tracking=True,
    )
    empleado_id = fields.Many2one(
        'hr.employee',
        string='Empleado',
        required=True,
        tracking=True,
    )

    # Datos principales
    fecha_asignacion = fields.Date(
        string='Fecha de Asignación',
        required=True,
        default=lambda self: fields.Date.context_today(self),
        tracking=True,
        copy=False,
    )
    fecha_devolucion = fields.Date(
        string='Fecha de Devolución',
        tracking=True,
        copy=False,
    )
    estado = fields.Selection([
        ('pendiente', 'Pendiente'),
        ('asignado', 'Asignado'),
        ('devuelto', 'Devuelto'),
    ], string='Estado', default='asignado', required=True, tracking=True)

    observaciones = fields.Text(string='Observaciones')

    # Campos relacionados
    numero_serie = fields.Char(
        related='equipo_id.numero_serie',
        string='Número de Serie',
        store=True,
        readonly=True,
    )
    marca = fields.Char(
        related='equipo_id.marca_id.name',
        string='Marca',
        store=True,
        readonly=True,
    )
    tipo = fields.Char(
        related='equipo_id.tipo_equipo_id.name',
        string='Tipo',
        store=True,
        readonly=True,
    )

    @api.constrains('fecha_asignacion', 'fecha_devolucion')
    def _check_fechas(self):
        for rec in self:
            if rec.fecha_asignacion and rec.fecha_devolucion and rec.fecha_devolucion < rec.fecha_asignacion:
                raise ValidationError(
                    _('La fecha de devolución no puede ser anterior a la fecha de asignación.')
                )

    @api.constrains('equipo_id', 'estado')
    def _check_asignacion_equipos_unico(self):
        for asignacion in self:
            if asignacion.estado == 'asignado':
                other = self.search([
                    ('equipo_id', '=', asignacion.equipo_id.id),
                    ('estado', '=', 'asignado'),
                    ('id', '!=', asignacion.id),
                ], limit=1)
                if other:
                    raise ValidationError(
                        _("El equipo '%s' ya está asignado y no puede asignarse dos veces al mismo tiempo.")
                        % asignacion.equipo_id.display_name
                    )

    @api.constrains('estado', 'empleado_id', 'equipo_id')
    def _check_estado_negocio(self):
        for rec in self:
            if rec.estado == 'asignado' and (not rec.equipo_id or not rec.empleado_id):
                raise ValidationError(
                    _('Para asignar un equipo debes indicar equipo y empleado.')
                )

    @api.onchange('estado')
    def _onchange_estado(self):
        for rec in self:
            if rec.estado == 'devuelto' and not rec.fecha_devolucion:
                rec.fecha_devolucion = fields.Date.context_today(rec)
            elif rec.estado in ('pendiente', 'asignado'):
                rec.fecha_devolucion = False

    @api.model
    def create(self, vals):
        if not vals.get('fecha_asignacion'):
            vals['fecha_asignacion'] = fields.Date.context_today(self)

        if vals.get('estado') == 'devuelto' and not vals.get('fecha_devolucion'):
            vals['fecha_devolucion'] = fields.Date.context_today(self)

        record = super().create(vals)
        record._sync_equipo_from_asignacion()
        return record

    def write(self, vals):
        if vals.get('estado') == 'devuelto' and not vals.get('fecha_devolucion'):
            vals['fecha_devolucion'] = fields.Date.context_today(self)

        if vals.get('estado') in ('pendiente', 'asignado') and 'fecha_devolucion' not in vals:
            vals['fecha_devolucion'] = False

        res = super().write(vals)
        self._sync_equipo_from_asignacion()
        return res

    def unlink(self):
        equipos = self.mapped('equipo_id')
        res = super().unlink()

        estado_disponible = self.env['gestion.estado_equipo'].search(
            [('name', '=', 'Disponible')], limit=1
        )

        for equipo in equipos:
            asignacion_activa = self.search([
                ('equipo_id', '=', equipo.id),
                ('estado', '=', 'asignado'),
            ], limit=1)

            if not asignacion_activa:
                valores = {'empleado_id': False}
                if estado_disponible:
                    valores['estado_id'] = estado_disponible.id
                equipo.write(valores)

        return res

    def _sync_equipo_from_asignacion(self):
        estado_asignado = self.env['gestion.estado_equipo'].search(
            [('name', '=', 'Asignado')], limit=1
        )
        estado_disponible = self.env['gestion.estado_equipo'].search(
            [('name', '=', 'Disponible')], limit=1
        )

        for rec in self:
            if not rec.equipo_id:
                continue

            if rec.estado == 'asignado':
                valores = {
                    'empleado_id': rec.empleado_id.id,
                }
                if estado_asignado:
                    valores['estado_id'] = estado_asignado.id
                rec.equipo_id.write(valores)

            elif rec.estado in ('devuelto', 'pendiente'):
                otra_asignacion_activa = self.search([
                    ('equipo_id', '=', rec.equipo_id.id),
                    ('estado', '=', 'asignado'),
                    ('id', '!=', rec.id),
                ], limit=1)

                if otra_asignacion_activa:
                    valores = {
                        'empleado_id': otra_asignacion_activa.empleado_id.id,
                    }
                    if estado_asignado:
                        valores['estado_id'] = estado_asignado.id
                    rec.equipo_id.write(valores)
                else:
                    valores = {'empleado_id': False}
                    if estado_disponible:
                        valores['estado_id'] = estado_disponible.id
                    rec.equipo_id.write(valores)

    def action_marcar_asignado(self):
        for rec in self:
            if rec.estado == 'devuelto':
                raise UserError(_('No puedes volver a asignar directamente un registro ya devuelto.'))
            rec.write({'estado': 'asignado'})

    def action_marcar_devuelto(self):
        for rec in self:
            if rec.estado != 'asignado':
                raise UserError(_('Solo puedes devolver registros en estado asignado.'))
            rec.write({
                'estado': 'devuelto',
                'fecha_devolucion': fields.Date.context_today(rec),
            })

    def action_marcar_pendiente(self):
        for rec in self:
            if rec.estado == 'devuelto':
                raise UserError(_('Un registro devuelto no puede volver a pendiente.'))
            rec.write({'estado': 'pendiente'})