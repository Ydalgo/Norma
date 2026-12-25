# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Generación de informes HTML para los informes ejecutivos de NORMA."""

from __future__ import annotations
from pathlib import Path
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone

from norma.dependencias import (
    INFORME_CSS_NAME,
    INFORME_HTML_NAME,
    INFORME_JS_NAME,
    leer_activo_web,
)
from norma.reporting.executive import ExecutiveReport, ExecutiveReportGenerator
from norma.reporting.roadmap import RoadmapGenerator, TaskView, OperationalSummary
from norma.reporting.summary import SummaryGenerator


def _cargar_plantilla() -> str:
    """Compone HTML, CSS y JS empaquetados en una plantilla formateable."""
    html = leer_activo_web(INFORME_HTML_NAME)
    css = leer_activo_web(INFORME_CSS_NAME).replace("{", "{{").replace("}", "}}")
    js = leer_activo_web(INFORME_JS_NAME).replace("{", "{{").replace("}", "}}")
    return html.replace("{css}", css).replace("{js}", js)


HTML_TEMPLATE = _cargar_plantilla()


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