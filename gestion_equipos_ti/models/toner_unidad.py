from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class TonerUnidad(models.Model):
    _name = 'inventarios.toner_unidad'
    _description = 'Unidad de Tóner'
    _order = 'fecha_entrada desc, id desc'
    _rec_name = 'referencia_toner'

    inventario_id = fields.Many2one(
        'inventarios.inventario',
        string='Inventario',
        required=True,
        ondelete='cascade',
        index=True,
    )

    referencia_toner = fields.Char(
        string='ID / Serial del Tóner',
        required=True,
        index=True,
    )

    fecha_entrada = fields.Date(
        string='Fecha de Entrada',
        required=True,
        default=fields.Date.context_today,
    )

    fecha_salida = fields.Date(
        string='Fecha de Salida',
    )

    estado = fields.Selection(
        [
            ('disponible', 'Disponible'),
            ('desechado', 'Desechado'),
        ],
        string='Estado',
        required=True,
        default='disponible',
        tracking=True,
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

    movimiento_entrada_id = fields.Many2one(
        'inventarios.movimiento_toner',
        string='Movimiento de Entrada',
        readonly=True,
        ondelete='set null',
    )

    movimiento_salida_id = fields.Many2one(
        'inventarios.movimiento_toner',
        string='Movimiento de Salida',
        readonly=True,
        ondelete='set null',
    )

    dias_uso = fields.Integer(
        string='Días de Uso',
        compute='_compute_dias_uso',
        store=True,
    )

    observacion = fields.Text(string='Observación')

    _sql_constraints = [
        (
            'referencia_toner_unique_por_inventario',
            'unique(inventario_id, referencia_toner)',
            'Ya existe una unidad de tóner con ese ID / Serial para este inventario.'
        ),
    ]

    @api.depends('fecha_entrada', 'fecha_salida')
    def _compute_dias_uso(self):
        for rec in self:
            if rec.fecha_entrada and rec.fecha_salida:
                rec.dias_uso = (rec.fecha_salida - rec.fecha_entrada).days
            elif rec.fecha_entrada and rec.estado == 'disponible':
                rec.dias_uso = (fields.Date.context_today(rec) - rec.fecha_entrada).days
            else:
                rec.dias_uso = 0

    @api.constrains('inventario_id')
    def _check_inventario_toner(self):
        for rec in self:
            if rec.inventario_id and not rec.inventario_id.es_toner:
                raise ValidationError(_('Solo se pueden crear unidades para inventarios de tipo tóner.'))

    @api.constrains('fecha_entrada', 'fecha_salida')
    def _check_fechas(self):
        for rec in self:
            if rec.fecha_entrada and rec.fecha_salida and rec.fecha_salida < rec.fecha_entrada:
                raise ValidationError(_('La fecha de salida no puede ser menor que la fecha de entrada.'))