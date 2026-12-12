# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Generación de informes ejecutivos para NORMA."""

from __future__ import annotations
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from pathlib import Path

from norma.domain.entities import (
    Project,
    Assessment,
    Finding,
    Decision,
    Exception_,
    RoadmapTask,
    Requirement,
    Evidence,
)
from norma.domain.states import ComplianceState, DecisionState, TaskState
from norma.reporting.roadmap import RoadmapGenerator, OperationalSummary
from norma.reporting.summary import SummaryGenerator
from norma.evaluation.critical_controls import CriticalControlPolicy, NonExceptionableControl


@dataclass
class ExecutiveReport:
    """Informe ejecutivo completo para la dirección."""
    project: Dict
    assessment: Dict
    executive_summary: str
    compliance_overview: Dict
    risk_assessment: Dict
    roadmap_summary: Dict
    decisions_summary: Dict
    exceptions_summary: Dict
    limitations: List[str]
    generated_at: str
    generated_by: str
    version: str = "1.0"

    def to_dict(self) -> Dict:
        return {
            "project": self.project,
            "assessment": self.assessment,
            "executive_summary": self.executive_summary,
            "compliance_overview": self.compliance_overview,
            "risk_assessment": self.risk_assessment,
            "roadmap_summary": self.roadmap_summary,
            "decisions_summary": self.decisions_summary,
            "exceptions_summary": self.exceptions_summary,
            "limitations": self.limitations,
            "generated_at": self.generated_at,
            "generated_by": self.generated_by,
            "version": self.version,
        }


class ExecutiveReportGenerator:
    """Genera informes de cumplimiento de nivel ejecutivo."""

    def __init__(
        self,
        project: Project,
        assessment: Assessment,
        findings: List[Finding],
        decisions: List[Decision],
        exceptions: List[Exception_],
        tasks: List[RoadmapTask],
        requirements: List[Requirement],
        critical_control_policy: Optional[CriticalControlPolicy] = None,
        project_root: Optional[str] = None,
    ):
        self.project = project
        self.assessment = assessment
        self.findings = findings
        self.decisions = decisions
        self.exceptions = exceptions
        self.tasks = tasks
        self.requirements = {r.id: r for r in findings}
        self.critical_control_policy = critical_control_policy
        self.project_root = Path(project_root) if project_root else Path.cwd()

        # Construye los índices de búsqueda
        self.findings_by_id = {f.id: f for f in findings}
        self.decisions_by_finding = defaultdict(list)
        for d in decisions:
            self.decisions_by_finding[d.finding_id].append(d)
        self.exceptions_by_finding = defaultdict(list)
        for e in exceptions:
            self.exceptions_by_finding[e.finding_id].append(e)
        self.tasks_by_finding = defaultdict(list)
        for t in tasks:
            self.tasks_by_finding[t.finding_id].append(t)

        # Inicializa los generadores
        self.roadmap_generator = RoadmapGenerator(
            project=project,
            assessment=assessment,
            findings=findings,
            tasks=tasks,
            decisions=decisions,
            exceptions=exceptions,
            requirements=[],
            critical_control_policy=critical_control_policy,
        )
        self.summary_generator = SummaryGenerator(
            project_id=project.id,
            project_name=project.nombre,
            findings=findings,
            requirements={r.id: r for r in findings},
            assessment_id=assessment.id,
            catalog_id=assessment.catalogo_id,
            catalog_version=assessment.version_catalogo,
        )

        self.non_exceptionable = NonExceptionableControl(critical_control_policy) if critical_control_policy else None

    def generate(self, generated_by: str = "NORMA Engine") -> ExecutiveReport:
        """Genera el informe ejecutivo completo."""
        operational_summary = self.roadmap_generator.generate_operational_summary()
        detailed_roadmap = self.roadmap_generator.generate_detailed_roadmap()

        return ExecutiveReport(
            project=self._project_summary(),
            assessment=self._assessment_summary(),
            executive_summary=self._generate_executive_summary(),
            compliance_overview=self._compliance_overview(),
            risk_assessment=self._risk_assessment(),
            roadmap_summary=self._roadmap_summary(detailed_roadmap),
            decisions_summary=self._decisions_summary(),
            exceptions_summary=self._exceptions_summary(),
            limitations=self._limitations(),
            generated_at=datetime.now(timezone.utc).isoformat(),
            generated_by=generated_by,
        )

    def _project_summary(self) -> Dict:
        return {
            "id": self.project.id,
            "name": self.project.nombre,
            "description": self.project.descripcion,
            "profile": self.project.perfil.to_dict() if self.project.perfil else {},
            "created_at": self.project.creado_en,
        }

    def _assessment_summary(self) -> Dict:
        return {
            "id": self.assessment.id,
            "catalog_id": self.assessment.catalogo_id,
            "catalog_version": self.assessment.version_catalogo,
            "started_at": self.assessment.iniciada_en,
            "completed_at": self.assessment.completada_en,
            "evaluated_by": self.assessment.evaluado_por,
            "reviewed_by": self.assessment.revisado_por,
        }

    def _generate_executive_summary(self) -> str:
        state_counts = defaultdict(int)
        for f in self.findings:
            state_counts[f.compliance_state.value] += 1

        total = len(self.findings)
        compliant = state_counts.get("CONFORME", 0)
        non_compliant = state_counts.get("NO_CONFORME", 0)
        pending = state_counts.get("PENDIENTE", 0)
        not_verifiable = state_counts.get("NO_VERIFICABLE", 0)
        exceptions = state_counts.get("EXCEPCION_ACEPTADA", 0)

        compliance_rate = (state_counts.get("CONFORME", 0) + state_counts.get("NO_APLICA", 0)) / max(1, total) * 100

        critical_non_compliant = sum(
            1 for f in self.findings
            if f.compliance_state == ComplianceState.NO_CONFORME
            and f.criticidad_intrinseca in ("CRITICA", "ALTA")
        )

        summary_parts = [
            f"Evaluación de cumplimiento para el proyecto **{self.project.nombre}** ({self.project.id}).",
            f"Catálogo: {self.assessment.catalogo_id} v{self.assessment.version_catalogo}.",
            f"**Resultado global**: {compliance_rate:.1f}% de cumplimiento ({compliant + state_counts.get('NO_APLICA', 0)}/{total} controles).",
        ]

        if critical_non_compliant > 0:
            summary_parts.append(
                f"⚠️ **ALERTA CRÍTICA**: {critical_non_compliant} controles de criticidad CRÍTICA/ALTA en NO_CONFORME."
            )

        if non_compliant > 0:
            summary_parts.append(f"**Incumplimientos**: {non_compliant} controles NO_CONFORME requieren acción inmediata.")

        if pending > 0:
            summary_parts.append(f"**Pendientes**: {pending} controles requieren evaluación adicional.")

        if not_verifiable > 0:
            summary_parts.append(f"**No verificables**: {not_verifiable} controles sin método de verificación disponible.")

        if exceptions > 0:
            summary_parts.append(f"**Excepciones aceptadas**: {exceptions} (con seguimiento y vencimiento).")

        summary_parts.append(
            f"Se ha generado un roadmap de {len([t for t in self.findings if t.compliance_state in ('NO_CONFORME', 'PENDIENTE')])} tareas de remediación "
            "priorizadas por criticidad, dependencias y vencimientos."
        )

        return "\n\n".join(summary_parts)

    def _compliance_overview(self) -> Dict:
        state_counts = defaultdict(int)
        for f in self.findings:
            state_counts[f.compliance_state.value] += 1

        total = len(self.findings)
        compliant = state_counts.get("CONFORME", 0) + state_counts.get("NO_APLICA", 0)

        return {
            "total_controls": total,
            "compliant": compliant,
            "compliance_rate": round(compliant / max(1, total) * 100, 1),
            "state_distribution": dict(state_counts),
            "by_criticality": self._by_criticality(),
            "by_domain": self._by_domain(),
        }

    def _by_criticality(self) -> Dict[str, Dict[str, int]]:
        result = defaultdict(lambda: defaultdict(int))
        for f in self.findings:
            result[f.criticidad_intrinseca][f.compliance_state.value] += 1
        return {k: dict(v) for k, v in result.items()}

    def _by_domain(self) -> Dict[str, Dict[str, int]]:
        result = defaultdict(lambda: defaultdict(int))
        for f in self.findings:
            # Extraería el dominio del requisito
            result["General"][f.compliance_state.value] += 1
        return {k: dict(v) for k, v in result.items()}

    def _risk_assessment(self) -> Dict:
        critical_non_compliant = [
            f for f in self.findings
            if f.compliance_state == ComplianceState.NO_CONFORME
            and f.criticidad_intrinseca in ("CRITICA", "ALTA")
        ]

        high_priority_tasks = [
            t for t in self.tasks
            if t.estado in (TaskState.PENDING, TaskState.IN_PROGRESS)
            and t.prioridad_efectiva > 1000
        ]

        return {
            "critical_non_compliant_count": len(critical_non_compliant),
            "critical_non_compliant_details": [
                {
                    "finding_id": f.id,
                    "requirement": f.requirement_id,
                    "criticality": f.criticidad_intrinseca,
                    "description": f.descripcion[:200],
                }
                for f in critical_non_compliant
            ],
            "high_priority_tasks": len(high_priority_tasks),
            "blocked_tasks": len([t for t in self.tasks if t.estado == TaskState.BLOCKED]),
            "overdue_tasks": len([
                t for t in self.tasks
                if t.vencimiento and datetime.fromisoformat(t.vencimiento.replace('Z', '+00:00')) < datetime.now(timezone.utc)
                and t.estado != TaskState.COMPLETED
            ]),
        }

    def _roadmap_summary(self, detailed_roadmap) -> Dict:
        pending_tasks = [tv for tv in detailed_roadmap if tv.task.estado in (TaskState.PENDING, TaskState.IN_PROGRESS)]
        blocked_tasks = [tv for tv in detailed_roadmap if tv.task.estado == TaskState.BLOCKED]

        return {
            "total_tasks": len(detailed_roadmap),
            "pending": len(pending_tasks),
            "in_progress": len([tv for tv in detailed_roadmap if tv.task.estado == TaskState.IN_PROGRESS]),
            "completed": len([tv for tv in detailed_roadmap if tv.task.estado == TaskState.COMPLETED]),
            "blocked": len(blocked_tasks),
            "cancelled": len([tv for tv in detailed_roadmap if tv.task.estado == TaskState.CANCELLED]),
            "by_priority": {
                "URGENTE": len([tv for tv in detailed_roadmap if tv.effective_priority.level.value == "URGENTE"]),
                "ALTA": len([tv for tv in detailed_roadmap if tv.effective_priority.level.value == "ALTA"]),
                "MEDIA": len([tv for tv in detailed_roadmap if tv.effective_priority.level.value == "MEDIA"]),
                "BAJA": len([tv for tv in detailed_roadmap if tv.effective_priority.level.value == "BAJA"]),
            },
            "critical_path_tasks": len([tv for tv in detailed_roadmap if tv.is_critical_path]),
            "top_5_priority": [
                {
                    "task_id": tv.task.id,
                    "title": tv.task.titulo,
                    "priority": tv.effective_priority.level.value,
                    "score": tv.effective_priority.score,
                    "criticality": tv.task.criticidad_intrinseca,
                    "blocked_by": tv.task.depende_de,
                }
                for tv in detailed_roadmap[:5]
            ],
        }

    def _decisions_summary(self) -> Dict:
        decisions_by_state = defaultdict(int)
        for d in self.decisions:
            decisions_by_state[d.estado.value] += 1

        return {
            "total": len(self.decisions),
            "by_state": dict(decisions_by_state),
            "pending_review": len([d for d in self.decisions if d.estado == DecisionState.PROPOSED]),
            "approved": len([d for d in self.decisions if d.estado == DecisionState.APPROVED]),
            "rejected": len([d for d in self.decisions if d.estado == DecisionState.REJECTED]),
            "expired": len([d for d in self.decisions if d.estado == DecisionState.EXPIRED]),
            "by_type": self._decisions_by_type(),
        }

    def _decisions_by_type(self) -> Dict[str, int]:
        types = defaultdict(int)
        for d in self.decisions:
            types[d.tipo] += 1
        return dict(types)

    def _exceptions_summary(self) -> Dict:
        active_exceptions = [e for e in self.exceptions if e.activa]
        expired_exceptions = [e for e in self.exceptions if not e.activa]

        return {
            "total": len(self.exceptions),
            "active": len(active_exceptions),
            "expired_revoked": len(expired_exceptions),
            "expiring_soon": len([
                e for e in active_exceptions
                if e.fecha_vencimiento and (
                    datetime.fromisoformat(e.fecha_vencimiento.replace('Z', '+00:00')) - datetime.now(timezone.utc)
                ).days <= 30
            ]),
            "by_finding": {
                finding_id: len(excs)
                for finding_id, excs in self.exceptions_by_finding.items()
            },
        }

    def _limitations(self) -> List[str]:
        limitations = [
            "La evaluación se basa en el catálogo normativo disponible en la versión indicada; cambios posteriores no se reflejan.",
            "Los métodos de verificación automática cubren solo los requisitos con verificador definido; el resto requieren revisión manual.",
            "La aplicabilidad normativa se determina por el perfil del proyecto; datos incompletos pueden dar resultados PENDIENTE.",
            "Las excepciones aceptadas no equivalen a conformidad; son decisiones de riesgo documentadas.",
            "El roadmap prioriza por criticidad y dependencias; la planificación real debe considerar recursos y restricciones organizativas.",
            "No sustituye asesoramiento jurídico ni certificación oficial (ENS, RGPD, etc.).",
        ]

        # Añade limitaciones específicas según los hallazgos
        non_verifiable = sum(1 for f in self.findings if f.compliance_state.value == "NO_VERIFICABLE")
        if non_verifiable > 0:
            limitations.append(f"{non_verifiable} controles marcados como NO_VERIFICABLE (sin método de verificación disponible).")

        return limitations
