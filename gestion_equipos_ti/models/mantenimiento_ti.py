from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from datetime import timedelta
import logging


_logger = logging.getLogger(__name__)


class MantenimientoTI(models.Model):
    _name = 'gestion.mantenimiento_ti'
    _description = 'Mantenimientos T.I'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    # -------------------------------------------------------------------------
    # CAMPOS BÁSICOS
    # -------------------------------------------------------------------------
    name = fields.Char(
        string='Título del mantenimiento',
        required=True,
        tracking=True,
    )

    nombre = fields.Char(
        string='Nombre',
        tracking=True,
    )

    equipo_id = fields.Many2one(
        'gestion.equipo',
        string='Equipo',
        required=True,
        tracking=True,
    )

    tipo_mantenimiento = fields.Selection(
        [
            ('preventivo', 'Mantenimiento Preventivo'),
            ('correctivo', 'Mantenimiento Correctivo'),
        ],
        string='Tipo de Mantenimiento',
        tracking=True,
    )

    estado_mantenimiento_id = fields.Many2one(
        'gestion.estado_mantenimiento',
        string='Estado Mantenimiento',
        tracking=True,
    )

    usuario_id = fields.Many2one(
        'res.users',
        string='Responsable',
        required=True,
        default=lambda self: self.env.uid,
        tracking=True,
    )

    descripcion = fields.Text(string='Descripción')
    notas = fields.Text(string='Notas internas')

    # -------------------------------------------------------------------------
    # FECHAS Y FRECUENCIA
    # -------------------------------------------------------------------------
    fecha_solicitud = fields.Date(
        string='Fecha de solicitud',
        default=fields.Date.context_today,
        tracking=True,
    )

    fecha_prevista = fields.Date(
        string='Fecha prevista',
        tracking=True,
    )

    fecha_finalizacion = fields.Date(
        string='Fecha de finalización',
        tracking=True,
    )

    frecuencia = fields.Selection(
        [
            ('anual', 'Anual'),
            ('trimestral', 'Trimestral'),
            ('semestral', 'Semestral'),
            ('manual', 'Manual'),
            ('otro', 'Otro'),
        ],
        string='Frecuencia',
        default='manual',
        tracking=True,
    )

    dias_faltantes = fields.Integer(
        string='Días faltantes',
        compute='_compute_dias_faltantes',
        store=True,
    )

    duracion_dias = fields.Integer(
        string='Duración (días)',
        compute='_compute_duracion',
        store=True,
    )

    prioridad = fields.Selection(
        [
            ('0', 'Sin prioridad'),
            ('1', 'Baja'),
            ('2', 'Media'),
            ('3', 'Alta'),
        ],
        string='Prioridad',
        compute='_compute_prioridad',
        store=True,
    )

    fecha_ultimo_mantenimiento = fields.Date(
        string='Último mantenimiento',
        related='equipo_id.fecha_ultimo_mantenimiento',
        readonly=True,
    )

    # -------------------------------------------------------------------------
    # CAMPOS DE RESULTADO
    # -------------------------------------------------------------------------
    descripcion_mantenimiento = fields.Text('Actividades realizadas')
    resultado_mantenimiento = fields.Text('Resultado del mantenimiento')
    observaciones_mantenimiento = fields.Text('Observaciones del mantenimiento')

    # -------------------------------------------------------------------------
    # CÓDIGO DE ACTA
    # -------------------------------------------------------------------------
    numero_acta_mantenimiento = fields.Char(
        string='Nro. Acta Mantenimiento',
        copy=False,
        readonly=True,
        default=False,
        tracking=True,
    )

    # -------------------------------------------------------------------------
    # SQL CONSTRAINTS
    # -------------------------------------------------------------------------
    _sql_constraints = [
        (
            'fecha_prevista_positive',
            'CHECK(fecha_prevista IS NULL OR fecha_solicitud IS NULL OR fecha_prevista >= fecha_solicitud)',
            'La fecha prevista no puede ser anterior a la fecha de solicitud.',
        ),
    ]

    # -------------------------------------------------------------------------
    # CREATE — genera el número de acta al crear el registro
    # -------------------------------------------------------------------------
    @api.model
    def create(self, vals):
        if not vals.get('fecha_solicitud'):
            vals['fecha_solicitud'] = fields.Date.context_today(self)

        # Si no viene frecuencia, rellenar con la del equipo
        if vals.get('equipo_id') and not vals.get('frecuencia'):
            equipo = self.env['gestion.equipo'].browse(vals['equipo_id'])
            if equipo and equipo.frecuencia_mantenimiento:
                vals['frecuencia'] = equipo.frecuencia_mantenimiento

        record = super().create(vals)

        # Generar número de acta de mantenimiento usando FormatoControl
        if not record.numero_acta_mantenimiento:
            codigo = self.env['gestion.formato_control'].generar_codigo_para_acta_mantenimiento()
            if codigo:
                record.numero_acta_mantenimiento = codigo

        return record

    # -------------------------------------------------------------------------
    # ACCIÓN: IMPRIMIR ACTA
    # -------------------------------------------------------------------------
    def action_imprimir_acta_mantenimiento(self):
        for rec in self:
            if not rec.estado_mantenimiento_id or rec.estado_mantenimiento_id.name.strip().lower() != 'realizado':
                raise UserError(
                    _('Solo puedes imprimir el acta cuando el mantenimiento '
                    'está en estado "Realizado".')
                )

            # Refuerzo: si por cualquier motivo aún no tiene número de acta, generarlo
            if not rec.numero_acta_mantenimiento:
                codigo = self.env['gestion.formato_control'].generar_codigo_para_acta_mantenimiento()
                if not codigo:
                    raise UserError(
                        _('No existe un formato de control activo para acta de mantenimiento.')
                    )
                rec.numero_acta_mantenimiento = codigo

        return self.env.ref(
            'gestion_equipos_ti.report_acta_mantenimiento'
        ).report_action(self)

    # -------------------------------------------------------------------------
    # ONCHANGE ESTADO
    # -------------------------------------------------------------------------
    @api.onchange('estado_mantenimiento_id')
    def _onchange_estado_mantenimiento(self):
        if self.estado_mantenimiento_id and self.estado_mantenimiento_id.mensaje:
            return {
                'warning': {
                    'title': _("Atención"),
                    'message': self.estado_mantenimiento_id.mensaje,
                }
            }

    # -------------------------------------------------------------------------
    # COMPUTES
    # -------------------------------------------------------------------------
    @api.depends('fecha_prevista')
    def _compute_dias_faltantes(self):
        today = fields.Date.context_today(self)
        for rec in self:
            if rec.fecha_prevista:
                rec.dias_faltantes = (rec.fecha_prevista - today).days
            else:
                rec.dias_faltantes = 0

    @api.depends('fecha_solicitud', 'fecha_finalizacion')
    def _compute_duracion(self):
        for record in self:
            if record.fecha_solicitud and record.fecha_finalizacion:
                record.duracion_dias = (record.fecha_finalizacion - record.fecha_solicitud).days
            else:
                record.duracion_dias = 0

    @api.depends('fecha_solicitud', 'frecuencia')
    def _compute_prioridad(self):
        for record in self:
            if not record.fecha_solicitud or record.frecuencia not in ['anual', 'semestral', 'trimestral']:
                record.prioridad = '0'
                continue

            today = fields.Date.context_today(record)
            fecha_inicial = record.fecha_solicitud

            frecuencia_dias = {
                'anual': 365,
                'semestral': 180,
                'trimestral': 90,
            }
            dias = frecuencia_dias.get(record.frecuencia, 0)
            if dias <= 0:
                record.prioridad = '0'
                continue

            dias_transcurridos = (today - fecha_inicial).days

            if dias_transcurridos < dias * 0.85:
                record.prioridad = '1'
            elif dias_transcurridos < dias:
                record.prioridad = '2'
            else:
                record.prioridad = '3'

    # -------------------------------------------------------------------------
    # HELPERS
    # -------------------------------------------------------------------------
    @api.model
    def _calcular_siguiente_fecha(self, fecha_base, frecuencia):
        if not fecha_base or not frecuencia:
            return False

        mapeo = {
            'anual': 365,
            'semestral': 180,
            'trimestral': 90,
        }
        dias = mapeo.get(frecuencia, 0)
        return fecha_base + timedelta(days=dias) if dias else False

    # -------------------------------------------------------------------------
    # WRITE — agenda siguiente ciclo al marcar como "Realizado"
    # -------------------------------------------------------------------------
    def write(self, vals):
        res = super().write(vals)

        if 'estado_mantenimiento_id' not in vals:
            return res

        mensaje_notificacion = None
        today = fields.Date.context_today(self)

        for record in self:
            estado = record.estado_mantenimiento_id
            if not (estado and estado.name.strip().lower() == 'realizado'):
                continue

            # Fecha de realización
            fecha_realizacion = record.fecha_finalizacion or today
            record.equipo_id.fecha_ultimo_mantenimiento = fecha_realizacion

            # USAR frecuencia del EQUIPO (ya computada: anual si es "equipo nuevo")
            equipo = record.equipo_id
            frecuencia = equipo.frecuencia_mantenimiento or record.frecuencia

            fecha_base = record.equipo_id.fecha_ultimo_mantenimiento
            siguiente_fecha = self._calcular_siguiente_fecha(fecha_base, frecuencia)

            if siguiente_fecha:
                estado_nuevo = self.env['gestion.estado_mantenimiento'].search(
                    [('name', '=', 'Nuevo')], limit=1
                )
                self.env['gestion.mantenimiento_ti'].create({
                    'name': f'{record.name} - Siguiente ciclo',
                    'equipo_id': record.equipo_id.id,
                    'tipo_mantenimiento': record.tipo_mantenimiento,
                    'fecha_solicitud': fecha_base,
                    'fecha_prevista': siguiente_fecha,
                    'frecuencia': frecuencia,
                    'usuario_id': record.usuario_id.id,
                    'estado_mantenimiento_id': estado_nuevo.id if estado_nuevo else False,
                    'prioridad': '1',
                })
                mensaje_notificacion = _(
                    'Próximo mantenimiento agendado automáticamente para el %s'
                ) % siguiente_fecha.strftime("%d/%m/%Y")

        if mensaje_notificacion:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Éxito'),
                    'message': mensaje_notificacion,
                    'type': 'success',
                    'sticky': False,
                },
            }

        return res

    # -------------------------------------------------------------------------
    # CRON — Notificaciones por proximidad de fecha_prevista
    # -------------------------------------------------------------------------
    @api.model
    def _check_notificaciones_proximas(self):
        today = fields.Date.context_today(self)

        ir_model = self.env['ir.model'].search(
            [('model', '=', self._name)], limit=1
        )
        if not ir_model:
            return

        config = self.env['days.notification'].search([
            ('flag', '=', True),
            ('res_model_id', '=', ir_model.id),
        ], limit=1)

        if not config or not config.dias_notificacion:
            _logger.info("No hay configuración activa de notificación para %s", self._name)
            return

        dias = config.dias_notificacion
        fecha_limite = today + timedelta(days=dias)

        estados_excluidos = self.env['gestion.estado_mantenimiento'].search([
            ('name', 'in', ['Realizado', 'Cancelado'])
        ])
        ids_excluidos = estados_excluidos.ids

        mantenimientos = self.search([
            ('fecha_prevista', '>=', fields.Date.to_string(today)),
            ('fecha_prevista', '<=', fields.Date.to_string(fecha_limite)),
            ('estado_mantenimiento_id', 'not in', ids_excluidos),
        ])

        _logger.info(
            "Notificaciones mantenimiento TI: %d registros encontrados (próximos %d días)",
            len(mantenimientos), dias
        )

        for mant in mantenimientos:
            dias_restantes = (fields.Date.from_string(mant.fecha_prevista) - today).days
            self._enviar_notificacion(mant, config, dias_restantes)

    def _enviar_notificacion(self, record, config, dias_restantes):
        # Actividad
        if config.message_activity:
            actividad_tipo = self.env.ref('mail.mail_activity_data_todo')
            actividades_existentes = self.env['mail.activity'].search([
                ('res_model', '=', self._name),
                ('res_id', '=', record.id),
                ('activity_type_id', '=', actividad_tipo.id),
                ('summary', 'like', 'Mantenimiento próximo'),
            ])
            if not actividades_existentes:
                nota = config.activity_note or ''
                record.activity_schedule(
                    'mail.mail_activity_data_todo',
                    date_deadline=record.fecha_prevista,
                    summary=config.message_activity or f'Mantenimiento próximo: {record.name}',
                    note=f'{nota}<br/>Faltan <b>{dias_restantes} día(s)</b> para la fecha prevista.',
                    user_id=record.usuario_id.id,
                )

        # Mensaje en chatter
        if config.message_post:
            texto = (
                f"{config.message_post}<br/>"
                f"<b>Equipo:</b> {record.equipo_id.display_name}<br/>"
                f"<b>Fecha prevista:</b> {record.fecha_prevista}<br/>"
                f"<b>Días restantes:</b> {dias_restantes}"
            )
            record.message_post(
                body=texto,
                subject=f'Recordatorio: {record.name}',
                message_type='comment',
                subtype_xmlid='mail.mt_note',
            )

        # Correo
        if config.body_email:
            responsable = record.usuario_id
            if responsable and responsable.email:
                cuerpo = (
                    f"{config.body_email}<br/><br/>"
                    f"<b>Mantenimiento:</b> {record.name}<br/>"
                    f"<b>Equipo:</b> {record.equipo_id.display_name}<br/>"
                    f"<b>Fecha prevista:</b> {record.fecha_prevista}<br/>"
                    f"<b>Días restantes:</b> {dias_restantes} día(s)<br/>"
                    f"<b>Responsable:</b> {responsable.name}"
                )
                mail_vals = {
                    'subject': f'[Recordatorio] Mantenimiento próximo: {record.name}',
                    'body_html': cuerpo,
                    'email_to': responsable.email,
                    'email_from': self.env.company.email or 'noreply@tuempresa.com',
                    'author_id': self.env.user.partner_id.id,
                }
                mail = self.env['mail.mail'].create(mail_vals)
                mail.send()
                _logger.info(
                    "Correo enviado a %s para mantenimiento %s",
                    responsable.email, record.name
                )