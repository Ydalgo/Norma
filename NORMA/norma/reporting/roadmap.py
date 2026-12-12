# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Generación de hojas de ruta para la evaluación de cumplimiento de NORMA."""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Set
from collections import defaultdict

from norma.domain.entities import (
    Finding,
    RoadmapTask,
    Requirement,
    Decision,
    Exception_,
    Assessment,
    Project,
    ComplianceState,
)
from norma.domain.states import TaskState, FindingState
from norma.domain.relationships import DependencyGraph, build_task_dependency_graph
from norma.domain.criticality import EffectivePriority, PriorityLevel, calculate_effective_priority, CriticalityLevel
from norma.catalog.models import Requirement as CatalogRequirement
from norma.evaluation.critical_controls import CriticalControlPolicy, NonExceptionableControl


class RoadmapView(str, Enum):
    """Vistas de la hoja de ruta según la arquitectura 1.10."""
    OPERATIONAL_SUMMARY = "operational_summary"    # Vista 1: Resumen compacto para agentes
    DETAILED_ROADMAP = "detailed_roadmap"          # Vista 2: Hoja de ruta detallada para humanos
    HISTORY = "history"                            # Vista 3: Historial bajo petición


@dataclass
class TaskView:
    """Vista enriquecida de una tarea para mostrar en la hoja de ruta."""
    task: RoadmapTask
    finding: Optional[Finding] = None
    requirement: Optional[Requirement] = None
    decision: Optional[Decision] = None
    exception: Optional[Exception_] = None
    effective_priority: EffectivePriority = None
    depends_on_tasks: List[str] = field(default_factory=list)
    blocks_tasks: List[str] = field(default_factory=list)
    is_critical_path: bool = False
    is_blocked_by_critical: bool = False
    can_be_exceptioned: bool = True
    exception_block_reason: str = ""


@dataclass
class OperationalSummary:
    """Vista 1: Resumen operativo compacto para agentes (arquitectura 1.10)."""
    project_id: str
    project_name: str
    assessment_id: str
    catalog_id: str
    catalog_version: str
    generated_at: str
    # Conteos globales
    total_controls: int
    conformes: int
    no_conformes: int
    pendientes: int
    no_aplica: int
    no_verificable: int
    excepciones: int
    # Controles bloqueantes
    blocking_controls: int
    # Controles no excepcionables
    non_exceptionable_controls: int
    # Controles no verificables
    non_verifiable_controls: int
    # Distribución por criticidad
    by_criticality: Dict[str, Dict[str, int]] = field(default_factory=dict)
    # Distribución por clasificación/dominio
    by_domain: Dict[str, Dict[str, int]] = field(default_factory=dict)
    # Alertas
    alerts: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict:
        return {
            "project_id": self.project_id,
            "project_name": self.project_name,
            "assessment_id": self.assessment_id,
            "catalog_id": self.catalog_id,
            "catalog_version": self.catalog_version,
            "generated_at": self.generated_at,
            "total_controls": self.total_controls,
            "conformes": self.conformes,
            "no_conformes": self.no_conformes,
            "pendientes": self.pendientes,
            "no_aplica": self.no_aplica,
            "no_verificable": self.no_verificable,
            "excepciones": self.excepciones,
            "by_criticality": self.by_criticality,
            "by_domain": self.by_domain,
            "blocking_controls": self.blocking_controls,
            "non_exceptionable_controls": self.non_exceptionable_controls,
            "non_verifiable_controls": self.non_verifiable_controls,
            "alerts": self.alerts,
        }


class RoadmapGenerator:
    """Genera las tres vistas de la hoja de ruta según la arquitectura 1.10."""

    def __init__(
        self,
        project: Project,
        assessment: Assessment,
        findings: List[Finding],
        tasks: List[RoadmapTask],
        decisions: List[Decision],
        exceptions: List[Exception_],
        requirements: List[Requirement],
        critical_control_policy: Optional[CriticalControlPolicy] = None,
    ):
        self.project = project
        self.assessment = assessment
        self.findings = findings
        self.tasks = tasks
        self.decisions = decisions
        self.exceptions = exceptions
        self.requirements = requirements
        self.critical_control_policy = critical_control_policy
        self.non_exceptionable = NonExceptionableControl(critical_control_policy) if critical_control_policy else None

        # Construye los índices de búsqueda
        self._findings_by_id = {f.id: f for f in findings}
        self._tasks_by_id = {t.id: t for t in tasks}
        self._decisions_by_finding = defaultdict(list)
        for d in decisions:
            self._decisions_by_finding[d.finding_id].append(d)
        self._exceptions_by_finding = defaultdict(list)
        for e in exceptions:
            self._exceptions_by_finding[e.finding_id].append(e)
        self._requirements_by_id = {r.id: r for r in requirements}

        # Construye el grafo de dependencias
        self.dependency_graph = build_task_dependency_graph(tasks)

    def generate_operational_summary(self) -> OperationalSummary:
        """Vista 1: Resumen operativo compacto para agentes."""
        # Cuenta los hallazgos por estado de cumplimiento
        state_counts = defaultdict(int)
        for f in self.findings:
            state_counts[f.compliance_state.value] += 1

        # Cuenta por criticidad
        crit_counts = defaultdict(lambda: defaultdict(int))
        for f in self.findings:
            crit_counts[f.criticidad_intrinseca][f.compliance_state.value] += 1

        # Cuenta por dominio (a partir del artículo/anexo del requisito)
        domain_counts = defaultdict(lambda: defaultdict(int))
        for f in self.findings:
            req = self._requirements_by_id.get(f.requirement_id)
            if req:
                domain = self._extract_domain(req)
                domain_counts[domain][f.compliance_state.value] += 1

        # Cuenta los controles bloqueantes
        blocking = sum(1 for f in self.findings if f.compliance_state == ComplianceState.NO_CONFORME and f.criticidad_intrinseca in ("CRITICA", "ALTA"))

        # Controles no excepcionables
        non_exceptionable = 0
        if self.non_exceptionable:
            for f in self.findings:
                req = self._requirements_by_id.get(f.requirement_id)
                if req:
                    blocked, _ = self.non_exceptionable.is_non_exceptionable(req)
                    if blocked:
                        non_exceptionable += 1

        # No verificables
        non_verifiable = state_counts.get("NO_VERIFICABLE", 0)

        # Genera las alertas
        alerts = []
        if state_counts.get("NO_CONFORME", 0) > 0:
            alerts.append(f"{state_counts['NO_CONFORME']} controles NO_CONFORME")
        if state_counts.get("NO_VERIFICABLE", 0) > 0:
            alerts.append(f"{state_counts['NO_VERIFICABLE']} controles NO_VERIFICABLE")
        if non_exceptionable > 0:
            alerts.append(f"{non_exceptionable} controles no excepcionables")
        if blocking > 0:
            alerts.append(f"{blocking} controles bloqueantes críticos/altos")

        return OperationalSummary(
            project_id=self.project.id,
            project_name=self.project.nombre,
            assessment_id=self.assessment.id,
            catalog_id=self.assessment.catalogo_id,
            catalog_version=self.assessment.version_catalogo,
            generated_at=datetime.now(timezone.utc).isoformat(),
            total_controls=len(self.findings),
            conformes=state_counts.get("CONFORME", 0),
            no_conformes=state_counts.get("NO_CONFORME", 0),
            pendientes=state_counts.get("PENDIENTE", 0),
            no_aplica=state_counts.get("NO_APLICA", 0),
            no_verificable=state_counts.get("NO_VERIFICABLE", 0),
            excepciones=state_counts.get("EXCEPCION_ACEPTADA", 0),
            by_criticality={k: dict(v) for k, v in crit_counts.items()},
            by_domain={k: dict(v) for k, v in domain_counts.items()},
            blocking_controls=blocking,
            non_exceptionable_controls=non_exceptionable,
            non_verifiable_controls=non_verifiable,
            alerts=alerts,
        )

    def generate_detailed_roadmap(self) -> List[TaskView]:
        """Vista 2: Hoja de ruta de actuaciones detallada para humanos."""
        # Calcula las prioridades efectivas de todas las tareas
        task_views = []
        criticality_map = {}
        deadline_map = {}
        base_priorities = {}

        for task in self.tasks:
            req = self._requirements_by_id.get(task.requirement_id)
            finding = self._findings_by_id.get(task.finding_id)
            criticality_str = req.criticality if req else task.criticidad_intrinseca
            # Convierte la cadena en la enumeración CriticalityLevel
            try:
                criticality = CriticalityLevel(criticality_str)
            except ValueError:
                criticality = CriticalityLevel.MEDIA
            criticality_map[task.id] = criticality
            deadline_map[task.id] = self._parse_deadline(task.vencimiento)
            base_priorities[task.id] = 0  # Se calculará después

        # Calcula las prioridades efectivas con propagación
        from norma.domain.criticality import propagate_priority
        effective_priorities = propagate_priority(
            self.dependency_graph,
            list(self._tasks_by_id.keys()),
            criticality_map,
            deadline_map,
            base_priorities,
        )

        # Comprueba la excepcionabilidad de cada tarea
        non_exceptionable = NonExceptionableControl(self.critical_control_policy) if self.critical_control_policy else None

        for task in self.tasks:
            finding = self._findings_by_id.get(task.finding_id)
            req = self._requirements_by_id.get(task.requirement_id)
            decision = self._decisions_by_finding.get(task.finding_id, [None])[0]
            exception = self._exceptions_by_finding.get(task.finding_id, [None])[0]

            ep = effective_priorities.get(task.id, EffectivePriority(
                score=0, level="DIFERIDA", base_criticality_weight=0, deadline_score=0,
                blocking_score=0, dependency_score=0, explanation=""
            ))

            # Comprueba si la tarea admite excepción
            can_exception = True
            exception_reason = ""
            if non_exceptionable and req:
                blocked, reason = non_exceptionable.is_non_exceptionable(req)
                if blocked:
                    can_exception = False
                    exception_reason = reason

            task_view = TaskView(
                task=task,
                finding=finding,
                requirement=req,
                decision=decision,
                exception=exception,
                effective_priority=ep,
                depends_on_tasks=task.depende_de,
                blocks_tasks=self.dependency_graph.get_dependents(task.id),
                is_critical_path=self._is_on_critical_path(task.id),
                is_blocked_by_critical=any(
                    criticality_map.get(dep) in ("CRITICA", "ALTA")
                    for dep in task.depende_de
                ),
                can_be_exceptioned=can_exception,
                exception_block_reason="" if can_exception else f"Bloqueado por control crítico: {exception_reason}",
            )
            task_views.append(task_view)

        # Ordena por prioridad efectiva (descendente) y después por criticidad
        task_views.sort(key=lambda tv: (
            -tv.effective_priority.score,
            -{"CRITICA": 4, "ALTA": 3, "MEDIA": 2, "BAJA": 1}.get(tv.task.criticidad_intrinseca, 0),
            tv.task.id,
        ))

        return task_views

    def generate_history(self, limit: int = 50) -> Dict:
        """Vista 3: Historial bajo petición."""
        # Consultaría las evaluaciones, decisiones y evidencias históricas
        # Por ahora, devuelve la estructura
        return {
            "project_id": self.project.id,
            "assessment_id": self.assessment.id,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "history": [
                # Incluiría:
                # - Evaluaciones anteriores con fechas y resultados
                # - Decisiones tomadas con fechas y revisores
                # - Excepciones creadas/revocadas con fechas
                # - Evidencias recogidas con fechas
                # - Tareas completadas con fechas y evidencias
            ],
            "limit": limit,
        }

    def _extract_domain(self, req: Requirement) -> str:
        """Extrae el dominio de un requisito (artículo/anexo)."""
        if req.annex:
            return f"Anexo {req.annex}"
        if req.article:
            # Extrae la primera parte del artículo (por ejemplo, "Art. 32" -> "Art. 32")
            parts = req.article.split()
            if len(parts) >= 2:
                return f"{parts[0]} {parts[1].split('.')[0]}"
        return "General"

    def _parse_deadline(self, deadline_str: Optional[str]) -> Optional[int]:
        """Convierte la cadena de vencimiento en días desde hoy."""
        if not deadline_str:
            return None
        try:
            deadline = datetime.fromisoformat(deadline_str.replace('Z', '+00:00'))
            now = datetime.now(timezone.utc)
            delta = deadline - now
            return max(0, delta.days)
        except Exception:
            return None

    def _is_on_critical_path(self, task_id: str) -> bool:
        """Comprueba si la tarea está en el camino crítico (bloquea tareas de prioridad alta)."""
        dependents = self.dependency_graph.get_dependents(task_id)
        for dep in dependents:
            task = self._tasks_by_id.get(dep)
            if task and task.criticidad_intrinseca in ("CRITICA", "ALTA"):
                return True
        return False
