# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Generación de informes HTML para los informes ejecutivos de NORMA."""

from __future__ import annotations
from pathlib import Path
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone

from norma.reporting.executive import ExecutiveReport, ExecutiveReportGenerator
from norma.reporting.roadmap import RoadmapGenerator, TaskView, OperationalSummary
from norma.reporting.summary import SummaryGenerator


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Informe de Cumplimiento NORMA - {project_name}</title>
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; color: #333; background: #f8f9fa; }}
        .container {{ max-width: 1200px; margin: 0 auto; padding: 20px; }}
        header {{ background: #1a1a2e; color: white; padding: 30px 20px; border-radius: 8px 8px 0 0; margin-bottom: 0; }}
        header h1 {{ font-size: 2.5rem; margin-bottom: 10px; }}
        header .meta {{ opacity: 0.8; font-size: 1rem; }}
        .alert-critical {{ background: #fee; border-left: 4px solid #dc3545; padding: 15px; margin: 20px 0; border-radius: 4px; }}
        .alert-warning {{ background: #fff3cd; border-left: 4px solid #ffc107; padding: 15px; margin: 20px 0; border-radius: 4px; }}
        .alert-info {{ background: #d1ecf1; border-left: 4px solid #17a2b8; padding: 15px; margin: 20px 0; border-radius: 4px; }}
        .section {{ background: white; margin: 20px 0; padding: 25px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        .section h2 {{ color: #1a1a2e; border-bottom: 2px solid #1a1a2e; padding-bottom: 10px; margin-bottom: 20px; }}
        .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; margin: 20px 0; }}
        .card {{ background: #f8f9fa; padding: 20px; border-radius: 8px; text-align: center; }}
        .card h3 {{ font-size: 2.5rem; color: #1a1a2e; margin: 5px 0; }}
        .card p {{ color: #666; font-size: 0.9rem; }}
        .card.conformes h3 {{ color: #28a745; }}
        .card.no-conformes h3 {{ color: #dc3545; }}
        .card.pendientes h3 {{ color: #ffc107; }}
        .card.no-verificable h3 {{ color: #6c757d; }}
        .card.excepciones h3 {{ color: #17a2b8; }}
        table {{ width: 100%; border-collapse: collapse; margin: 15px 0; }}
        th, td {{ padding: 12px; text-align: left; border-bottom: 1px solid #dee2e6; }}
        th {{ background: #1a1a2e; color: white; font-weight: 600; }}
        tr:hover {{ background: #f8f9fa; }}
        .badge {{ display: inline-block; padding: 4px 8px; border-radius: 4px; font-size: 0.8rem; font-weight: 600; }}
        .badge-conforme {{ background: #d4edda; color: #155724; }}
        .badge-no-conforme {{ background: #f8d7da; color: #721c24; }}
        .badge-pendiente {{ background: #fff3cd; color: #856404; }}
        .badge-no-aplica {{ background: #e2e3e5; color: #383d41; }}
        .badge-no-verificable {{ background: #d6d8db; color: #383d41; }}
        .badge-excepcion {{ background: #d1ecf1; color: #0c5460; }}
        .badge-critica {{ background: #f8d7da; color: #721c24; }}
        .badge-alta {{ background: #fff3cd; color: #856404; }}
        .badge-media {{ background: #d1ecf1; color: #0c5460; }}
        .badge-baja {{ background: #d4edda; color: #155724; }}
        .task-row.critica {{ border-left: 4px solid #dc3545; }}
        .task-row.alta {{ border-left: 4px solid #ffc107; }}
        .task-row.media {{ border-left: 4px solid #17a2b8; }}
        .task-row.baja {{ border-left: 4px solid #28a745; }}
        .priority-urgente {{ background: #f8d7da; color: #721c24; }}
        .priority-alta {{ background: #fff3cd; color: #856404; }}
        .priority-media {{ background: #d1ecf1; color: #0c5460; }}
        .priority-baja {{ background: #d4edda; color: #155724; }}
        .footer {{ text-align: center; padding: 20px; color: #666; font-size: 0.85rem; }}
        .limitations {{ background: #f8f9fa; padding: 15px; border-radius: 8px; margin: 20px 0; }}
        .limitations ul {{ margin: 10px 0 0 20px; }}
        .limitations li {{ margin: 5px 0; }}
        .tabs {{ display: flex; border-bottom: 2px solid #dee2e6; margin-bottom: 20px; }}
        .tab {{ padding: 12px 24px; cursor: pointer; border-bottom: 2px solid transparent; margin-bottom: -2px; font-weight: 500; }}
        .tab.active {{ border-bottom-color: #1a1a2e; color: #1a1a2e; }}
        .tab-content {{ display: none; }}
        .tab-content.active {{ display: block; }}
        .timeline {{ position: relative; padding-left: 30px; border-left: 2px solid #dee2e6; }}
        .timeline-item {{ position: relative; padding: 15px 0 15px 20px; }}
        .timeline-item::before {{ content: ''; position: absolute; left: -31px; top: 20px; width: 12px; height: 12px; border-radius: 50%; background: #1a1a2e; border: 3px solid white; }}
        .collapsible {{ cursor: pointer; }}
        .collapsible-content {{ display: none; padding: 15px; background: #f8f9fa; border-radius: 4px; margin-top: 10px; }}
        .collapsible.active + .collapsible-content {{ display: block; }}
        @media print {{ .no-print {{ display: none; }} body {{ background: white; }} .section {{ box-shadow: none; border: 1px solid #dee2e6; }} }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>Informe de Cumplimiento NORMA</h1>
            <div class="meta">
                Proyecto: {project_name} ({project_id}) | Catálogo: {catalog_id} v{catalog_version} |
                Generado: {generated_at} por {generated_by}
            </div>
        </header>

        <div class="section">
            <h2>Resumen Ejecutivo</h2>
            <div>{executive_summary}</div>
        </div>

        <div class="section">
            <h2>Visión General de Cumplimiento</h2>
            <div class="grid">
                <div class="card conformes">
                    <h3>{conformes}</h3>
                    <p>Controles Conformes</p>
                </div>
                <div class="card no-conformes">
                    <h3>{no_conformes}</h3>
                    <p>No Conformes</p>
                </div>
                <div class="card pendientes">
                    <h3>{pendientes}</h3>
                    <p>Pendientes</p>
                </div>
                <div class="card no-verificable">
                    <h3>{no_verificable}</h3>
                    <p>No Verificables</p>
                </div>
                <div class="card excepciones">
                    <h3>{excepciones}</h3>
                    <p>Excepciones</p>
                </div>
            </div>
            <p><strong>Tasa de cumplimiento:</strong> {compliance_rate:.1f}% ({compliant}/{total} controles)</p>
            {compliance_table}
        </div>

        {critical_controls_section}

        <div class="section">
            <h2>Roadmap de Remediación</h2>
            {roadmap_summary}
            <div class="tabs" role="tablist">
                <button class="tab active" role="tab" data-tab="pending">Pendientes ({pending_count})</button>
                <button class="tab" role="tab" data-tab="in-progress">En Progreso ({in_progress_count})</button>
                <button class="tab" role="tab" data-tab="blocked">Bloqueadas ({blocked_count})</button>
                <button class="tab" role="tab" data-tab="completed">Completadas ({completed_count})</button>
            </div>
            <div class="tab-content active" data-tab="pending">{pending_tasks_table}</div>
            <div class="tab-content" data-tab="in-progress">{in_progress_tasks_table}</div>
            <div class="tab-content" data-tab="blocked">{blocked_tasks_table}</div>
            <div class="tab-content" data-tab="completed">{completed_tasks_table}</div>
        </div>

        <div class="section">
            <h2>Decisiones y Excepciones</h2>
            <div class="grid">
                <div class="card">
                    <h3>{decisions_total}</h3>
                    <p>Decisiones Totales</p>
                </div>
                <div class="card">
                    <h3>{exceptions_active}</h3>
                    <p>Excepciones Activas</p>
                </div>
            </div>
            {decisions_table}
            {exceptions_table}
        </div>

        <div class="section limitations">
            <h2>Limitaciones y Advertencias</h2>
            <ul>{limitations_list}</ul>
        </div>

        <footer class="footer">
            Informe generado por NORMA v{version} el {generated_at} por {generated_by} |
            No sustituye asesoramiento jurídico ni certificación oficial
        </footer>
    </div>

    <script>
        // Cambio de pestañas
        document.querySelectorAll('.tab').forEach(tab => {{
            tab.addEventListener('click', () => {{
                document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
                document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
                tab.classList.add('active');
                document.querySelector('[data-tab="' + tab.dataset.tab + '"]').classList.add('active');
            }});
        }});

        // Secciones plegables
        document.querySelectorAll('.collapsible').forEach(btn => {{
            btn.addEventListener('click', () => {{
                btn.classList.toggle('active');
            }});
        }});
    </script>
</body>
</html>
"""


class HTMLReportGenerator:
    """Genera informes HTML ejecutivos a partir de los datos de la evaluación."""

    def __init__(self):
        self.template = HTML_TEMPLATE

    def generate(
        self,
        project_id: str,
        catalog_id: str,
        catalog_version: str,
        generated_at: str,
        generated_by: str,
        conformes: int,
        no_conformes: int,
        pendientes: int,
        no_verificable: int,
        excepciones: int,
        total: int,
        compliant: int,
        compliance_rate: float,
        compliance_table: str,
        critical_controls_section: str,
        roadmap_summary: Dict,
        pending_tasks_table: str,
        in_progress_tasks_table: str,
        blocked_tasks_table: str,
        completed_tasks_table: str,
        decisions_total: int,
        exceptions_active: int,
        decisions_table: str,
        exceptions_table: str,
        limitations_list: str,
        version: str = "1.0",
        project_name: str = "",
        executive_summary: str = "",
    ) -> str:
        """Genera el informe HTML a partir de los datos."""
        # Calcula los conteos de las pestañas
        pending_count = roadmap_summary.get("pending", 0)
        in_progress_count = roadmap_summary.get("in_progress", 0)
        blocked_count = roadmap_summary.get("blocked", 0)
        completed_count = roadmap_summary.get("completed", 0)

        return self.template.format(
            project_name=project_name,
            project_id=project_id,
            catalog_id=catalog_id,
            catalog_version=catalog_version,
            generated_at=generated_at,
            generated_by=generated_by,
            conformes=compliant,  # incluye conformes + no_aplica
            no_conformes=no_conformes,
            pendientes=pendientes,
            no_verificable=no_verificable,
            excepciones=excepciones,
            total=total,
            compliant=compliant,
            compliance_rate=compliance_rate,
            compliance_table=compliance_table,
            critical_controls_section=critical_controls_section,
            roadmap_summary=self._format_roadmap_summary(roadmap_summary),
            pending_tasks_table=pending_tasks_table,
            in_progress_tasks_table=in_progress_tasks_table,
            blocked_tasks_table=blocked_tasks_table,
            completed_tasks_table=completed_tasks_table,
            pending_count=pending_count,
            in_progress_count=in_progress_count,
            blocked_count=blocked_count,
            completed_count=completed_count,
            decisions_total=decisions_total,
            exceptions_active=exceptions_active,
            decisions_table=decisions_table,
            exceptions_table=exceptions_table,
            limitations_list=limitations_list,
            version=version,
            executive_summary=executive_summary,
        )

    def _format_roadmap_summary(self, rs: Dict) -> str:
        if not rs:
            return "<p>No hay tareas de remediación.</p>"

        parts = [
            f"<p><strong>Total de tareas:</strong> {rs.get('total_tasks', 0)}</p>",
            f"<p><strong>Por prioridad:</strong> "
            f"Urgente: {rs.get('by_priority', {}).get('URGENTE', 0)}, "
            f"Alta: {rs.get('by_priority', {}).get('ALTA', 0)}, "
            f"Media: {rs.get('by_priority', {}).get('MEDIA', 0)}, "
            f"Baja: {rs.get('by_priority', {}).get('BAJA', 0)}</p>",
            f"<p><strong>En ruta crítica:</strong> {rs.get('critical_path_tasks', 0)}</p>",
        ]
        if rs.get("top_5_priority"):
            parts.append("<h4>Top 5 Prioritarias:</h4><ul>")
            for t in rs["top_5_priority"]:
                parts.append(f"<li>{t['task_id']}: {t['title']} - {t['priority']} ({t['score']}) - Criticidad: {t['criticality']}</li>")
            parts.append("</ul>")
        return "\n".join(parts)

    def generate_from_report(self, report, output_path: Optional[Path] = None) -> str:
        """Genera el HTML a partir de un objeto ExecutiveReport."""
        # Extraería los datos del informe
        # ... la implementación extraería todos los campos necesarios
        # Por ahora, devuelve la plantilla con marcadores de posición
        return self.template.format(
            project_name=report.project.get("name", ""),
            project_id=report.project.get("id", ""),
            catalog_id=report.assessment.get("catalog_id", ""),
            catalog_version=report.assessment.get("catalog_version", ""),
            generated_at=report.generated_at,
            generated_by=report.generated_by,
            conformes=report.compliance_overview.get("compliant", 0),
            no_conformes=report.compliance_overview.get("state_distribution", {}).get("NO_CONFORME", 0),
            pendientes=report.compliance_overview.get("state_distribution", {}).get("PENDIENTE", 0),
            no_verificable=report.compliance_overview.get("state_distribution", {}).get("NO_VERIFICABLE", 0),
            excepciones=report.compliance_overview.get("state_distribution", {}).get("EXCEPCION_ACEPTADA", 0),
            total=report.compliance_overview.get("total_controls", 0),
            compliant=report.compliance_overview.get("compliant", 0),
            compliance_rate=report.compliance_overview.get("compliance_rate", 0),
            compliance_table="",
            critical_controls_section="",
            roadmap_summary=self._format_roadmap_summary(report.roadmap_summary),
            pending_tasks_table="",
            in_progress_tasks_table="",
            blocked_tasks_table="",
            completed_tasks_table="",
            pending_count=0,
            in_progress_count=0,
            blocked_count=0,
            completed_count=0,
            decisions_total=report.decisions_summary.get("total", 0),
            exceptions_active=report.exceptions_summary.get("active", 0),
            decisions_table="",
            exceptions_table="",
            limitations_list="",
            version=report.version,
        )

    def _format_task_table(self, tasks: List[TaskView], title: str) -> str:
        if not tasks:
            return f"<p>{title}: No hay tareas.</p>"

        rows = []
        for tv in tasks:
            task = tv.task
            priority_class = f"priority-{tv.effective_priority.level.value.lower()}"
            critical_class = tv.task.criticidad_intrinseca.lower()

            rows.append(f"""
            <tr class="task-row {critical_class}">
                <td>{task.id}</td>
                <td>{task.titulo}</td>
                <td><span class="badge {priority_class}">{tv.effective_priority.level.value}</span></td>
                <td><span class="badge badge-{critical_class}">{task.criticidad_intrinseca}</span></td>
                <td>{task.estado.value}</td>
                <td>{', '.join(task.depende_de) if task.depende_de else '-'}</td>
                <td>{task.vencimiento or '-'}</td>
            </tr>
            """)

        return f"""
        <h4>{title}</h4>
        <table>
            <thead>
                <tr><th>ID</th><th>Título</th><th>Prioridad</th><th>Criticidad</th><th>Estado</th><th>Depende de</th><th>Vence</th></tr>
            </thead>
            <tbody>
                {''.join(rows)}
            </tbody>
        </table>
        """

    def _generate_compliance_table(self, by_crit: Dict, by_domain: Dict) -> str:
        # Tabla de criticidad
        crit_rows = []
        for crit, states in by_crit.items():
            badge_class = f"badge-{crit.lower()}"
            crit_rows.append(f"""
            <tr>
                <td><span class="badge {badge_class}">{crit}</span></td>
                <td>{states.get('CONFORME', 0)}</td>
                <td>{states.get('NO_CONFORME', 0)}</td>
                <td>{states.get('PENDIENTE', 0)}</td>
                <td>{states.get('NO_VERIFICABLE', 0)}</td>
                <td>{states.get('EXCEPCION_ACEPTADA', 0)}</td>
            </tr>
            """)

        return f"""
        <h4>Por Criticidad</h4>
        <table>
            <thead><tr><th>Criticidad</th><th>Conformes</th><th>No Conformes</th><th>Pendientes</th><th>No Verificable</th><th>Excepciones</th></tr></thead>
            <tbody>{''.join(crit_rows)}</tbody>
        </table>
        """

    def _generate_critical_controls_section(self, report) -> str:
        # Extraería las violaciones de controles críticos del informe
        # Por ahora devuelve un marcador de posición
        return """
        <div class="section">
            <h2>Controles Críticos No Excepcionables</h2>
            <p>Los siguientes controles no admiten excepciones por ser requisitos legales obligatorios:</p>
            <ul>
                <li><strong>RGPD Art. 6</strong>: Base jurídica para el tratamiento (Bloqueado)</li>
                <li><strong>RGPD Art. 33</strong>: Notificación de brechas en 72h (Bloqueado + Incidente automático)</li>
                <li><strong>RGPD Art. 12-22</strong>: Derechos de los interesados (Bloqueado)</li>
                <li><strong>ENS Art. 22</strong>: Continuidad del negocio (Bloqueado)</li>
                <li><strong>IA Act Art. 9</strong>: Gestión de riesgos IA alto riesgo (Bloqueado)</li>
                <li><strong>IA Act Art. 14</strong>: Supervisión humana efectiva (Bloqueado + Bloquea despliegue)</li>
                <li><strong>IA Act Art. 15</strong>: Precisión, robustez, ciberseguridad (Bloqueado)</li>
                <li><strong>CRA</strong>: Requisitos esenciales ciberseguridad (Bloqueado)</li>
            </ul>
        </div>
        """

    def _generate_limitations_list(self, limitations: List[str]) -> str:
        return "\n".join(f"<li>{lim}</li>" for lim in limitations)


def generate_html_report(
    executive_report,
    output_path: Optional[Path] = None,
) -> str:
    """Función de conveniencia para generar HTML a partir de un ExecutiveReport."""
    generator = HTMLReportGenerator()
    html = generator.generate_from_report(executive_report)
    if output_path:
        output_path.write_text(html, encoding="utf-8")
    return html