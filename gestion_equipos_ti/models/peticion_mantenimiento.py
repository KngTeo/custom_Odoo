from odoo import models, fields, api
from datetime import date

class PeticionMantenimiento(models.Model):
    _name = 'gestion.peticion_mantenimiento'
    _description = 'Petición de Mantenimiento T.I'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    # --- Campos principales ---
    creado_por_id = fields.Many2one(
    'res.users',
    string='Creado por',
    default=lambda self: self.env.uid,  
    tracking=True
    )
    
    tipo_equipo_id = fields.Many2one(
        'gestion.tipo_equipo', 
        string='Tipo de Equipo', 
        required=True
    )
    
    equipo_id = fields.Many2one(
        'gestion.equipo', 
        string='Equipo'
    )
    
    fecha_solicitud = fields.Date(
        string='Fecha de Solicitud', 
        default=fields.Date.context_today
    )
    solicitud_requerimiento = fields.Text(
        'Solicitud de Requerimiento', 
        required=True
    )
    ciudad = fields.Char('Ciudad')
    correo = fields.Char('Correo Electrónico')
    

    tipo_mantenimiento = fields.Selection([
    ('preventivo', 'Mantenimiento Preventivo'),
    ('correctivo', 'Mantenimiento Correctivo')
    ], string='Tipo de Mantenimiento', default='correctivo')

    
    responsable_id = fields.Many2one(
        'res.users', 
        string='Responsable'
    )

    descripcion = fields.Text('Descripción')

    estado_peticion_id = fields.Many2one(
    'gestion.estado_peticion',
    string='Estado de la Petición',
    required=True,
    default=lambda self: self.env['gestion.estado_peticion'].search([('name', '=', 'nueva')], limit=1)
    )

    @api.onchange('estado_peticion_id')
    def _onchange_estado_peticion(self):
        res = {}
        if self.estado_peticion_id and self.estado_peticion_id.mensaje:
            res['warning'] = {
                'title': "Atención",
                'message': self.estado_peticion_id.mensaje,
            }
        return res

    # --- Fechas y cálculos ---
    fecha_prevista = fields.Date('Fecha Prevista')
    fecha_finalizacion = fields.Date('Fecha de Finalización')
    dias_faltantes = fields.Integer('Días Faltantes', compute='_compute_dias_faltantes', store=True)
    duracion = fields.Integer('Duración (días)', compute='_compute_duracion', store=True)

    prioridad = fields.Selection([
        ('0', ''),
        ('1', 'Baja'),
        ('2', 'Media'),
        ('3', 'Alta')
    ], string='Prioridad', default='0')

    #Estado Mantenimiento
    estado_peticion_id = fields.Many2one(
    'gestion.estado_peticion',
    string='Estado de la Petición',
    required=True,
    default=lambda self: self.env['gestion.estado_peticion'].search([('name', '=', 'Nueva')], limit=1)
    )

    @api.onchange('estado_peticion_id')
    def _onchange_estado_peticion(self):
        res = {}
        if self.estado_peticion_id and self.estado_peticion_id.mensaje:
            res['warning'] = {
                'title': "Atención",
                'message': self.estado_peticion_id.mensaje,
            }
        return res

    # --- Acciones y métodos ---
    @api.depends('fecha_prevista')
    def _compute_dias_faltantes(self):
        for record in self:
            if record.fecha_prevista:
                record.dias_faltantes = (record.fecha_prevista - date.today()).days
            else:
                record.dias_faltantes = 0

    @api.depends('fecha_solicitud', 'fecha_finalizacion')
    def _compute_duracion(self):
        for record in self:
            if record.fecha_solicitud and record.fecha_finalizacion:
                record.duracion = (record.fecha_finalizacion - record.fecha_solicitud).days
            else:
                record.duracion = 0

    def write(self, vals):
        # Guardamos el estado ANTERIOR antes de escribir
        estados_antes = {rec.id: rec.estado_peticion_id.id for rec in self}

        res = super(PeticionMantenimiento, self).write(vals)

        estado_en_mant = self.env['gestion.estado_peticion'].search(
            [('name', '=', 'En mantenimiento')], limit=1
        )

        for rec in self:
            estado_antes_id = estados_antes.get(rec.id)
            estado_despues = rec.estado_peticion_id

            # Si pasó de otro estado a "En mantenimiento"
            if estado_en_mant and estado_despues.id == estado_en_mant.id and estado_antes_id != estado_en_mant.id:
                # Crear mantenimiento solo si aún no existe uno (opcional si luego agregas un campo enlace)
                self.env['gestion.mantenimiento_ti'].create({
                    'name': rec.solicitud_requerimiento,
                    'equipo_id': rec.equipo_id.id,
                    'usuario_id': rec.responsable_id.id,
                    'tipo_mantenimiento': rec.tipo_mantenimiento,
                    'fecha_solicitud': rec.fecha_solicitud,
                    'fecha_prevista': rec.fecha_prevista,
                    'fecha_finalizacion': rec.fecha_finalizacion,
                    'prioridad': rec.prioridad,
                    # 'estado': 'nuevo',
                })

        return res



