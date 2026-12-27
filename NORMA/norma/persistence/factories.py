# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Fábricas para crear instancias de repositorios con conexiones de base de datos adecuadas."""

from __future__ import annotations
from typing import Optional
from dataclasses import dataclass

from norma.domain.contracts import (
    RequirementRepository,
    FindingRepository,
    DecisionRepository,
    TaskRepository,
    EvidenceRepository,
    ProjectRepository,
    AssessmentRepository,
    RunRepository,
    DomainServiceFactory,
    CatalogService,
    ProjectService,
    EvidenceService,
    LearningService,
    ComplianceEngine,
)
from .connection import (
    GlobalDatabase,
    ProjectDatabase,
    EphemeralDatabase,
    DatabaseConfig,
)
from .repositories import (
    SQLiteRequirementRepository,
    SQLiteFindingRepository,
    SQLiteDecisionRepository,
    SQLiteTaskRepository,
    SQLiteEvidenceRepository,
    SQLiteProjectRepository,
    SQLiteAssessmentRepository,
    SQLiteRunRepository,
    SQLiteCatalogRepository,
    SQLiteKnowledgeRepository,
)


# =============================================================================
# FÁBRICA DE REPOSITORIOS
# =============================================================================

class SQLiteRepositoryFactory(DomainServiceFactory):
    """Fábrica que crea implementaciones de repositorios respaldadas por SQLite.

    Puede configurarse para ámbito global (catálogo, learned knowledge) o de proyecto.
    """

    def __init__(
        self,
        global_db: Optional[GlobalDatabase] = None,
        project_db: Optional[ProjectDatabase] = None,
        ephemeral_db: Optional[EphemeralDatabase] = None,
    ):
        self.global_db = global_db
        self.project_db = project_db
        self.ephemeral_db = ephemeral_db
        self._repos: dict = {}

    # --- Repositorios de ámbito global ---

    def requirement_repository(self) -> RequirementRepository:
        if "requirement" not in self._repos:
            if not self.global_db:
                raise RuntimeError("Se requiere la base de datos global para el repositorio de requisitos")
            self._repos["requirement"] = SQLiteRequirementRepository(self.global_db.connect())
        return self._repos["requirement"]

    def catalog_service(self) -> CatalogService:
        if "catalog" not in self._repos:
            if not self.global_db:
                raise RuntimeError("Se requiere la base de datos global para el servicio de catálogo")
            self._repos["catalog"] = SQLiteCatalogRepository(self.global_db.connect())
        return self._repos["catalog"]

    def learning_service(self) -> LearningService:
        if "learning" not in self._repos:
            if not self.global_db:
                raise RuntimeError("Se requiere la base de datos global para el servicio de aprendizaje")
            self._repos["learning"] = SQLiteKnowledgeRepository(self.global_db.connect())
        return self._repos["learning"]

    # --- Repositorios de ámbito de proyecto ---

    def finding_repository(self) -> FindingRepository:
        if "finding" not in self._repos:
            if not self.project_db:
                raise RuntimeError("Se requiere la base de datos de proyecto para el repositorio de hallazgos")
            self._repos["finding"] = SQLiteFindingRepository(self.project_db.connect())
        return self._repos["finding"]

    def decision_repository(self) -> DecisionRepository:
        if "decision" not in self._repos:
            if not self.project_db:
                raise RuntimeError("Se requiere la base de datos de proyecto para el repositorio de decisiones")
            self._repos["decision"] = SQLiteDecisionRepository(self.project_db.connect())
        return self._repos["decision"]

    def task_repository(self) -> TaskRepository:
        if "task" not in self._repos:
            if not self.project_db:
                raise RuntimeError("Se requiere la base de datos de proyecto para el repositorio de tareas")
            self._repos["task"] = SQLiteTaskRepository(self.project_db.connect())
        return self._repos["task"]

    def evidence_repository(self) -> EvidenceRepository:
        if "evidence" not in self._repos:
            if not self.project_db:
                raise RuntimeError("Se requiere la base de datos de proyecto para el repositorio de evidencias")
            self._repos["evidence"] = SQLiteEvidenceRepository(self.project_db.connect())
        return self._repos["evidence"]

    def project_repository(self) -> ProjectRepository:
        if "project" not in self._repos:
            if not self.project_db:
                raise RuntimeError("Se requiere la base de datos de proyecto para el repositorio de proyectos")
            self._repos["project"] = SQLiteProjectRepository(self.project_db.connect())
        return self._repos["project"]

    def assessment_repository(self) -> AssessmentRepository:
        if "assessment" not in self._repos:
            if not self.project_db:
                raise RuntimeError("Se requiere la base de datos de proyecto para el repositorio de evaluaciones")
            self._repos["assessment"] = SQLiteAssessmentRepository(self.project_db.connect())
        return self._repos["assessment"]

    def run_repository(self) -> RunRepository:
        if "run" not in self._repos:
            if not self.project_db:
                raise RuntimeError("Se requiere la base de datos de proyecto para el repositorio de runs")
            self._repos["run"] = SQLiteRunRepository(self.project_db.connect())
        return self._repos["run"]

    # --- Servicios (requieren global y proyecto) ---

    def compliance_engine(self) -> ComplianceEngine:
        if "compliance" not in self._repos:
            if not self.global_db or not self.project_db:
                raise RuntimeError("Se requieren las bases de datos global y de proyecto para el motor de cumplimiento")
            self._repos["compliance"] = SQLiteComplianceEngine(
                self.global_db.connect(),
                self.project_db.connect(),
            )
        return self._repos["compliance"]

    def project_service(self) -> ProjectService:
        if "project_service" not in self._repos:
            if not self.project_db:
                raise RuntimeError("Se requiere la base de datos de proyecto para el servicio de proyectos")
            self._repos["project_service"] = SQLiteProjectService(self.project_db.connect())
        return self._repos["project_service"]

    def evidence_service(self) -> EvidenceService:
        if "evidence_service" not in self._repos:
            if not self.project_db:
                raise RuntimeError("Se requiere la base de datos de proyecto para el servicio de evidencias")
            self._repos["evidence_service"] = SQLiteEvidenceService(
                self.project_db.connect(),
                self.ephemeral_db.connect() if self.ephemeral_db else None,
            )
        return self._repos["evidence_service"]

    def close_all(self) -> None:
        """Cierra todas las conexiones en caché."""
        # Nota: los repositorios comparten conexiones de las bases de datos.
        # Las bases de datos en sí se gestionan externamente.
        self._repos.clear()


# =============================================================================
# IMPLEMENTACIONES DE SERVICIOS
# =============================================================================

class SQLiteComplianceEngine:
    """Implementación del motor de cumplimiento con repositorios SQLite."""

    def __init__(self, global_conn, project_conn):
        self.global_conn = global_conn
        self.project_conn = project_conn
        self.requirements = SQLiteRequirementRepository(global_conn)
        self.project_requirements = SQLiteProjectRequirementRepository(project_conn)
        self.findings = SQLiteFindingRepository(project_conn)
        self.decisions = SQLiteDecisionRepository(project_conn)
        self.tasks = SQLiteTaskRepository(project_conn)
        self.evidences = SQLiteEvidenceRepository(project_conn)
        self.assessments = SQLiteAssessmentRepository(project_conn)
        self.projects = SQLiteProjectRepository(project_conn)

    def assess_project(
        self,
        project_id: str,
        catalog_id: str,
        catalog_version: str,
        force_reassess: bool = False,
    ):
        # Implementación prevista para Fase 3+
        raise NotImplementedError("ComplianceEngine.assess_project - Fase 3")

    def get_applicable_requirements(self, project_id: str, catalog_id: str):
        # Implementación prevista para Fase 3+
        raise NotImplementedError("ComplianceEngine.get_applicable_requirements - Fase 3")

    def evaluate_requirement(self, requirement, project_id: str, context: dict):
        # Implementación prevista para Fase 3+
        raise NotImplementedError("ComplianceEngine.evaluate_requirement - Fase 3")

    def generate_roadmap(self, project_id: str, assessment_id: str):
        # Implementación prevista para Fase 3+
        raise NotImplementedError("ComplianceEngine.generate_roadmap - Fase 3")

    def get_operational_summary(self, project_id: str):
        # Implementación prevista para Fase 3+
        raise NotImplementedError("ComplianceEngine.get_operational_summary - Fase 3")

    def get_detailed_roadmap(self, project_id: str):
        # Implementación prevista para Fase 3+
        raise NotImplementedError("ComplianceEngine.get_detailed_roadmap - Fase 3")

    def get_history(self, project_id: str, limit: int = 50):
        # Implementación prevista para Fase 3+
        raise NotImplementedError("ComplianceEngine.get_history - Fase 3")


class SQLiteProjectRequirementRepository:
    """Repositorio de instantáneas de requisitos específicas de proyecto."""

    def __init__(self, conn):
        self.conn = conn

    def get_by_id(self, req_id: str):
        row = self.conn.execute(
            "SELECT * FROM project_requirements WHERE id = ?", (req_id,)
        ).fetchone()
        return dict(row) if row else None

    def save(self, requirement: dict) -> dict:
        # Simplificado para Fase 2
        return requirement


class SQLiteProjectService:
    """Implementación del servicio de proyectos."""

    def __init__(self, conn):
        self.conn = conn
        self.projects = SQLiteProjectRepository(conn)

    def create_project(self, name: str, description: str, profile) -> object:
        from norma.domain.entities import Project
        project = Project(nombre=name, descripcion=description, perfil=profile)
        return self.projects.save(project)

    def get_project(self, project_id: str):
        return self.projects.get_by_id(project_id)

    def update_profile(self, project_id: str, profile):
        return self.projects.update_profile(project_id, profile)

    def delete_project(self, project_id: str, cascade: bool = False) -> bool:
        # Implementación prevista para Fase 3+
        raise NotImplementedError("ProjectService.delete_project - Fase 3")

    def export_project_knowledge(self, project_id: str) -> dict:
        # Implementación prevista para Fase 3+
        raise NotImplementedError("ProjectService.export_project_knowledge - Fase 3")

    def import_project_knowledge(self, project_id: str, data: dict):
        # Implementación prevista para Fase 3+
        raise NotImplementedError("ProjectService.import_project_knowledge - Fase 3")


class SQLiteEvidenceService:
    """Implementación del servicio de evidencias."""

    def __init__(self, project_conn, ephemeral_conn=None):
        self.project_conn = project_conn
        self.ephemeral_conn = ephemeral_conn
        self.evidences = SQLiteEvidenceRepository(project_conn)

    def collect_automated(
        self,
        finding_id: str,
        requirement_id: str,
        command: list[str],
        working_dir: str,
        timeout: int = 60,
    ):
        # Implementación prevista para Fase 3+
        raise NotImplementedError("EvidenceService.collect_automated - Fase 3")

    def collect_manual(
        self,
        finding_id: str,
        requirement_id: str,
        description: str,
        content_ref: str,
        content_hash: str,
        collector: str,
    ):
        # Implementación prevista para Fase 3+
        raise NotImplementedError("EvidenceService.collect_manual - Fase 3")

    def validate_evidence(self, evidence_id: str, validator: str):
        return self.evidences.validate(evidence_id, validator, True)

    def link_to_task(self, evidence_id: str, task_id: str):
        # Implementación prevista para Fase 3+
        raise NotImplementedError("EvidenceService.link_to_task - Fase 3")


# =============================================================================
# CREADORES DE FÁBRICAS
# =============================================================================

def create_global_factory(config: Optional[DatabaseConfig] = None) -> SQLiteRepositoryFactory:
    """Crea una fábrica solo con la base de datos global (operaciones de catálogo/learned)."""
    if config is None:
        config = DatabaseConfig()

    global_db = GlobalDatabase(config.global_db_path())
    global_db.initialize()

    return SQLiteRepositoryFactory(global_db=global_db)


def create_project_factory(
    project_root: str,
    config: Optional[DatabaseConfig] = None,
) -> SQLiteRepositoryFactory:
    """Crea una fábrica con las bases de datos global y de proyecto."""
    from pathlib import Path

    if config is None:
        config = DatabaseConfig()

    project_path = Path(project_root).resolve()
    global_db = GlobalDatabase(config.global_db_path())
    global_db.initialize()

    project_db = ProjectDatabase(project_path, config.project_db_path(project_path))
    project_db.initialize()

    return SQLiteRepositoryFactory(global_db=global_db, project_db=project_db)


def create_full_factory(
    project_root: str,
    config: Optional[DatabaseConfig] = None,
) -> SQLiteRepositoryFactory:
    """Crea una fábrica con las bases de datos global, de proyecto y efímera."""
    from pathlib import Path

    if config is None:
        config = DatabaseConfig()

    project_path = Path(project_root).resolve()
    global_db = GlobalDatabase(config.global_db_path())
    global_db.initialize()

    project_db = ProjectDatabase(project_path, config.project_db_path(project_path))
    project_db.initialize()

    ephemeral_db = EphemeralDatabase(config.ephemeral_db_path())
    ephemeral_db.initialize()

    return SQLiteRepositoryFactory(
        global_db=global_db,
        project_db=project_db,
        ephemeral_db=ephemeral_db,
    )


# =============================================================================
# GESTORES DE CONTEXTO PARA OPERACIONES CON ÁMBITO
# =============================================================================

@dataclass
class DatabaseContext:
    """Gestor de contexto para operaciones de base de datos con limpieza automática."""
    factory: SQLiteRepositoryFactory

    def __enter__(self) -> SQLiteRepositoryFactory:
        return self.factory

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.factory.close_all()


def global_context(config: Optional[DatabaseConfig] = None) -> DatabaseContext:
    """Contexto para operaciones solo globales (catálogo, learned knowledge)."""
    return DatabaseContext(create_global_factory(config))


def project_context(project_root: str, config: Optional[DatabaseConfig] = None) -> DatabaseContext:
    """Contexto para operaciones de proyecto (requiere base global + de proyecto)."""
    return DatabaseContext(create_project_factory(project_root, config))


def full_context(project_root: str, config: Optional[DatabaseConfig] = None) -> DatabaseContext:
    """Contexto para operaciones completas (global + proyecto + efímera)."""
    return DatabaseContext(create_full_factory(project_root, config))
