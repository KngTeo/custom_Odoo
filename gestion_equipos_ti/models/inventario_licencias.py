from odoo import models, fields, api
from odoo.exceptions import UserError


class InventarioLicencias(models.Model):
    _name = 'inventario.licencias'
    _description = 'Inventario de licencias con asignación'

    name = fields.Char(
        string='Nombre',
        compute='_compute_name',
        store=True,
    )
    empleado_id = fields.Many2one(
        'hr.employee',
        string='Empleado Asignado',
    )
    equipo_id = fields.Many2one(
        'gestion.equipo',
        string='Equipo',
        ondelete='cascade',
    )
    tipo_licencia = fields.Many2one(
        'gestion.tipo_licencia',
        string='Tipo de Licencia',
        required=True,
        domain=[('activo', '=', True)],
    )
    cantidad_stock = fields.Integer(
        string='Cantidad en Stock',
        default=1,
    )
    codigo_activacion = fields.Char(
        string='Código de Activación',
    )
    estado = fields.Selection(
        [
            ('disponible', 'Disponible'),
            ('asignado', 'Asignado'),
            ('devuelto', 'Devuelto'),
        ],
        string='Estado',
        default='disponible',
    )
    activo = fields.Boolean(
        string='Activo',
        default=True,
    )
    fecha_asignacion = fields.Date(
        string='Fecha de Asignación',
    )
    fecha_devolucion = fields.Date(
        string='Fecha de Devolución',
    )
    # durabilidad = fields.Integer(
    #     string='Durabilidad (días)',
    #     compute='_compute_durabilidad',
    #     store=True,
    # )
    observacion = fields.Text(
        string='Observación',
    )

    @api.depends('tipo_licencia', 'codigo_activacion')
    def _compute_name(self):
        for rec in self:
            if rec.tipo_licencia and rec.codigo_activacion:
                rec.name = f'{rec.tipo_licencia.name} - {rec.codigo_activacion}'
            elif rec.tipo_licencia:
                rec.name = rec.tipo_licencia.name
            else:
                rec.name = 'Licencia'

    @api.onchange('estado')
    def _onchange_estado(self):
        # Solo advertir cuando un registro EXISTENTE vuelve a disponible
        if self._origin.id and self.estado == 'disponible':
            return {
                'warning': {
                    'title': 'Confirmación',
                    'message': (
                        '¿Está seguro de que desea cambiar el estado a disponible? '
                        'Se limpiarán los datos de asignación (empleado/equipo/fechas).'
                    ),
                }
            }

    def write(self, vals):
        if 'estado' in vals:
            nuevo_estado = vals['estado']

            if nuevo_estado == 'asignado':
                # Si no viene fecha_asignacion, se pone hoy
                if 'fecha_asignacion' not in vals:
                    vals.setdefault('fecha_asignacion', fields.Date.today())
                # Al asignar, limpiamos fecha_devolucion
                vals.setdefault('fecha_devolucion', False)

            elif nuevo_estado == 'devuelto':
                # Al devolver, fijamos fecha_devolucion si no viene
                if 'fecha_devolucion' not in vals:
                    vals.setdefault('fecha_devolucion', fields.Date.today())

            elif nuevo_estado == 'disponible':
                # Al volver a disponible, se limpian fechas y asignación
                vals.setdefault('fecha_asignacion', False)
                vals.setdefault('fecha_devolucion', False)
                vals.setdefault('empleado_id', False)
                vals.setdefault('equipo_id', False)

        return super().write(vals)