from odoo import models, fields, api, _
from markupsafe import Markup
from datetime import date


class DashboardTI(models.Model):
    _name = 'gestion.dashboard_ti'
    _description = 'Dashboard Gestión Sistemas TI'
    _rec_name = 'id'

    # ---------------------------
    # KPIs Equipos
    # ---------------------------
    equipos_total = fields.Integer(
        string='Equipos Totales',
        compute='_compute_kpis',
        readonly=True,
    )
    equipos_disponibles = fields.Integer(
        string='Equipos Disponibles',
        compute='_compute_kpis',
        readonly=True,
    )
    equipos_ocupados = fields.Integer(
        string='Equipos Asignados',
        compute='_compute_kpis',
        readonly=True,
    )

    # ---------------------------
    # KPIs Inventario de equipos
    # ---------------------------
    inv_total = fields.Integer(
        string='Ítems de Inventario Totales',
        compute='_compute_kpis',
        readonly=True,
    )
    inv_asignados = fields.Integer(
        string='Ítems Asignados',
        compute='_compute_kpis',
        readonly=True,
    )
    inv_disponibles = fields.Integer(
        string='Ítems Disponibles',
        compute='_compute_kpis',
        readonly=True,
    )

    # ---------------------------
    # KPIs Licencias
    # ---------------------------
    licencias_total = fields.Integer(
        string='Licencias Totales',
        compute='_compute_kpis',
        readonly=True,
    )
    licencias_asignadas = fields.Integer(
        string='Licencias Asignadas',
        compute='_compute_kpis',
        readonly=True,
    )
    licencias_disponibles = fields.Integer(
        string='Licencias Disponibles',
        compute='_compute_kpis',
        readonly=True,
    )

    # ---------------------------
    # KPIs Mantenimientos TI
    # ---------------------------
    mtto_total = fields.Integer(
        string='Mantenimientos Totales',
        compute='_compute_kpis',
        readonly=True,
        help='Cantidad total de mantenimientos registrados.',
    )
    mtto_pendientes = fields.Integer(
        string='Mantenimientos Pendientes',
        compute='_compute_kpis',
        readonly=True,
        help='Mantenimientos no realizados ni cancelados.',
    )
    mtto_realizados = fields.Integer(
        string='Mantenimientos Realizados',
        compute='_compute_kpis',
        readonly=True,
    )

    # ---------------------------
    # HTML Dashboard
    # ---------------------------
    proximos_mantenimientos_html = fields.Html(
        string='Próximos mantenimientos',
        compute='_compute_proximos_mantenimientos_html',
        sanitize=False,
        readonly=True,
    )

    # --------------------------------------------------
    # Helpers
    # --------------------------------------------------
    @api.model
    def _get_estado_equipo_ids(self, *names):
        return self.env['gestion.estado_equipo'].search([
            ('name', 'in', list(names))
        ]).ids

    @api.model
    def _get_estado_mantenimiento(self, name):
        return self.env['gestion.estado_mantenimiento'].search([
            ('name', '=', name)
        ], limit=1)

    def _safe_text(self, value):
        """Retorna texto seguro o vacío"""
        return value or ''

    # --------------------------------------------------
    # Compute principal
    # --------------------------------------------------
    def _compute_kpis(self):
        Equipo = self.env['gestion.equipo']
        InvEquip = self.env['inventarios.inventario']
        InvLic = self.env['inventario.licencias']
        MttoTI = self.env['gestion.mantenimiento_ti']

        estado_disp_ids = self._get_estado_equipo_ids('Disponible')
        estado_ocup_ids = self._get_estado_equipo_ids('Asignado', 'Ocupado', 'En uso')

        estado_realizado = self._get_estado_mantenimiento('Realizado')
        estado_cancelado = self._get_estado_mantenimiento('Cancelado')

        equipos_total = Equipo.search_count([])
        equipos_disponibles = Equipo.search_count([
            ('estado_id', 'in', estado_disp_ids)
        ]) if estado_disp_ids else 0
        equipos_ocupados = Equipo.search_count([
            ('estado_id', 'in', estado_ocup_ids)
        ]) if estado_ocup_ids else 0

        inv_total = InvEquip.search_count([
            ('activo', '=', True),
        ])
        inv_asignados = InvEquip.search_count([
            ('activo', '=', True),
            ('estado', '=', 'asignado'),
        ])
        inv_disponibles = InvEquip.search_count([
            ('activo', '=', True),
            ('estado', '=', 'disponible'),
        ])

        licencias_activas = InvLic.search([('activo', '=', True)])
        licencias_total = sum(licencias_activas.mapped('cantidad_stock')) if licencias_activas else 0

        licencias_asignadas_rs = licencias_activas.filtered(
            lambda l: l.estado == 'asignado'
        )
        licencias_asignadas = sum(
            licencias_asignadas_rs.mapped('cantidad_stock')
        ) if licencias_asignadas_rs else 0

        licencias_disponibles = max(
            licencias_total - licencias_asignadas,
            0,
        )

        mtto_total = MttoTI.search_count([])
        mtto_realizados = MttoTI.search_count([
            ('estado_mantenimiento_id', '=', estado_realizado.id)
        ]) if estado_realizado else 0

        dominio_pendientes = []
        if estado_realizado:
            dominio_pendientes.append(
                ('estado_mantenimiento_id', '!=', estado_realizado.id)
            )
        if estado_cancelado:
            dominio_pendientes.append(
                ('estado_mantenimiento_id', '!=', estado_cancelado.id)
            )

        mtto_pendientes = MttoTI.search_count(dominio_pendientes) if dominio_pendientes else mtto_total

        for rec in self:
            rec.equipos_total = equipos_total
            rec.equipos_disponibles = equipos_disponibles
            rec.equipos_ocupados = equipos_ocupados

            rec.inv_total = inv_total
            rec.inv_asignados = inv_asignados
            rec.inv_disponibles = inv_disponibles

            rec.licencias_total = licencias_total
            rec.licencias_asignadas = licencias_asignadas
            rec.licencias_disponibles = licencias_disponibles

            rec.mtto_total = mtto_total
            rec.mtto_realizados = mtto_realizados
            rec.mtto_pendientes = mtto_pendientes

    def _compute_proximos_mantenimientos_html(self):
        """Genera la tabla HTML de próximos mantenimientos"""
        MttoTI = self.env['gestion.mantenimiento_ti']
        estado_realizado = self._get_estado_mantenimiento('Realizado')
        estado_cancelado = self._get_estado_mantenimiento('Cancelado')

        domain = []
        if estado_realizado:
            domain.append(('estado_mantenimiento_id', '!=', estado_realizado.id))
        if estado_cancelado:
            domain.append(('estado_mantenimiento_id', '!=', estado_cancelado.id))

        # Ordenar por fecha_prevista ascendente
        mantenimientos = MttoTI.search(domain, order='fecha_prevista asc', limit=5)

        rows = ""
        for mtto in mantenimientos:
            # EQUIPO: mostrar equipo_id.display_name
            equipo = self._safe_text(mtto.equipo_id.display_name if mtto.equipo_id else 'Sin equipo')
            
            # RESPONSABLE: mostrar usuario_id.name
            responsable = self._safe_text(mtto.usuario_id.name if mtto.usuario_id else 'Sin asignar')
            
            # FECHA: mostrar fecha_prevista
            fecha_txt = self._safe_text(str(mtto.fecha_prevista) if mtto.fecha_prevista else '-')
            
            # BADGE: determinar según estado y fecha
            badge_text, badge_class = self._get_mtto_estado_badge(mtto)

            rows += f"""
                <tr>
                    <td>{equipo}</td>
                    <td>{responsable}</td>
                    <td>{fecha_txt}</td>
                    <td><span class="ti-badge {badge_class}">{badge_text}</span></td>
                </tr>
            """

        if not rows:
            rows = """
                <tr>
                    <td colspan="4" class="ti-empty-cell">
                        No hay mantenimientos próximos para mostrar.
                    </td>
                </tr>
            """

        html = f"""
            <div class="ti-card ti-table-card">
                <div class="ti-card-title">Próximos mantenimientos</div>
                <div class="ti-card-subtitle">Lista corta para acción rápida</div>

                <table class="ti-maint-table">
                    <thead>
                        <tr>
                            <th>Equipo</th>
                            <th>Responsable</th>
                            <th>Fecha</th>
                            <th>Estado</th>
                        </tr>
                    </thead>
                    <tbody>
                        {rows}
                    </tbody>
                </table>

                <div class="ti-table-note">
                    Esta tabla se genera automáticamente con los próximos mantenimientos registrados en Odoo.
                </div>
            </div>
        """

        for rec in self:
            rec.proximos_mantenimientos_html = Markup(html)

    def _get_mtto_estado_badge(self, mtto):
        """Determina el texto y clase del badge según el estado del mantenimiento"""
        estado = ''
        if mtto.estado_mantenimiento_id:
            estado = (mtto.estado_mantenimiento_id.name or '').strip()

        estado_lower = estado.lower()

        # Prioridad por nombre de estado
        if 'venc' in estado_lower:
            return estado or 'Vencido', 'ti-badge-danger'
        if 'realiz' in estado_lower or 'hecho' in estado_lower:
            return estado or 'Realizado', 'ti-badge-success'
        if 'program' in estado_lower:
            return estado or 'Programado', 'ti-badge-success'
        if 'pend' in estado_lower or 'próx' in estado_lower or 'prox' in estado_lower:
            return estado or 'Próximo', 'ti-badge-warning'
        if 'cancel' in estado_lower:
            return estado or 'Cancelado', 'ti-badge-danger'

        # Si no detectó por nombre, revisar la fecha
        if mtto.fecha_prevista:
            try:
                hoy = date.today()
                fecha_obj = fields.Date.to_date(mtto.fecha_prevista)
                if fecha_obj < hoy:
                    return 'Vencido', 'ti-badge-danger'
                return 'Próximo', 'ti-badge-warning'
            except Exception:
                pass

        return estado or 'Programado', 'ti-badge-success'

    # --------------------------------------------------
    # Acción de apertura
    # --------------------------------------------------
    @api.model
    def action_open_dashboard(self):
        dashboard = self.search([], limit=1)
        if not dashboard:
            dashboard = self.create({})

        return {
            'type': 'ir.actions.act_window',
            'name': _('Tablero'),
            'res_model': 'gestion.dashboard_ti',
            'view_mode': 'form',
            'views': [(self.env.ref('gestion_equipos_ti.view_dashboard_ti_form').id, 'form')],
            'res_id': dashboard.id,
            'target': 'current',
            'flags': {
                'initial_mode': 'view',
            },
            'context': dict(self.env.context, no_breadcrumbs=True),
        }