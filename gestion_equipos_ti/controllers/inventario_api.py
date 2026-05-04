from odoo import http, _
from odoo.http import request


class InventarioScanController(http.Controller):

    def _validar_token(self, token):
        return token == "TOKEN_INTERNO_CAMBIA_ESTO"

    def _is_celular(self, tipo):
        return bool(tipo and tipo.name and tipo.name.strip().lower() == 'celular')

    @http.route('/api/inventario/scan', type='json', auth='public', methods=['POST'], csrf=False)
    def scan_inventario(self, **kwargs):
        token = kwargs.get('token')
        valor = (kwargs.get('valor') or '').strip().upper()

        if not self._validar_token(token):
            return {
                'ok': False,
                'found': False,
                'message': 'Token inválido'
            }

        if not valor:
            return {
                'ok': False,
                'found': False,
                'message': 'El valor es obligatorio'
            }

        Inventario = request.env['inventarios.inventario'].sudo()

        matched_field = False
        record = Inventario.search([('numero_serie', '=', valor)], limit=1)
        if record:
            matched_field = 'numero_serie'
        else:
            record = Inventario.search([('imei_1', '=', valor)], limit=1)
            if record:
                matched_field = 'imei_1'
            else:
                record = Inventario.search([('imei_2', '=', valor)], limit=1)
                if record:
                    matched_field = 'imei_2'

        if not record:
            return {
                'ok': True,
                'found': False,
                'message': 'No se encontró el registro'
            }

        return {
            'ok': True,
            'found': True,
            'message': 'Registro encontrado',
            'id': record.id,
            'name': record.name or '',
            'numero_serie': record.numero_serie or '',
            'imei_1': record.imei_1 or '',
            'imei_2': record.imei_2 or '',
            'estado': record.estado or '',
            'empleado_nombre': record.empleado_id.name if record.empleado_id else '',
            'equipo_nombre': record.equipo_id.display_name if record.equipo_id else '',
            'tipo_id': record.tipo_id.id if record.tipo_id else False,
            'tipo_nombre': record.tipo_id.name if record.tipo_id else '',
            'es_celular': record.es_celular,
            'matched_field': matched_field,
        }

    @http.route('/api/inventario/tipos', type='json', auth='public', methods=['POST'], csrf=False)
    def listar_tipos_inventario(self, **kwargs):
        token = kwargs.get('token')

        if not self._validar_token(token):
            return {
                'ok': False,
                'message': 'Token inválido',
                'tipos': []
            }

        Tipo = request.env['gestion.inventario_equipos'].sudo()
        tipos = Tipo.search([])

        return {
            'ok': True,
            'tipos': [
                {
                    'id': t.id,
                    'name': t.name,
                    'es_celular': bool(t.name and t.name.strip().lower() == 'celular'),
                }
                for t in tipos
            ]
        }

    @http.route('/api/inventario/save_or_update_scan', type='json', auth='public', methods=['POST'], csrf=False)
    def save_or_update_scan(self, **kwargs):
        token = kwargs.get('token')
        record_id = kwargs.get('record_id')
        nombre = (kwargs.get('nombre') or '').strip()
        tipo_id = kwargs.get('tipo_id')
        campo_destino = (kwargs.get('campo_destino') or 'numero_serie').strip()
        valor_detectado = (kwargs.get('valor_detectado') or '').strip().upper()
        estado = (kwargs.get('estado') or 'disponible').strip().lower()

        if not self._validar_token(token):
            return {
                'ok': False,
                'created': False,
                'updated': False,
                'message': 'Token inválido'
            }

        if not nombre:
            return {
                'ok': False,
                'created': False,
                'updated': False,
                'message': 'El nombre es obligatorio'
            }

        if not tipo_id:
            return {
                'ok': False,
                'created': False,
                'updated': False,
                'message': 'El tipo es obligatorio'
            }

        if campo_destino not in ('numero_serie', 'imei_1', 'imei_2'):
            return {
                'ok': False,
                'created': False,
                'updated': False,
                'message': 'Campo destino inválido'
            }

        Tipo = request.env['gestion.inventario_equipos'].sudo().browse(int(tipo_id))
        if not Tipo.exists():
            return {
                'ok': False,
                'created': False,
                'updated': False,
                'message': 'El tipo seleccionado no existe'
            }

        es_celular = self._is_celular(Tipo)

        if not es_celular and campo_destino != 'numero_serie':
            return {
                'ok': False,
                'created': False,
                'updated': False,
                'message': 'Para equipos no celulares solo se permite Número de Serie'
            }

        if not valor_detectado:
            return {
                'ok': False,
                'created': False,
                'updated': False,
                'message': 'El valor detectado es obligatorio'
            }

        vals = {
            'name': nombre,
            'tipo_id': Tipo.id,
            'estado': estado,
            'es_toner': False,
        }

        if campo_destino == 'numero_serie':
            vals['numero_serie'] = valor_detectado
        elif campo_destino == 'imei_1':
            vals['imei_1'] = valor_detectado
        elif campo_destino == 'imei_2':
            vals['imei_2'] = valor_detectado

        Inventario = request.env['inventarios.inventario'].sudo()

        try:
            if record_id:
                record = Inventario.browse(int(record_id))
                if not record.exists():
                    return {
                        'ok': False,
                        'created': False,
                        'updated': False,
                        'message': 'El registro a actualizar no existe'
                    }

                record.write(vals)

                return {
                    'ok': True,
                    'created': False,
                    'updated': True,
                    'id': record.id,
                    'message': 'Registro actualizado correctamente',
                    'name': record.name or '',
                    'numero_serie': record.numero_serie or '',
                    'imei_1': record.imei_1 or '',
                    'imei_2': record.imei_2 or '',
                    'estado': record.estado or '',
                    'tipo_nombre': record.tipo_id.name if record.tipo_id else '',
                }

            existente = False
            if valor_detectado:
                existente = Inventario.search([
                    '|', '|',
                    ('numero_serie', '=', valor_detectado),
                    ('imei_1', '=', valor_detectado),
                    ('imei_2', '=', valor_detectado),
                ], limit=1)

            if existente:
                existente.write(vals)
                return {
                    'ok': True,
                    'created': False,
                    'updated': True,
                    'id': existente.id,
                    'message': 'Se actualizó un registro existente',
                    'name': existente.name or '',
                    'numero_serie': existente.numero_serie or '',
                    'imei_1': existente.imei_1 or '',
                    'imei_2': existente.imei_2 or '',
                    'estado': existente.estado or '',
                    'tipo_nombre': existente.tipo_id.name if existente.tipo_id else '',
                }

            nuevo = Inventario.create(vals)

            return {
                'ok': True,
                'created': True,
                'updated': False,
                'id': nuevo.id,
                'message': 'Registro creado correctamente',
                'name': nuevo.name or '',
                'numero_serie': nuevo.numero_serie or '',
                'imei_1': nuevo.imei_1 or '',
                'imei_2': nuevo.imei_2 or '',
                'estado': nuevo.estado or '',
                'tipo_nombre': nuevo.tipo_id.name if nuevo.tipo_id else '',
            }

        except Exception as e:
            return {
                'ok': False,
                'created': False,
                'updated': False,
                'message': _('Error al guardar/actualizar el inventario: %s') % str(e),
            }