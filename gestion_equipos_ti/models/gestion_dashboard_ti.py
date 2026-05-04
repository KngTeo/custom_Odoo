from collections import OrderedDict
from dateutil.relativedelta import relativedelta

from odoo import models, fields, api, _


class GestionDashboardTI(models.Model):
    _inherit = 'gestion.dashboard_ti'

    @api.model
    def get_dashboard_data(self):
        Equipo = self.env['gestion.equipo']
        Inventario = self.env['inventarios.inventario']
        Licencia = self.env['gestion.licencia']
        InvLic = self.env['inventario.licencias']
        Mantenimiento = self.env['gestion.mantenimiento_ti']
        Asignacion = self.env['gestion.asignacion']

        today = fields.Date.context_today(self)

        # ---------------------------
        # KPIs Equipos
        # ---------------------------
        equipos_total = Equipo.search_count([])

        equipos_disponibles = Equipo.search_count([
            ('estado_id.name', '=', 'Disponible')
        ])

        equipos_asignados = Equipo.search_count([
            ('estado_id.name', 'in', ['Asignado', 'Ocupado', 'En uso'])
        ])

        # ---------------------------
        # KPIs Inventario
        # ---------------------------
        inv_total = Inventario.search_count([
            ('activo', '=', True),
        ])
        inv_disponibles = Inventario.search_count([
            ('activo', '=', True),
            ('estado', '=', 'disponible'),
        ])
        inv_asignados = Inventario.search_count([
            ('activo', '=', True),
            ('estado', '=', 'asignado'),
        ])

        # ---------------------------
        # KPIs Licencias
        # ---------------------------
        licencias_inventario = InvLic.search([
            ('activo', '=', True),
        ])
        licencias_total = sum(licencias_inventario.mapped('cantidad_stock')) if licencias_inventario else 0
        licencias_disponibles = sum(
            licencias_inventario.filtered(lambda l: l.estado == 'disponible').mapped('cantidad_stock')
        ) if licencias_inventario else 0
        licencias_asignadas = Licencia.search_count([
            ('estado', '=', 'asignado')
        ])

        # ---------------------------
        # KPIs Mantenimientos
        # ---------------------------
        mtto_total = Mantenimiento.search_count([])
        mtto_realizados = Mantenimiento.search_count([
            ('estado_mantenimiento_id.name', '=', 'Realizado')
        ])
        mtto_pendientes = Mantenimiento.search_count([
            ('estado_mantenimiento_id.name', 'not in', ['Realizado', 'Cancelado'])
        ])

        # ---------------------------
        # Chart: Equipos por estado
        # ---------------------------
        estados = self.env['gestion.estado_equipo'].search([])
        equipos_estado_labels = []
        equipos_estado_values = []

        for estado in estados:
            count_estado = Equipo.search_count([('estado_id', '=', estado.id)])
            if count_estado:
                equipos_estado_labels.append(estado.name)
                equipos_estado_values.append(count_estado)

        # ---------------------------
        # Chart: Asignaciones últimos 6 meses
        # ---------------------------
        meses_map = OrderedDict()
        for i in range(5, -1, -1):
            dt = today - relativedelta(months=i)
            key = dt.strftime('%Y-%m')
            meses_map[key] = {
                'label': dt.strftime('%b'),
                'value': 0,
            }

        asignaciones = Asignacion.search([
            ('fecha_asignacion', '>=', (today - relativedelta(months=5)).replace(day=1))
        ])

        for asignacion in asignaciones:
            if asignacion.fecha_asignacion:
                key = asignacion.fecha_asignacion.strftime('%Y-%m')
                if key in meses_map:
                    meses_map[key]['value'] += 1

        asignaciones_mes_labels = [item['label'] for item in meses_map.values()]
        asignaciones_mes_values = [item['value'] for item in meses_map.values()]

        # ---------------------------
        # Alertas operativas
        # ---------------------------
        equipos_sin_acta = Equipo.search_count([
            ('empleado_id', '!=', False),
            ('numero_acta_entrega', '=', False),
        ])

        mantenimientos_proximos = Mantenimiento.search_count([
            ('fecha_prevista', '>=', today),
            ('fecha_prevista', '<=', today + relativedelta(days=15)),
            ('estado_mantenimiento_id.name', 'not in', ['Realizado', 'Cancelado']),
        ])

        licencias_proximas = 0

        inventario_saludable = inv_disponibles > 0

        alerts = []

        if equipos_sin_acta:
            alerts.append({
                'type': 'danger',
                'title': _('%s equipos sin acta de entrega') % equipos_sin_acta,
                'text': _('Están asignados a empleado pero aún no tienen soporte documental.'),
            })

        if mantenimientos_proximos:
            alerts.append({
                'type': 'warning',
                'title': _('%s mantenimientos próximos') % mantenimientos_proximos,
                'text': _('Se deben ejecutar en los próximos 15 días para evitar vencimientos.'),
            })

        if inventario_saludable:
            alerts.append({
                'type': 'success',
                'title': _('Inventario con stock saludable'),
                'text': _('Hay disponibilidad suficiente en inventario activo.'),
            })

        if licencias_proximas:
            alerts.append({
                'type': 'danger',
                'title': _('%s licencias vencen este mes') % licencias_proximas,
                'text': _('Conviene renovarlas o reasignarlas antes del cierre del periodo.'),
            })

        if not alerts:
            alerts.append({
                'type': 'success',
                'title': _('Sin alertas críticas'),
                'text': _('El tablero no detecta novedades urgentes en este momento.'),
            })

        # ---------------------------
        # Tabla: Próximos mantenimientos
        # ---------------------------
        proximos_mtto = Mantenimiento.search([
            ('fecha_prevista', '!=', False),
            ('estado_mantenimiento_id.name', 'not in', ['Realizado', 'Cancelado']),
        ], order='fecha_prevista asc', limit=8)

        rows_mtto = []
        for rec in proximos_mtto:
            empleado = rec.equipo_id.empleado_id.name if rec.equipo_id and rec.equipo_id.empleado_id else _('Sin asignar')

            badge_class = 'badge-success'
            badge_text = _('Programado')

            if rec.fecha_prevista:
                if rec.fecha_prevista < today:
                    badge_class = 'badge-danger'
                    badge_text = _('Vencido')
                elif rec.fecha_prevista <= today + relativedelta(days=15):
                    badge_class = 'badge-warning'
                    badge_text = _('Próximo')

            rows_mtto.append({
                'equipo': rec.equipo_id.numero_serie or rec.equipo_id.codigo_interno or rec.equipo_id.display_name,
                'empleado': empleado,
                'fecha': fields.Date.to_string(rec.fecha_prevista) if rec.fecha_prevista else '',
                'estado_badge': badge_text,
                'estado_badge_class': badge_class,
            })

        # ---------------------------
        # Respuesta final
        # ---------------------------
        return {
            'kpis': {
                'equipos_total': equipos_total,
                'equipos_disponibles': equipos_disponibles,
                'equipos_asignados': equipos_asignados,
                'inv_total': inv_total,
                'inv_disponibles': inv_disponibles,
                'inv_asignados': inv_asignados,
                'licencias_total': licencias_total,
                'licencias_disponibles': licencias_disponibles,
                'licencias_asignadas': licencias_asignadas,
                'mtto_total': mtto_total,
                'mtto_pendientes': mtto_pendientes,
                'mtto_realizados': mtto_realizados,
            },
            'charts': {
                'equipos_estado': {
                    'labels': equipos_estado_labels,
                    'values': equipos_estado_values,
                },
                'asignaciones_mes': {
                    'labels': asignaciones_mes_labels,
                    'values': asignaciones_mes_values,
                },
            },
            'alerts': alerts,
            'proximos_mantenimientos': rows_mtto,
            'meta': {
                'last_update': fields.Datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            }
        }