from odoo import models, fields, api
from odoo.exceptions import ValidationError


class TipoEquipo(models.Model):
    _name = 'gestion.tipo_equipo'
    _description = 'Tipos de Equipo'

    name = fields.Char('Tipo de Equipo', required=True)
    activo = fields.Boolean('Activo', default=True)
    descripcion = fields.Text('Descripción Opcional')

    equipos_ids = fields.One2many(
        'gestion.equipo',
        'tipo_equipo_id',
        string='Equipos Asociados',
    )

    frecuencia_mantenimiento = fields.Selection(
        [
            ('mensual', 'Mensual'),
            ('trimestral', 'Trimestral'),
            ('semestral', 'Semestral'),
            ('anual', 'Anual'),
            ('manual', 'Manual'),
        ],
        string='Frecuencia de Mantenimiento',
        required=True,
    )

class MarcaEquipo(models.Model):
    _name = 'gestion.marca_equipo'
    _description = 'Marcas de Equipo'
    name = fields.Char('Marca', required=True)
    activo = fields.Boolean('Activo', default=True)
    descripcion = fields.Text('Descripción Opcional')

class EstadoEquipo(models.Model):
    _name = 'gestion.estado_equipo'
    _description = 'Estados de Equipo'
    name = fields.Char('Estado', required=True)
    activo = fields.Boolean('Activo', default=True)
    descripcion = fields.Text('Descripción Opcional')

class EstadoMantenimiento(models.Model):
    _name = 'gestion.estado_mantenimiento'
    _description = 'Estados de Mantenimiento'
    name = fields.Char('Estado de Mantenimiento', required=True)
    activo = fields.Boolean('Activo', default=True)
    descripcion = fields.Text('Descripción Opcional')
    mensaje = fields.Text('Mensaje de alerta')

class TamanoDisco(models.Model):
    _name = 'gestion.tamano_disco'
    _description = 'Tamaños de Disco'
    name = fields.Char('Tamaño de Disco', required=True)
    activo = fields.Boolean('Activo', default=True)
    descripcion = fields.Text('Descripción Opcional')

class EstadoPeticion(models.Model):
    _name = 'gestion.estado_peticion'
    _description = 'Estados de Petición de Mantenimiento'
    name = fields.Char('Estado de la Petición', required=True)
    activo = fields.Boolean('Activo', default=True)
    descripcion = fields.Text('Descripción Opcional')
    mensaje = fields.Text('Mensaje de alerta')


class InventarioEquipos(models.Model):
    _name = 'gestion.inventario_equipos'
    _description = 'Inventario de Equipos'
    name = fields.Char('Nombre del Equipo', required=True)
    activo = fields.Boolean('Activo', default=True)
    descripcion = fields.Text('Descripción Opcional')

class TipoLicencia(models.Model):
    _name = 'gestion.tipo_licencia'
    _description = 'Historico Licencia'
    name = fields.Char('Licencia', required=True)
    activo = fields.Boolean('Activo', default=True)
    descripcion = fields.Text('Descripción Opcional')


class FormatoControl(models.Model):
    _name = 'gestion.formato_control'
    _description = 'Formato de Código por Tipo'
    _order = 'name'

    # -------------------------------------------------------------------------
    # CAMPOS GENERALES
    # -------------------------------------------------------------------------
    name = fields.Char(
        string='Nombre del formato',
        required=True,
    )

    uso = fields.Selection(
        [
            ('equipo', 'Equipos'),
            ('inventario', 'Inventario'),
            ('acta_entrega', 'Acta de Entrega'),
            ('acta_mantenimiento', 'Acta de Mantenimiento'),
            ('acta_destruccion', 'Acta de Destrucción'),
        ],
        string='Uso del Formato',
        required=True,
        help='Define para qué se usa este consecutivo.',
    )

    prefijo = fields.Char(
        string='Prefijo',
        required=True,
    )
    secuencia = fields.Integer(
        string='Secuencia actual',
        default=1,
    )
    digitos = fields.Integer(
        string='Dígitos',
        default=3,
    )
    activo = fields.Boolean(
        string='Activo',
        default=True,
    )

    # -------------------------------------------------------------------------
    # RELACIONES SEGÚN USO
    # -------------------------------------------------------------------------
    tipo_equipo_id = fields.Many2one(
        'gestion.tipo_equipo',
        string='Tipo de Equipo',
        help='Aplica cuando este formato se usa para numerar equipos.',
    )

    tipo_inv_id = fields.Many2one(
        'gestion.inventario_equipos',
        string='Tipo de Inventario',
        help='Aplica cuando este formato se usa para numerar ítems de inventario.',
    )

    # -------------------------------------------------------------------------
    # REFERENCIAS DE ACTAS
    # -------------------------------------------------------------------------
    acta_entrega_ref = fields.Char(
        string='Referencia Acta Entrega',
    )
    acta_mantenimiento_ref = fields.Char(
        string='Referencia Acta Mantenimiento',
    )
    acta_destruccion_ref = fields.Char(
        string='Referencia Acta Destrucción',
    )

    # -------------------------------------------------------------------------
    # SQL CONSTRAINTS
    # -------------------------------------------------------------------------
    _sql_constraints = [
        (
            'uniq_tipo_equipo_uso',
            'unique(tipo_equipo_id, uso)',
            'Ya existe un formato para este tipo de equipo y uso.'
        ),
        (
            'uniq_tipo_inv_uso',
            'unique(tipo_inv_id, uso)',
            'Ya existe un formato para este tipo de inventario y uso.'
        ),
        (
            'uniq_acta_entrega_ref',
            'unique(acta_entrega_ref)',
            'Ya existe un formato para esta referencia de acta de entrega.'
        ),
        (
            'uniq_acta_mantenimiento_ref',
            'unique(acta_mantenimiento_ref)',
            'Ya existe un formato para esta referencia de acta de mantenimiento.'
        ),
        (
            'uniq_acta_destruccion_ref',
            'unique(acta_destruccion_ref)',
            'Ya existe un formato para esta referencia de acta de destrucción.'
        ),
    ]

    # -------------------------------------------------------------------------
    # VALIDACIONES
    # -------------------------------------------------------------------------
    @api.constrains(
        'uso',
        'tipo_equipo_id',
        'tipo_inv_id',
        'acta_entrega_ref',
        'acta_mantenimiento_ref',
        'acta_destruccion_ref',
        'prefijo',
        'digitos',
        'secuencia',
    )
    def _check_uso_vs_tipo(self):
        for rec in self:
            if rec.digitos <= 0:
                raise ValidationError(_('El número de dígitos debe ser mayor que cero.'))

            if rec.secuencia <= 0:
                raise ValidationError(_('La secuencia actual debe ser mayor que cero.'))

            # Uso equipos
            if rec.uso == 'equipo':
                if not rec.tipo_equipo_id:
                    raise ValidationError(
                        _('Para uso "Equipos" debes indicar un Tipo de Equipo.')
                    )
                if rec.tipo_inv_id:
                    raise ValidationError(
                        _('Un formato de uso "Equipos" no debe tener Tipo de Inventario.')
                    )
                if rec.acta_entrega_ref or rec.acta_mantenimiento_ref or rec.acta_destruccion_ref:
                    raise ValidationError(
                        _('Un formato de uso "Equipos" no debe tener referencias de actas.')
                    )

            # Uso inventario
            elif rec.uso == 'inventario':
                if not rec.tipo_inv_id:
                    raise ValidationError(
                        _('Para uso "Inventario" debes indicar un Tipo de Inventario.')
                    )
                if rec.tipo_equipo_id:
                    raise ValidationError(
                        _('Un formato de uso "Inventario" no debe tener Tipo de Equipo.')
                    )
                if rec.acta_entrega_ref or rec.acta_mantenimiento_ref or rec.acta_destruccion_ref:
                    raise ValidationError(
                        _('Un formato de uso "Inventario" no debe tener referencias de actas.')
                    )

            # Usos tipo acta
            elif rec.uso in ('acta_entrega', 'acta_mantenimiento', 'acta_destruccion'):
                if rec.tipo_equipo_id or rec.tipo_inv_id:
                    raise ValidationError(
                        _('Los formatos de actas no deben tener Tipo de Equipo ni Tipo de Inventario.')
                    )

                if rec.uso == 'acta_entrega':
                    if not rec.acta_entrega_ref:
                        raise ValidationError(
                            _('Para uso "Acta de Entrega" debes indicar la Referencia Acta Entrega.')
                        )
                    if rec.acta_mantenimiento_ref or rec.acta_destruccion_ref:
                        raise ValidationError(
                            _('Un formato de acta de entrega no debe tener referencias de otros tipos de acta.')
                        )

                if rec.uso == 'acta_mantenimiento':
                    if not rec.acta_mantenimiento_ref:
                        raise ValidationError(
                            _('Para uso "Acta de Mantenimiento" debes indicar la Referencia Acta Mantenimiento.')
                        )
                    if rec.acta_entrega_ref or rec.acta_destruccion_ref:
                        raise ValidationError(
                            _('Un formato de acta de mantenimiento no debe tener referencias de otros tipos de acta.')
                        )

                if rec.uso == 'acta_destruccion':
                    if not rec.acta_destruccion_ref:
                        raise ValidationError(
                            _('Para uso "Acta de Destrucción" debes indicar la Referencia Acta Destrucción.')
                        )
                    if rec.acta_entrega_ref or rec.acta_mantenimiento_ref:
                        raise ValidationError(
                            _('Un formato de acta de destrucción no debe tener referencias de otros tipos de acta.')
                        )

    @api.constrains('uso', 'activo')
    def _check_unico_activo_por_uso_sin_referencia(self):
        for rec in self:
            if not rec.activo:
                continue

            # Para equipos e inventario puede haber varios activos porque dependen del tipo
            if rec.uso in ('equipo', 'inventario'):
                continue

            # Para actas sí puede haber varias series, pero si existen varias activas,
            # el código consumidor debe indicar referencia. Aquí no se bloquea eso.
            # Esta constraint la dejamos abierta a propósito.
            continue

    # -------------------------------------------------------------------------
    # GENERADOR BASE
    # -------------------------------------------------------------------------
    def _generar_codigo(self):
        self.ensure_one()
        numero = str(self.secuencia).zfill(self.digitos)
        codigo = f"{self.prefijo}{numero}"
        self.secuencia += 1
        return codigo

    # -------------------------------------------------------------------------
    # HELPERS DE BÚSQUEDA
    # -------------------------------------------------------------------------
    @api.model
    def _obtener_formato_activo_por_uso(self, uso, referencia=None):
        dominio = [
            ('uso', '=', uso),
            ('activo', '=', True),
        ]

        campo_referencia = {
            'acta_entrega': 'acta_entrega_ref',
            'acta_mantenimiento': 'acta_mantenimiento_ref',
            'acta_destruccion': 'acta_destruccion_ref',
        }.get(uso)

        if referencia and campo_referencia:
            dominio.append((campo_referencia, '=', referencia))
            formato = self.search(dominio, limit=1)
            return formato

        formatos = self.search(dominio)

        if not formatos:
            return False

        if len(formatos) > 1 and uso in ('acta_entrega', 'acta_mantenimiento', 'acta_destruccion'):
            raise ValidationError(
                _('Hay varios formatos activos para "%s". Debes indicar una referencia.')
                % dict(self._fields['uso'].selection).get(uso)
            )

        return formatos[0]

    # -------------------------------------------------------------------------
    # GENERADORES POR USO
    # -------------------------------------------------------------------------
    @api.model
    def generar_codigo_para_equipo(self, tipo_equipo_id):
        formato = self.search([
            ('uso', '=', 'equipo'),
            ('tipo_equipo_id', '=', tipo_equipo_id),
            ('activo', '=', True),
        ], limit=1)
        return formato._generar_codigo() if formato else False

    @api.model
    def generar_codigo_para_inventario(self, tipo_inv_id):
        formato = self.search([
            ('uso', '=', 'inventario'),
            ('tipo_inv_id', '=', tipo_inv_id),
            ('activo', '=', True),
        ], limit=1)
        return formato._generar_codigo() if formato else False

    @api.model
    def generar_codigo_para_acta_entrega(self, referencia=None):
        formato = self._obtener_formato_activo_por_uso(
            uso='acta_entrega',
            referencia=referencia,
        )
        return formato._generar_codigo() if formato else False

    @api.model
    def generar_codigo_para_acta_mantenimiento(self, referencia=None):
        formato = self._obtener_formato_activo_por_uso(
            uso='acta_mantenimiento',
            referencia=referencia,
        )
        return formato._generar_codigo() if formato else False

    @api.model
    def generar_codigo_para_acta_destruccion(self, referencia=None):
        formato = self._obtener_formato_activo_por_uso(
            uso='acta_destruccion',
            referencia=referencia,
        )
        return formato._generar_codigo() if formato else False

