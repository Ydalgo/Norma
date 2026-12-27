# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Criticidad y cálculo de prioridades (arquitectura 1.9).

Separación estricta:
- Criticidad intrínseca: del requisito/hallazgo, definida por catálogo/política
- Prioridad efectiva: de la tarea, derivada de impacto, vencimiento, bloqueos, dependencias
"""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from .relationships import DependencyGraph


class CriticalityLevel(str, Enum):
    """Niveles de criticidad intrínseca (norma catálogo/política)."""
    CRITICA = "CRITICA"
    ALTA = "ALTA"
    MEDIA = "MEDIA"
    BAJA = "BAJA"

    @property
    def weight(self) -> int:
        """Peso numérico para cálculos."""
        return {
            CriticalityLevel.CRITICA: 1000,
            CriticalityLevel.ALTA: 100,
            CriticalityLevel.MEDIA: 10,
            CriticalityLevel.BAJA: 1,
        }[self]

    @property
    def is_blocking(self) -> bool:
        """Si esta criticidad bloquea otras tareas por defecto."""
        return self in (CriticalityLevel.CRITICA, CriticalityLevel.ALTA)


class PriorityLevel(str, Enum):
    """Niveles de prioridad efectiva (calculada)."""
    URGENTE = "URGENTE"       # > 10000
    ALTA = "ALTA"             # 1000-10000
    MEDIA = "MEDIA"           # 100-1000
    BAJA = "BAJA"             # 1-100
    DIFERIDA = "DIFERIDA"     # 0 (sin fecha vencimiento, sin bloqueos)

    @classmethod
    def from_score(cls, score: int) -> PriorityLevel:
        if score >= 10000:
            return cls.URGENTE
        elif score >= 1000:
            return cls.ALTA
        elif score >= 100:
            return cls.MEDIA
        elif score > 0:
            return cls.BAJA
        else:
            return cls.DIFERIDA


@dataclass(frozen=True)
class IntrinsicCriticality:
    """Criticidad intrínseca del requisito/hallazgo (inmutable, viene del catálogo)."""
    level: CriticalityLevel
    source: str = "CATALOG"  # CATALOG, POLICY, MANUAL
    justification: str = ""
    policy_ref: str = ""     # Referencia a regla de catálogo/política

    @classmethod
    def from_string(cls, value: str, source: str = "CATALOG") -> IntrinsicCriticality:
        try:
            level = CriticalityLevel(value.upper())
        except ValueError:
            level = CriticalityLevel.MEDIA
        return cls(level=level, source=source)


@dataclass(frozen=True)
class EffectivePriority:
    """Prioridad efectiva calculada de una tarea (arquitectura 1.9)."""
    score: int
    level: PriorityLevel
    # Componentes del cálculo
    base_criticality_weight: int = 0
    deadline_score: int = 0
    blocking_score: int = 0
    dependency_score: int = 0
    # Explicación (arquitectura 1.9: propagación debe explicar)
    explanation: str = ""
    upstream_blockers: list[str] = field(default_factory=list)
    downstream_impacted: list[str] = field(default_factory=list)

    @property
    def is_high_priority(self) -> bool:
        return self.level in (PriorityLevel.URGENTE, PriorityLevel.ALTA)


def calculate_effective_priority(
    task_criticidad: CriticalityLevel,
    deadline_days: Optional[int] = None,
    blocks_critical_tasks: int = 0,
    blocked_by_count: int = 0,
    is_blocking_critical_path: bool = False,
    days_overdue: int = 0,
) -> EffectivePriority:
    """Calcula prioridad efectiva (arquitectura 1.9).

    Fórmula:
    - Base: peso de criticidad intrínseca (CRITICA=1000, ALTA=100, MEDIA=10, BAJA=1)
    - Vencimiento: +100 por día de vencimiento próximo (<30 días), +500 por día vencido
    - Bloquea tareas críticas: + peso de criticidad de cada tarea bloqueada
    - Bloqueado por: -50 por cada dependencia no resuelta (reduce urgencia aparente)
    - En ruta crítica: +500

    Argumentos:
        task_criticidad: Criticidad intrínseca de la tarea (del requisito/hallazgo)
        deadline_days: Días hasta vencimiento (None = sin vencimiento)
        blocks_critical_tasks: Número de tareas CRITICA/ALTA que esta tarea bloquea
        blocked_by_count: Número de dependencias pendientes (bloqueantes no resueltas)
        is_blocking_critical_path: Si esta tarea está en la ruta crítica del proyecto
        days_overdue: Días de retraso (si vencimiento ya pasó)

    Devuelve:
        EffectivePriority con score, nivel y explicación detallada.
    """
    base_weight = task_criticidad.weight
    components = {
        "base": base_weight,
        "deadline": 0,
        "blocks_critical": 0,
        "blocked_by": 0,
        "critical_path": 0,
        "overdue": 0,
    }
    explanation_parts = [f"Base (criticidad {task_criticidad.value}): {base_weight}"]

    # Vencimiento
    if deadline_days is not None:
        if deadline_days <= 0:
            # Ya vencido: usar days_overdue si se proporciona, si no abs(deadline_days)
            overdue = days_overdue if days_overdue > 0 else abs(deadline_days)
            if overdue > 0:
                components["overdue"] = overdue * 500
                explanation_parts.append(f"Vencido hace {overdue} días: +{components['overdue']}")
        elif deadline_days <= 7:
            components["deadline"] = 1000
            explanation_parts.append(f"Vence en {deadline_days} días (crítico): +1000")
        elif deadline_days <= 30:
            components["deadline"] = 500
            explanation_parts.append(f"Vence en {deadline_days} días: +500")
        elif deadline_days <= 90:
            components["deadline"] = 100
            explanation_parts.append(f"Vence en {deadline_days} días: +100")

    # Bloquea tareas críticas
    if blocks_critical_tasks > 0:
        components["blocks_critical"] = blocks_critical_tasks * 1000
        explanation_parts.append(f"Bloquea {blocks_critical_tasks} tareas críticas: +{components['blocks_critical']}")

    # Bloqueado por dependencias
    if blocked_by_count > 0:
        components["blocked_by"] = -blocked_by_count * 50
        explanation_parts.append(f"Bloqueado por {blocked_by_count} dependencias: {components['blocked_by']}")

    # Ruta crítica
    if is_blocking_critical_path:
        components["critical_path"] = 500
        explanation_parts.append("En ruta crítica del proyecto: +500")

    score = sum(components.values())
    level = PriorityLevel.from_score(score)

    return EffectivePriority(
        score=max(0, score),  # No negativo
        level=level,
        base_criticality_weight=base_weight,
        deadline_score=components["deadline"] + components["overdue"],
        blocking_score=components["blocks_critical"],
        dependency_score=components["blocked_by"] + components["critical_path"],
        explanation="; ".join(explanation_parts),
    )


def propagate_priority(
    graph: "DependencyGraph",
    task_ids: list[str] | str,
    criticality_map: dict[str, CriticalityLevel],
    deadline_map: dict[str, Optional[int]],
    base_priorities: dict[str, int],
) -> dict[str, EffectivePriority]:
    """Propaga prioridades efectivas a través del grafo de dependencias (arquitectura 1.9).

    Una tarea de criticidad baja puede recibir prioridad alta si bloquea obligación crítica.
    No altera la criticidad normativa del requisito.

    Argumentos:
        graph: Grafo de dependencias (TASK_DEPENDS_ON)
        task_id: Tarea raíz desde la que propagar (o lista de tareas raíz)
        criticality_map: task_id -> CriticalityLevel
        deadline_map: task_id -> días hasta vencimiento (None = sin vencimiento)
        base_priorities: task_id -> prioridad base (score inicial)

    Devuelve:
        Dict task_id -> EffectivePriority con explicación de propagación.
    """
    # Normalizar task_ids a lista
    if isinstance(task_ids, str):
        task_ids = [task_ids]
    
    # Obtener subgrafo relevante (upstream + downstream) para todas las tareas raíz
    all_upstream = set()
    all_downstream = set()
    for task_id in task_ids:
        upstream = graph.get_all_dependencies(task_id)
        downstream = graph.get_all_dependents(task_id)
        all_upstream |= upstream
        all_downstream |= downstream
    
    relevant = all_upstream | set(task_ids) | all_downstream

    # Orden topológico para propagación correcta
    from .relationships import CycleDetectedError

    try:
        topo_order = graph.topological_sort(list(relevant))
    except CycleDetectedError:
        # Si hay ciclo, procesar en orden arbitrario pero advertir
        topo_order = list(relevant)

    results = {}

    # Primera pasada: calcular prioridad base para cada tarea
    for tid in topo_order:
        crit = criticality_map.get(tid, CriticalityLevel.MEDIA)
        deadline = deadline_map.get(tid)
        base_priorities.get(tid, crit.weight)

        # Contar cuántas tareas críticas bloquea esta
        blocks_critical = 0
        for dep in graph.get_dependents(tid):
            if criticality_map.get(dep, CriticalityLevel.MEDIA) in (CriticalityLevel.CRITICA, CriticalityLevel.ALTA):
                blocks_critical += 1

        blocked_by = len([d for d in graph.get_dependencies(tid) if d in relevant])

        # Verificar si en ruta crítica (simplificado: tiene dependientes críticos)
        is_critical_path = blocks_critical > 0

        results[tid] = calculate_effective_priority(
            task_criticidad=crit,
            deadline_days=deadline,
            blocks_critical_tasks=blocks_critical,
            blocked_by_count=blocked_by,
            is_blocking_critical_path=is_critical_path,
        )

    # Segunda pasada: propagar upstream (tareas que bloquean a críticas heredan prioridad)
    # Iterar en orden topológico inverso (desde hojas hacia raíces)
    for tid in reversed(topo_order):
        current = results[tid]
        # Si esta tarea bloquea a alguna con prioridad alta/urgente, heredar parte
        max_downstream = 0
        for dep in graph.get_dependents(tid):
            if dep in results:
                downstream_prio = results[dep].score
                if downstream_prio > max_downstream:
                    max_downstream = downstream_prio

        if max_downstream > current.score:
            # Hereda 80% de la prioridad downstream máxima
            inherited = int(max_downstream * 0.8)
            if inherited > current.score:
                results[tid] = EffectivePriority(
                    score=inherited,
                    level=PriorityLevel.from_score(inherited),
                    base_criticality_weight=current.base_criticality_weight,
                    deadline_score=current.deadline_score,
                    blocking_score=current.blocking_score,
                    dependency_score=current.dependency_score,
                    explanation=f"{current.explanation}; HEREDADA de downstream (max {max_downstream}): 80% = {inherited}",
                    upstream_blockers=current.upstream_blockers,
                    downstream_impacted=current.downstream_impacted,
                )

    return results


def format_priority_explanation(ep: EffectivePriority) -> str:
    """Formatea explicación legible para humanos (roadmap vista 2)."""
    lines = [
        f"Prioridad efectiva: {ep.level.value} (score: {ep.score})",
        f"Explicación: {ep.explanation}",
    ]
    if ep.upstream_blockers:
        lines.append(f"Bloqueada por: {', '.join(ep.upstream_blockers)}")
    if ep.downstream_impacted:
        lines.append(f"Impacta a: {', '.join(ep.downstream_impacted)}")
    return "\n".join(lines)