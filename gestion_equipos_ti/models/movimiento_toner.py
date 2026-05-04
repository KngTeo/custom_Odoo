from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class MovimientoToner(models.Model):
    _name = 'inventarios.movimiento_toner'
    _description = 'Movimiento de Tóner'
    _order = 'fecha desc, id desc'
    _rec_name = 'inventario_id'

    inventario_id = fields.Many2one(
        'inventarios.inventario',
        string='Inventario',
        required=True,
        ondelete='cascade',
        index=True,
    )

    toner_unidad_id = fields.Many2one(
        'inventarios.toner_unidad',
        string='Unidad de Tóner',
        ondelete='set null',
    )

    fecha = fields.Date(
        string='Fecha',
        required=True,
        default=fields.Date.context_today,
    )

    tipo_movimiento = fields.Selection(
        [
            ('entrada', 'Entrada'),
            ('salida', 'Salida'),
        ],
        string='Tipo de Movimiento',
        required=True,
    )

    cantidad = fields.Integer(
        string='Cantidad',
        required=True,
        default=1,
    )

    referencia_toner = fields.Char(
        string='ID / Serial del Tóner',
        required=True,
        help='Identificador único o serial del tóner asociado al movimiento.',
    )

    fecha_entrada_toner = fields.Date(
        string='Fecha Entrada Tóner',
        related='toner_unidad_id.fecha_entrada',
        store=True,
        readonly=True,
    )

    fecha_salida_toner = fields.Date(
        string='Fecha Salida Tóner',
        related='toner_unidad_id.fecha_salida',
        store=True,
        readonly=True,
    )

    dias_uso_toner = fields.Integer(
        string='Días de Uso',
        related='toner_unidad_id.dias_uso',
        store=True,
        readonly=True,
    )

    empleado_id = fields.Many2one(
        'hr.employee',
        string='Empleado',
        ondelete='set null',
    )

    equipo_id = fields.Many2one(
        'gestion.equipo',
        string='Equipo',
        ondelete='set null',
    )

    observacion = fields.Text(string='Observación')

    user_id = fields.Many2one(
        'res.users',
        string='Registrado por',
        default=lambda self: self.env.user,
        readonly=True,
    )

    _sql_constraints = [
        (
            'cantidad_movimiento_positive',
            'CHECK(cantidad > 0)',
            'La cantidad del movimiento debe ser mayor que cero.'
        ),
    ]

    @api.constrains('inventario_id')
    def _check_inventario_toner(self):
        for rec in self:
            if rec.inventario_id and not rec.inventario_id.es_toner:
                raise ValidationError(_('Solo puede registrar movimientos en inventarios marcados como tóner.'))

    @api.constrains('cantidad')
    def _check_cantidad(self):
        for rec in self:
            if rec.cantidad <= 0:
                raise ValidationError(_('La cantidad del movimiento debe ser mayor que cero.'))

    @api.constrains('referencia_toner')
    def _check_referencia_toner(self):
        for rec in self:
            if not rec.referencia_toner or not rec.referencia_toner.strip():
                raise ValidationError(_('Debe registrar el ID o serial del tóner.'))

    @api.constrains('tipo_movimiento', 'cantidad')
    def _check_cantidad_por_tipo(self):
        for rec in self:
            if rec.tipo_movimiento == 'salida' and rec.cantidad != 1:
                raise ValidationError(_('La salida de tóner debe hacerse por unidad.'))

    @api.model_create_multi
    def create(self, vals_list):
        movimientos = super().create(vals_list)
        movimientos._aplicar_movimiento()
        return movimientos

    def write(self, vals):
        if self.env.context.get('allow_toner_movement_write'):
            return super().write(vals)

        raise UserError(_(
            'No está permitido editar movimientos de tóner. '
            'Elimine y cree uno nuevo si necesita corregirlo.'
        ))

    def unlink(self):
        for rec in self:
            inventario = rec.inventario_id
            unidad = rec.toner_unidad_id
            nueva_cantidad = inventario.cantidad

            if rec.tipo_movimiento == 'entrada':
                nueva_cantidad -= rec.cantidad
                if unidad:
                    unidad.unlink()

            elif rec.tipo_movimiento == 'salida':
                nueva_cantidad += 1
                if unidad:
                    unidad.write({
                        'estado': 'disponible',
                        'fecha_salida': False,
                        'movimiento_salida_id': False,
                        'empleado_id': False,
                        'equipo_id': False,
                    })

            if nueva_cantidad < 0:
                raise UserError(_('No puede eliminar este movimiento porque dejaría el stock en negativo.'))

            inventario.with_context(allow_toner_stock_write=True).sudo().write({
                'cantidad': nueva_cantidad,
                'estado': 'disponible' if nueva_cantidad > 0 else 'devuelto',
            })

        return super().unlink()

    def _aplicar_movimiento(self):
        for rec in self:
            inventario = rec.inventario_id

            if not inventario.es_toner:
                raise ValidationError(_('Solo puede aplicar movimientos a registros marcados como tóner.'))

            stock_actual = inventario.cantidad

            if rec.tipo_movimiento == 'entrada':
                nueva_cantidad = stock_actual + rec.cantidad

                unidad = self.env['inventarios.toner_unidad'].create({
                    'inventario_id': inventario.id,
                    'referencia_toner': rec.referencia_toner.strip(),
                    'fecha_entrada': rec.fecha,
                    'estado': 'disponible',
                    'observacion': rec.observacion,
                    'movimiento_entrada_id': rec.id,
                })

                rec.with_context(allow_toner_movement_write=True).write({
                    'toner_unidad_id': unidad.id,
                })

            elif rec.tipo_movimiento == 'salida':
                if rec.cantidad != 1:
                    raise ValidationError(_('La salida de tóner debe hacerse por una unidad específica.'))

                if not rec.toner_unidad_id:
                    raise ValidationError(_('Debe seleccionar la unidad de tóner que va a salir.'))

                unidad = rec.toner_unidad_id

                if unidad.inventario_id != inventario:
                    raise ValidationError(_('La unidad seleccionada no pertenece a este inventario.'))

                if unidad.estado != 'disponible':
                    raise ValidationError(_('La unidad de tóner seleccionada ya no está disponible.'))

                if stock_actual <= 0:
                    raise ValidationError(_('No hay stock disponible para registrar la salida.'))

                nueva_cantidad = stock_actual - 1

                unidad.write({
                    'estado': 'desechado',
                    'fecha_salida': rec.fecha,
                    'movimiento_salida_id': rec.id,
                    'empleado_id': rec.empleado_id.id or False,
                    'equipo_id': rec.equipo_id.id or False,
                    'observacion': rec.observacion or unidad.observacion,
                })

                rec.with_context(allow_toner_movement_write=True).write({
                    'referencia_toner': unidad.referencia_toner,
                })

            inventario.with_context(allow_toner_stock_write=True).sudo().write({
                'cantidad': nueva_cantidad,
                'estado': 'disponible' if nueva_cantidad > 0 else 'devuelto',
            })