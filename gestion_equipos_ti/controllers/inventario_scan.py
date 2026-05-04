from odoo import http
from odoo.http import request


class InventarioScanController(http.Controller):

    @http.route(
        '/api/inventario/scan',
        type='json',
        auth='public',      # luego podemos subirlo a 'user' o 'token'
        methods=['POST'],
        csrf=False
    )
    def scan_inventario(self, **kwargs):
        """
        Endpoint para consulta rápida de inventario TI por IMEI o número de serie.

        Espera un JSON-RPC con:
        {
          "jsonrpc": "2.0",
          "method": "call",
          "params": {
            "token": "TOKEN_INTERNO",
            "tipo": "imei" | "serial" | "auto",
            "valor": "texto escaneado"
          },
          "id": 1
        }
        """
        # --- seguridad mínima ---
        token = kwargs.get('token')
        if token != 'TOKEN_INTERNO_CAMBIA_ESTO':
            return {
                'ok': False,
                'error': 'Token inválido'
            }

        tipo = (kwargs.get('tipo') or 'auto').strip().lower()
        raw_valor = kwargs.get('valor') or ''
        valor = raw_valor.strip()

        if not valor:
            return {
                'ok': False,
                'error': 'No se recibió ningún valor'
            }

        Inventario = request.env['inventarios.inventario'].sudo()

        # --- construir dominio según tipo ---
        domain = []
        if tipo == 'imei':
            domain = [
                '|',
                ('imei_1', '=', valor),
                ('imei_2', '=', valor),
            ]
        elif tipo == 'serial':
            domain = [('numero_serie', '=', valor)]
        else:
            # auto: probar imei_1, imei_2 y numero_serie
            domain = ['|',
                      '|',
                      ('imei_1', '=', valor),
                      ('imei_2', '=', valor),
                      ('numero_serie', '=', valor)]

        record = Inventario.search(domain, limit=1)

        if not record:
            return {
                'ok': True,
                'found': False,
                'valor': valor,
                'message': 'No se encontró ningún registro en inventarios.inventario'
            }

        # construir respuesta 
        return {
            'ok': True,
            'found': True,
            'record_id': record.id,
            'name': record.name,
            'numero_serie': record.numero_serie or '',
            'imei_1': record.imei_1 or '',
            'imei_2': record.imei_2 or '',
            'es_celular': record.es_celular,
            'estado': record.estado,
            'empleado_id': record.empleado_id.id if record.empleado_id else False,
            'empleado_nombre': record.empleado_id.name if record.empleado_id else '',
            'equipo_id': record.equipo_id.id if record.equipo_id else False,
            'equipo_nombre': record.equipo_id.display_name if record.equipo_id else '',
        }