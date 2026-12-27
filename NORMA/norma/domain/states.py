# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Definiciones de estados y validación de transiciones para las entidades del dominio."""

from __future__ import annotations

from enum import Enum
from typing import Final
from dataclasses import dataclass


class TransitionError(ValueError):
    """Excepción para transiciones de estado inválidas."""
    pass


# =============================================================================
# COMPLIANCE STATE (estados por control - norma 1.8)
# =============================================================================

class ComplianceState(str, Enum):
    """Estados de cumplimiento por control (norma 1.8, arquitectura objetivo 1.8)."""
    CONFORME = "CONFORME"
    NO_CONFORME = "NO_CONFORME"
    PENDIENTE = "PENDIENTE"
    NO_APLICA = "NO_APLICA"
    NO_VERIFICABLE = "NO_VERIFICABLE"
    EXCEPCION_ACEPTADA = "EXCEPCION_ACEPTADA"

    @property
    def is_compliant(self) -> bool:
        return self == ComplianceState.CONFORME

    @property
    def is_non_compliant(self) -> bool:
        return self == ComplianceState.NO_CONFORME

    @property
    def requires_action(self) -> bool:
        return self in (
            ComplianceState.NO_CONFORME,
            ComplianceState.PENDIENTE,
            ComplianceState.NO_VERIFICABLE,
        )

    @property
    def is_final(self) -> bool:
        return self in (
            ComplianceState.CONFORME,
            ComplianceState.NO_CONFORME,
            ComplianceState.NO_APLICA,
            ComplianceState.EXCEPCION_ACEPTADA,
        )


# Transiciones válidas para ComplianceState
_COMPLIANCE_TRANSITIONS: Final[dict[ComplianceState, set[ComplianceState]]] = {
    ComplianceState.PENDIENTE: {
        ComplianceState.CONFORME,
        ComplianceState.NO_CONFORME,
        ComplianceState.NO_APLICA,
        ComplianceState.NO_VERIFICABLE,
        ComplianceState.EXCEPCION_ACEPTADA,
    },
    ComplianceState.NO_VERIFICABLE: {
        ComplianceState.CONFORME,
        ComplianceState.NO_CONFORME,
        ComplianceState.PENDIENTE,
        ComplianceState.NO_APLICA,
        ComplianceState.EXCEPCION_ACEPTADA,
    },
    ComplianceState.NO_CONFORME: {
        ComplianceState.CONFORME,
        ComplianceState.PENDIENTE,
        ComplianceState.EXCEPCION_ACEPTADA,
    },
    ComplianceState.CONFORME: {
        ComplianceState.NO_CONFORME,
        ComplianceState.PENDIENTE,
        ComplianceState.NO_VERIFICABLE,
    },
    ComplianceState.NO_APLICA: {
        ComplianceState.PENDIENTE,
        ComplianceState.CONFORME,
        ComplianceState.NO_CONFORME,
    },
    ComplianceState.EXCEPCION_ACEPTADA: {
        ComplianceState.NO_CONFORME,
        ComplianceState.PENDIENTE,
    },
}


# =============================================================================
# REQUIREMENT STATE
# =============================================================================

class RequirementState(str, Enum):
    """Estados del requisito en catálogo."""
    ACTIVE = "ACTIVE"           # Vigente y aplicable
    SUPERSEDED = "SUPERSEDED"   # Sustituido por versión posterior
    REPEALED = "REPEALED"       # Derogado
    DRAFT = "DRAFT"             # Borrador (no autoritativo)

    @property
    def is_authoritative(self) -> bool:
        return self in (RequirementState.ACTIVE, RequirementState.SUPERSEDED)


_REQUIREMENT_TRANSITIONS: Final[dict[RequirementState, set[RequirementState]]] = {
    RequirementState.DRAFT: {RequirementState.ACTIVE},
    RequirementState.ACTIVE: {RequirementState.SUPERSEDED, RequirementState.REPEALED},
    RequirementState.SUPERSEDED: {RequirementState.REPEALED},
    RequirementState.REPEALED: set(),
}


# =============================================================================
# FINDING STATE
# =============================================================================

class FindingState(str, Enum):
    """Estados del hallazgo (incumplimiento detectado)."""
    OPEN = "OPEN"               # Detectado, sin tratamiento
    IN_TREATMENT = "IN_TREATMENT"  # En proceso de resolución
    RESOLVED = "RESOLVED"       # Resuelto (evidencia verificada)
    FALSE_POSITIVE = "FALSE_POSITIVE"  # Era error de detección
    ACCEPTED_RISK = "ACCEPTED_RISK"    # Aceptado como riesgo (excepción)

    @property
    def is_active(self) -> bool:
        return self in (FindingState.OPEN, FindingState.IN_TREATMENT)

    @property
    def is_closed(self) -> bool:
        return self in (FindingState.RESOLVED, FindingState.FALSE_POSITIVE, FindingState.ACCEPTED_RISK)


_FINDING_TRANSITIONS: Final[dict[FindingState, set[FindingState]]] = {
    FindingState.OPEN: {FindingState.IN_TREATMENT, FindingState.RESOLVED, FindingState.FALSE_POSITIVE, FindingState.ACCEPTED_RISK},
    FindingState.IN_TREATMENT: {FindingState.RESOLVED, FindingState.OPEN, FindingState.ACCEPTED_RISK},
    FindingState.RESOLVED: {FindingState.OPEN},  # Reabrir si reaparece
    FindingState.FALSE_POSITIVE: {FindingState.OPEN},
    FindingState.ACCEPTED_RISK: {FindingState.OPEN},  # Reevaluar si cambian condiciones
}


# =============================================================================
# DECISION STATE
# =============================================================================

class DecisionState(str, Enum):
    """Estados de decisión humana."""
    PROPOSED = "PROPOSED"       # Propuesta por agente, pendiente revisión humana
    APPROVED = "APPROVED"       # Aprobada por humano
    REJECTED = "REJECTED"       # Rechazada por humano
    EXPIRED = "EXPIRED"         # Vencida (condiciones cambiaron)
    SUPERSEDED = "SUPERSEDED"   # Sustituida por decisión posterior

    @property
    def is_active(self) -> bool:
        return self in (DecisionState.PROPOSED, DecisionState.APPROVED)


_DECISION_TRANSITIONS: Final[dict[DecisionState, set[DecisionState]]] = {
    DecisionState.PROPOSED: {DecisionState.APPROVED, DecisionState.REJECTED},
    DecisionState.APPROVED: {DecisionState.EXPIRED, DecisionState.SUPERSEDED},
    DecisionState.REJECTED: {DecisionState.PROPOSED},  # Reproponer
    DecisionState.EXPIRED: {DecisionState.PROPOSED},
    DecisionState.SUPERSEDED: set(),
}


# =============================================================================
# TASK STATE
# =============================================================================

class TaskState(str, Enum):
    """Estados de tarea de roadmap."""
    PENDING = "PENDING"         # Planificada, no iniciada
    IN_PROGRESS = "IN_PROGRESS" # En ejecución
    BLOCKED = "BLOCKED"         # Bloqueada por dependencia
    COMPLETED = "COMPLETED"     # Completada con evidencia
    CANCELLED = "CANCELLED"     # Cancelada (ya no necesaria)

    @property
    def is_active(self) -> bool:
        return self in (TaskState.PENDING, TaskState.IN_PROGRESS, TaskState.BLOCKED)

    @property
    def is_terminal(self) -> bool:
        return self in (TaskState.COMPLETED, TaskState.CANCELLED)


_TASK_TRANSITIONS: Final[dict[TaskState, set[TaskState]]] = {
    TaskState.PENDING: {TaskState.IN_PROGRESS, TaskState.BLOCKED, TaskState.CANCELLED},
    TaskState.IN_PROGRESS: {TaskState.COMPLETED, TaskState.BLOCKED, TaskState.PENDING, TaskState.CANCELLED},
    TaskState.BLOCKED: {TaskState.PENDING, TaskState.IN_PROGRESS, TaskState.CANCELLED},
    TaskState.COMPLETED: {TaskState.PENDING},  # Reabrir si evidencia insuficiente
    TaskState.CANCELLED: {TaskState.PENDING},
}


# =============================================================================
# EVIDENCE STATE
# =============================================================================

class EvidenceState(str, Enum):
    """Estados de evidencia."""
    COLLECTED = "COLLECTED"     # Recopilada, pendiente validación
    VALIDATED = "VALIDATED"     # Validada (hash verificado, contexto OK)
    REJECTED = "REJECTED"       # Rechazada (hash mismatch, contexto inválido)
    EXPIRED = "EXPIRED"         # Caducada (cambió condición base)

    @property
    def is_valid(self) -> bool:
        return self == EvidenceState.VALIDATED


_EVIDENCE_TRANSITIONS: Final[dict[EvidenceState, set[EvidenceState]]] = {
    EvidenceState.COLLECTED: {EvidenceState.VALIDATED, EvidenceState.REJECTED},
    EvidenceState.VALIDATED: {EvidenceState.EXPIRED, EvidenceState.REJECTED},
    EvidenceState.REJECTED: {EvidenceState.COLLECTED},  # Recolectar de nuevo
    EvidenceState.EXPIRED: {EvidenceState.COLLECTED},
}


# =============================================================================
# VALIDADOR GENERICO
# =============================================================================

_TRANSITION_MAP: Final[dict[type[Enum], dict[Enum, set[Enum]]]] = {
    ComplianceState: _COMPLIANCE_TRANSITIONS,
    RequirementState: _REQUIREMENT_TRANSITIONS,
    FindingState: _FINDING_TRANSITIONS,
    DecisionState: _DECISION_TRANSITIONS,
    TaskState: _TASK_TRANSITIONS,
    EvidenceState: _EVIDENCE_TRANSITIONS,
}


def validate_transition(current: Enum, target: Enum) -> None:
    """Valida que la transición current -> target es permitida.

    Argumentos:
        current: Estado actual
        target: Estado objetivo

    Lanza:
        TransitionError: Si la transición no es válida
    """
    if type(current) is not type(target):
        raise TransitionError(
            f"Tipos de estado incompatibles: {type(current).__name__} -> {type(target).__name__}"
        )

    transitions = _TRANSITION_MAP.get(type(current))
    if not transitions:
        raise TransitionError(f"Sin reglas de transición para {type(current).__name__}")

    allowed = transitions.get(current, set())
    if target not in allowed:
        raise TransitionError(
            f"Transición inválida {current.value} -> {target.value}. "
            f"Permitidas: {[s.value for s in sorted(allowed, key=lambda x: x.value)]}"
        )


def get_allowed_transitions(state: Enum) -> set[Enum]:
    """Devuelve transiciones permitidas desde un estado."""
    transitions = _TRANSITION_MAP.get(type(state))
    if not transitions:
        return set()
    return transitions.get(state, set())


@dataclass(frozen=True)
class StateTransition:
    """Registro de transición de estado para auditoría."""
    from_state: str
    to_state: str
    timestamp: str  # ISO8601
    actor: str      # "human" | "agent" | "system"
    reason: str     # Justificación