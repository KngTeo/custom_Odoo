from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class MovimientoTonerWizard(models.TransientModel):
    _name = 'inventarios.movimiento_toner_wizard'
    _description = 'Wizard de Movimiento de Tóner'

    inventario_id = fields.Many2one(
        'inventarios.inventario',
        string='Tóner',
        required=True,
        readonly=True,
    )

    fecha = fields.Date(
        string='Fecha',
        required=True,
        default=fields.Date.context_today,
    )

    tipo_movimiento = fields.Selection(
        [
            ('entrada', 'Entrada'),
            ('salida', 'Salida / Desecho'),
        ],
        string='Tipo de Movimiento',
        required=True,
        readonly=True,
    )

    cantidad = fields.Integer(
        string='Cantidad',
        required=True,
        default=1,
    )

    referencia_toner = fields.Char(
        string='ID / Serial del Tóner',
        help='Obligatorio en entrada.',
    )

    toner_unidad_id = fields.Many2one(
        'inventarios.toner_unidad',
        string='Tóner Ingresado',
        domain="[('inventario_id', '=', inventario_id), ('estado', '=', 'disponible')]",
        help='Seleccione un tóner previamente ingresado y disponible.',
    )

    fecha_entrada_unidad = fields.Date(
        string='Fecha de Entrada',
        related='toner_unidad_id.fecha_entrada',
        readonly=True,
    )

    dias_uso_estimado = fields.Integer(
        string='Días Activo',
        compute='_compute_stock_contexto',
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

    stock_actual = fields.Integer(
        string='Stock Actual',
        compute='_compute_stock_contexto',
        readonly=True,
    )

    stock_resultante = fields.Integer(
        string='Stock Resultante',
        compute='_compute_stock_contexto',
        readonly=True,
    )

    @api.depends(
        'inventario_id',
        'inventario_id.cantidad',
        'cantidad',
        'tipo_movimiento',
        'toner_unidad_id',
        'fecha'
    )
    def _compute_stock_contexto(self):
        for rec in self:
            stock = rec.inventario_id.cantidad if rec.inventario_id else 0
            cantidad = rec.cantidad or 0

            rec.stock_actual = stock

            if rec.tipo_movimiento == 'entrada':
                rec.stock_resultante = stock + cantidad
                rec.dias_uso_estimado = 0
            elif rec.tipo_movimiento == 'salida':
                rec.stock_resultante = stock - 1 if stock > 0 else -1
                if rec.toner_unidad_id and rec.toner_unidad_id.fecha_entrada and rec.fecha:
                    rec.dias_uso_estimado = (rec.fecha - rec.toner_unidad_id.fecha_entrada).days
                else:
                    rec.dias_uso_estimado = 0
            else:
                rec.stock_resultante = stock
                rec.dias_uso_estimado = 0

    @api.onchange('tipo_movimiento')
    def _onchange_tipo_movimiento(self):
        if self.tipo_movimiento == 'entrada':
            self.toner_unidad_id = False
            self.empleado_id = False
            self.equipo_id = False
            self.cantidad = 1
        elif self.tipo_movimiento == 'salida':
            self.cantidad = 1
            self.referencia_toner = False

    @api.onchange('toner_unidad_id')
    def _onchange_toner_unidad_id(self):
        if self.tipo_movimiento == 'salida' and self.toner_unidad_id:
            self.referencia_toner = self.toner_unidad_id.referencia_toner

    @api.constrains('inventario_id', 'cantidad', 'referencia_toner', 'tipo_movimiento', 'toner_unidad_id')
    def _check_datos(self):
        for rec in self:
            if not rec.inventario_id:
                raise ValidationError(_('Debe seleccionar un inventario de tóner.'))

            if not rec.inventario_id.es_toner:
                raise ValidationError(_('Solo puede registrar movimientos para inventarios tipo tóner.'))

            if rec.cantidad <= 0:
                raise ValidationError(_('La cantidad debe ser mayor que cero.'))

            if rec.tipo_movimiento == 'entrada':
                if not rec.referencia_toner or not rec.referencia_toner.strip():
                    raise ValidationError(_('Debe registrar el ID o serial del tóner en la entrada.'))

            if rec.tipo_movimiento == 'salida':
                if rec.cantidad != 1:
                    raise ValidationError(_('La salida debe realizarse por una unidad de tóner.'))
                if not rec.toner_unidad_id:
                    raise ValidationError(_('Debe seleccionar un tóner ingresado para registrar la salida.'))
                if rec.toner_unidad_id.estado != 'disponible':
                    raise ValidationError(_('Solo puede seleccionar unidades disponibles.'))
                if rec.stock_actual <= 0:
                    raise ValidationError(_('No hay stock disponible para registrar la salida.'))
                if rec.stock_resultante < 0:
                    raise ValidationError(_('La salida no puede dejar el stock en negativo.'))

    def action_confirmar_movimiento(self):
        self.ensure_one()

        vals = {
            'inventario_id': self.inventario_id.id,
            'fecha': self.fecha,
            'tipo_movimiento': self.tipo_movimiento,
            'cantidad': self.cantidad,
            'referencia_toner': (self.referencia_toner or '').strip(),
            'empleado_id': self.empleado_id.id or False,
            'equipo_id': self.equipo_id.id or False,
            'observacion': self.observacion,
        }

        if self.tipo_movimiento == 'salida':
            vals.update({
                'toner_unidad_id': self.toner_unidad_id.id,
                'referencia_toner': self.toner_unidad_id.referencia_toner,
            })

        self.env['inventarios.movimiento_toner'].create(vals)

        return {'type': 'ir.actions.act_window_close'}