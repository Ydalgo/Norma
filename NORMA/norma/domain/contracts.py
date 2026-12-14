# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Contratos de servicio (interfaces) de la capa de dominio de NORMA.

Independientes de CLI, MCP, UI. Implementaciones en capa de persistencia/servicios.
"""

from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional, Protocol, Generic, TypeVar
from datetime import datetime, timezone

from .entities import (
    Requirement,
    Finding,
    Decision,
    Exception_,
    RoadmapTask,
    Evidence,
    Project,
    ProjectProfile,
    Assessment,
    AssessmentItem,
)
from .identifiers import (
    ID_PREFIX_REQUIREMENT,
    ID_PREFIX_FINDING,
    ID_PREFIX_DECISION,
    ID_PREFIX_EXCEPTION,
    ID_PREFIX_TASK,
    ID_PREFIX_EVIDENCE,
    ID_PREFIX_PROJECT,
    ID_PREFIX_ASSESSMENT,
)
from .states import (
    ComplianceState,
    RequirementState,
    FindingState,
    DecisionState,
    TaskState,
    EvidenceState,
)
from .relationships import DependencyGraph, Relationship, RelationshipType
from .criticality import CriticalityLevel, EffectivePriority


# =============================================================================
# RESULT TYPES
# =============================================================================

@dataclass
class PaginatedResult:
    """Resultado paginado para consultas de lista."""
    items: list
    total: int
    page: int
    page_size: int
    has_next: bool
    has_prev: bool


@dataclass
class RepositoryError(Exception):
    """Error base de repositorio."""
    code: str
    message: str
    details: dict = None


@dataclass
class NotFoundError(RepositoryError):
    def __init__(self, entity_type: str, entity_id: str):
        super().__init__(
            code="NOT_FOUND",
            message=f"{entity_type} no encontrado: {entity_id}",
            details={"entity_type": entity_type, "entity_id": entity_id},
        )


@dataclass
class ConflictError(RepositoryError):
    def __init__(self, entity_type: str, entity_id: str, reason: str):
        super().__init__(
            code="CONFLICT",
            message=f"Conflicto en {entity_type} {entity_id}: {reason}",
            details={"entity_type": entity_type, "entity_id": entity_id, "reason": reason},
        )


@dataclass
class ValidationError(RepositoryError):
    def __init__(self, entity_type: str, field: str, reason: str):
        super().__init__(
            code="VALIDATION_ERROR",
            message=f"Validación fallida en {entity_type}.{field}: {reason}",
            details={"entity_type": entity_type, "field": field, "reason": reason},
        )


# =============================================================================
# REPOSITORY CONTRACTS (Protocol para duck typing)
# =============================================================================

T = TypeVar('T')


class Repository(Protocol[T]):
    """Protocolo base para repositorios."""

    @abstractmethod
    def get_by_id(self, entity_id: str) -> Optional[T]:
        ...

    @abstractmethod
    def save(self, entity: T) -> T:
        ...

    @abstractmethod
    def delete(self, entity_id: str) -> bool:
        ...

    @abstractmethod
    def exists(self, entity_id: str) -> bool:
        ...


class RequirementRepository(Protocol):
    """Repositorio de requisitos (catálogo regulatorio - ámbito A)."""

    @abstractmethod
    def get_by_id(self, requirement_id: str) -> Optional[Requirement]:
        ...

    @abstractmethod
    def get_by_instrument(self, instrument_id: str, version: str) -> list[Requirement]:
        ...

    @abstractmethod
    def get_applicable(
        self,
        profile: ProjectProfile,
        jurisdiction: Optional[str] = None,
    ) -> list[Requirement]:
        """Obtiene requisitos aplicables para un perfil (motor aplicabilidad)."""
        ...

    @abstractmethod
    def search(
        self,
        query: str,
        filters: Optional[dict] = None,
        page: int = 1,
        page_size: int = 50,
    ) -> PaginatedResult:
        """Búsqueda textual (FTS5/fallback) con filtros."""
        ...

    @abstractmethod
    def save(self, requirement: Requirement) -> Requirement:
        ...

    @abstractmethod
    def bulk_save(self, requirements: list[Requirement]) -> list[Requirement]:
        ...

    @abstractmethod
    def update_state(
        self,
        requirement_id: str,
        new_state: RequirementState,
        actor: str,
        reason: str,
    ) -> Requirement:
        ...


class FindingRepository(Protocol):
    """Repositorio de hallazgos (ámbito C: Project Knowledge)."""

    @abstractmethod
    def get_by_id(self, finding_id: str) -> Optional[Finding]:
        ...

    @abstractmethod
    def get_by_assessment(self, assessment_id: str) -> list[Finding]:
        ...

    @abstractmethod
    def get_by_requirement(self, requirement_id: str, project_id: str) -> list[Finding]:
        ...

    @abstractmethod
    def get_open_findings(self, project_id: str) -> list[Finding]:
        ...

    @abstractmethod
    def get_by_compliance_state(
        self,
        project_id: str,
        state: ComplianceState,
    ) -> list[Finding]:
        ...

    @abstractmethod
    def save(self, finding: Finding) -> Finding:
        ...

    @abstractmethod
    def update_compliance_state(
        self,
        finding_id: str,
        new_state: ComplianceState,
        actor: str,
        reason: str,
        evidence_id: Optional[str] = None,
    ) -> Finding:
        ...

    @abstractmethod
    def link_decision(self, finding_id: str, decision_id: str) -> Finding:
        ...


class DecisionRepository(Protocol):
    """Repositorio de decisiones humanas (ámbito C)."""

    @abstractmethod
    def get_by_id(self, decision_id: str) -> Optional[Decision]:
        ...

    @abstractmethod
    def get_by_finding(self, finding_id: str) -> list[Decision]:
        ...

    @abstractmethod
    def get_pending_approval(self, project_id: str) -> list[Decision]:
        """Decisiones PROPOSED pendientes de aprobación humana."""
        ...

    @abstractmethod
    def save(self, decision: Decision) -> Decision:
        ...

    @abstractmethod
    def approve(self, decision_id: str, human_actor: str) -> Decision:
        ...

    @abstractmethod
    def reject(self, decision_id: str, human_actor: str, reason: str) -> Decision:
        ...


class TaskRepository(Protocol):
    """Repositorio de tareas de roadmap (ámbito C)."""

    @abstractmethod
    def get_by_id(self, task_id: str) -> Optional[RoadmapTask]:
        ...

    @abstractmethod
    def get_by_finding(self, finding_id: str) -> list[RoadmapTask]:
        ...

    @abstractmethod
    def get_by_project(self, project_id: str) -> list[RoadmapTask]:
        ...

    @abstractmethod
    def get_by_state(self, project_id: str, state: TaskState) -> list[RoadmapTask]:
        ...

    @abstractmethod
    def get_blocked_tasks(self, project_id: str) -> list[RoadmapTask]:
        ...

    @abstractmethod
    def save(self, task: RoadmapTask) -> RoadmapTask:
        ...

    @abstractmethod
    def update_state(self, task_id: str, new_state: TaskState, actor: str) -> RoadmapTask:
        ...

    @abstractmethod
    def add_dependency(self, task_id: str, depends_on_id: str) -> RoadmapTask:
        ...

    @abstractmethod
    def remove_dependency(self, task_id: str, depends_on_id: str) -> RoadmapTask:
        ...

    @abstractmethod
    def get_dependency_graph(self, project_id: str) -> DependencyGraph:
        """Construye grafo de dependencias para proyecto."""
        ...


class EvidenceRepository(Protocol):
    """Repositorio de evidencias (ámbito C)."""

    @abstractmethod
    def get_by_id(self, evidence_id: str) -> Optional[Evidence]:
        ...

    @abstractmethod
    def get_by_finding(self, finding_id: str) -> list[Evidence]:
        ...

    @abstractmethod
    def get_by_task(self, task_id: str) -> list[Evidence]:
        ...

    @abstractmethod
    def get_pending_validation(self, project_id: str) -> list[Evidence]:
        ...

    @abstractmethod
    def save(self, evidence: Evidence) -> Evidence:
        ...

    @abstractmethod
    def validate(self, evidence_id: str, validator: str, hash_verified: bool) -> Evidence:
        ...


class ProjectRepository(Protocol):
    """Repositorio de proyectos (ámbito C)."""

    @abstractmethod
    def get_by_id(self, project_id: str) -> Optional[Project]:
        ...

    @abstractmethod
    def get_by_name(self, name: str) -> Optional[Project]:
        ...

    @abstractmethod
    def list_all(self) -> list[Project]:
        ...

    @abstractmethod
    def save(self, project: Project) -> Project:
        ...

    @abstractmethod
    def update_profile(self, project_id: str, profile: ProjectProfile) -> Project:
        ...

    @abstractmethod
    def update_config(self, project_id: str, config: dict) -> Project:
        ...


class AssessmentRepository(Protocol):
    """Repositorio de evaluaciones (ámbito C)."""

    @abstractmethod
    def get_by_id(self, assessment_id: str) -> Optional[Assessment]:
        ...

    @abstractmethod
    def get_latest_for_project(self, project_id: str) -> Optional[Assessment]:
        ...

    @abstractmethod
    def get_history(self, project_id: str, limit: int = 10) -> list[Assessment]:
        ...

    @abstractmethod
    def save(self, assessment: Assessment) -> Assessment:
        ...

    @abstractmethod
    def save_items(self, assessment_id: str, items: list[AssessmentItem]) -> list[AssessmentItem]:
        ...


class RunRepository(Protocol):
    """Repositorio de memoria de runs (ámbito C)."""

    @abstractmethod
    def get_by_id(self, run_id: str) -> Optional[Run]:
        ...

    @abstractmethod
    def get_by_project(self, project_id: str, limit: int = 100) -> list[Run]:
        ...

    @abstractmethod
    def get_by_type(self, project_id: str, tipo: str, limit: int = 100) -> list[Run]:
        ...

    @abstractmethod
    def save(self, run: Run) -> Run:
        ...

    @abstractmethod
    def delete_old(self, project_id: str, max_runs: int) -> int:
        ...


# =============================================================================
# SERVICE CONTRACTS (Casos de uso / Application Services)
# =============================================================================

class ComplianceEngine(Protocol):
    """Motor de cumplimiento: evaluación, aplicabilidad, roadmap."""

    @abstractmethod
    def assess_project(
        self,
        project_id: str,
        catalog_id: str,
        catalog_version: str,
        force_reassess: bool = False,
    ) -> Assessment:
        """Ejecuta evaluación completa de cumplimiento para proyecto."""
        ...

    @abstractmethod
    def get_applicable_requirements(
        self,
        project_id: str,
        catalog_id: str,
    ) -> list[Requirement]:
        """Determina requisitos aplicables usando motor de aplicabilidad (norma 2.3)."""
        ...

    @abstractmethod
    def evaluate_requirement(
        self,
        requirement: Requirement,
        project_id: str,
        context: dict,
    ) -> tuple[ComplianceState, list[Evidence], Optional[Finding]]:
        """Evalúa un requisito individual -> estado + evidencias + hallazgo si no conforme."""
        ...

    @abstractmethod
    def generate_roadmap(
        self,
        project_id: str,
        assessment_id: str,
    ) -> list[RoadmapTask]:
        """Genera roadmap de actuaciones desde hallazgos (arquitectura 1.10)."""
        ...

    @abstractmethod
    def get_operational_summary(self, project_id: str) -> dict:
        """Vista 1: Resumen operativo compacto para agentes."""
        ...

    @abstractmethod
    def get_detailed_roadmap(self, project_id: str) -> dict:
        """Vista 2: Roadmap de actuaciones detallado para humanos."""
        ...

    @abstractmethod
    def get_history(self, project_id: str, limit: int = 50) -> list[dict]:
        """Vista 3: Historial bajo petición."""
        ...


class CatalogService(Protocol):
    """Servicio de catálogo regulatorio (ámbito A)."""

    @abstractmethod
    def get_catalog(self, catalog_id: str) -> dict:
        """Metadatos del catálogo (versión, fecha, jurisdicción, hash)."""
        ...

    @abstractmethod
    def list_catalogs(self) -> list[dict]:
        ...

    @abstractmethod
    def get_instrument(
        self,
        catalog_id: str,
        instrument_id: str,
        version: Optional[str] = None,
    ) -> dict:
        """Instrumento con artículos, anexos, fechas, hash."""
        ...

    @abstractmethod
    def search_requirements(
        self,
        catalog_id: str,
        query: str,
        filters: Optional[dict] = None,
    ) -> list[Requirement]:
        ...

    @abstractmethod
    def get_jurisdictions(self, catalog_id: str) -> list[dict]:
        ...

    @abstractmethod
    def check_updates(self, catalog_id: str) -> dict:
        """Verifica actualizaciones disponibles desde fuentes oficiales."""
        ...

    @abstractmethod
    def apply_update(
        self,
        catalog_id: str,
        update_package: dict,
        reviewer: str,
    ) -> dict:
        """Aplica actualización tras revisión humana (norma 2.7)."""
        ...


class ProjectService(Protocol):
    """Servicio de gestión de proyectos (ámbito C)."""

    @abstractmethod
    def create_project(self, name: str, description: str, profile: ProjectProfile) -> Project:
        ...

    @abstractmethod
    def get_project(self, project_id: str) -> Project:
        ...

    @abstractmethod
    def update_profile(self, project_id: str, profile: ProjectProfile) -> Project:
        ...

    @abstractmethod
    def delete_project(self, project_id: str, cascade: bool = False) -> bool:
        """Elimina proyecto y opcionalmente sus datos (ámbitos C, D, embeddings derivados)."""
        ...

    @abstractmethod
    def export_project_knowledge(self, project_id: str) -> dict:
        """Exporta Project Knowledge para backup/migración."""
        ...

    @abstractmethod
    def import_project_knowledge(self, project_id: str, data: dict) -> Project:
        """Importa Project Knowledge (validación procedencia + auditoría)."""
        ...


class EvidenceService(Protocol):
    """Servicio de gestión de evidencias."""

    @abstractmethod
    def collect_automated(
        self,
        finding_id: str,
        requirement_id: str,
        command: list[str],
        working_dir: str,
        timeout: int = 60,
    ) -> Evidence:
        """Ejecuta comando y crea evidencia automática con hash y contexto."""
        ...

    @abstractmethod
    def collect_manual(
        self,
        finding_id: str,
        requirement_id: str,
        description: str,
        content_ref: str,
        content_hash: str,
        collector: str,
    ) -> Evidence:
        """Registra evidencia manual/documental."""
        ...

    @abstractmethod
    def validate_evidence(self, evidence_id: str, validator: str) -> Evidence:
        """Valida hash y contexto de ejecución."""
        ...

    @abstractmethod
    def link_to_task(self, evidence_id: str, task_id: str) -> Evidence:
        ...


class LearningService(Protocol):
    """Servicio de aprendizaje global (ámbito B) - norma 1.11, 2.9."""

    @abstractmethod
    def propose_candidate(
        self,
        source_project_id: str,
        content_type: str,
        content_ref: str,
        content_hash: str,
        proposed_by: str,
    ) -> str:
        """Agente propone candidato para Learned Knowledge. Retorna ID de propuesta."""
        ...

    @abstractmethod
    def evaluate_candidate(
        self,
        candidate_id: str,
        evaluator: str,
        provenance_ok: bool,
        license_ok: bool,
        privacy_ok: bool,
        utility_score: float,
        reproducibility_ok: bool,
    ) -> dict:
        """Evaluación independiente de candidato (no auto-aprobación)."""
        ...

    @abstractmethod
    def promote_candidate(
        self,
        candidate_id: str,
        authorized_by: str,
        restrictions: list[str],
    ) -> str:
        """Promueve a Learned Knowledge tras autorización humana. Retorna ID en Learned."""
        ...

    @abstractmethod
    def check_reusability(
        self,
        knowledge_item_id: str,
        target_project_id: str,
        target_license: str,
    ) -> dict:
        """Verifica si elemento puede reutilizarse (licencia, privacidad, confidencialidad)."""
        ...


# =============================================================================
# FACTORY PROTOCOL (para inyección de dependencias)
# =============================================================================

class DomainServiceFactory(Protocol):
    """Factory para crear instancias de servicios de dominio."""

    @abstractmethod
    def requirement_repository(self) -> RequirementRepository:
        ...

    @abstractmethod
    def finding_repository(self) -> FindingRepository:
        ...

    @abstractmethod
    def decision_repository(self) -> DecisionRepository:
        ...

    @abstractmethod
    def task_repository(self) -> TaskRepository:
        ...

    @abstractmethod
    def evidence_repository(self) -> EvidenceRepository:
        ...

    @abstractmethod
    def project_repository(self) -> ProjectRepository:
        ...

    @abstractmethod
    def assessment_repository(self) -> AssessmentRepository:
        ...

    @abstractmethod
    def compliance_engine(self) -> ComplianceEngine:
        ...

    @abstractmethod
    def catalog_service(self) -> CatalogService:
        ...

    @abstractmethod
    def project_service(self) -> ProjectService:
        ...

    @abstractmethod
    def evidence_service(self) -> EvidenceService:
        ...

    @abstractmethod
    def learning_service(self) -> LearningService:
        ...


# =============================================================================
# EVENT TYPES (para auditoría y sincronización)
# =============================================================================

@dataclass(frozen=True)
class DomainEvent:
    """Evento de dominio para auditoría y sincronización entre ámbitos."""
    event_type: str
    aggregate_id: str
    aggregate_type: str
    payload: dict
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    actor: str = "system"
    correlation_id: str = ""

    def __post_init__(self):
        if not self.event_type or not self.aggregate_id:
            raise ValueError("event_type y aggregate_id son obligatorios")


# Tipos de evento estándar
class EventTypes:
    # Requisitos
    REQUIREMENT_CREATED = "requirement.created"
    REQUIREMENT_UPDATED = "requirement.updated"
    REQUIREMENT_STATE_CHANGED = "requirement.state_changed"

    # Hallazgos
    FINDING_CREATED = "finding.created"
    FINDING_STATE_CHANGED = "finding.state_changed"
    FINDING_COMPLIANCE_CHANGED = "finding.compliance_changed"

    # Decisiones
    DECISION_PROPOSED = "decision.proposed"
    DECISION_APPROVED = "decision.approved"
    DECISION_REJECTED = "decision.rejected"
    DECISION_EXPIRED = "decision.expired"

    # Tareas
    TASK_CREATED = "task.created"
    TASK_STARTED = "task.started"
    TASK_COMPLETED = "task.completed"
    TASK_BLOCKED = "task.blocked"
    TASK_DEPENDENCY_ADDED = "task.dependency_added"

    # Evidencias
    EVIDENCE_COLLECTED = "evidence.collected"
    EVIDENCE_VALIDATED = "evidence.validated"
    EVIDENCE_REJECTED = "evidence.rejected"

    # Evaluaciones
    ASSESSMENT_STARTED = "assessment.started"
    ASSESSMENT_COMPLETED = "assessment.completed"

    # Proyecto
    PROJECT_CREATED = "project.created"
    PROJECT_PROFILE_UPDATED = "project.profile_updated"
    PROJECT_DELETED = "project.deleted"

    # Catálogo
    CATALOG_UPDATED = "catalog.updated"
    CATALOG_UPDATE_APPLIED = "catalog.update_applied"

    # Aprendizaje
    CANDIDATE_PROPOSED = "candidate.proposed"
    CANDIDATE_EVALUATED = "candidate.evaluated"
    CANDIDATE_PROMOTED = "candidate.promoted"