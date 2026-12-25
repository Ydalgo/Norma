# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Capa de persistencia de NORMA: SQLite con migraciones versionadas."""

from .connection import (
    DatabaseConnection,
    GlobalDatabase,
    ProjectDatabase,
    EphemeralDatabase,
    get_global_db,
    get_project_db,
    get_ephemeral_db,
)
from .migrations import (
    Migration,
    MigrationManager,
    PERSISTENCE_SCHEMA_VERSION,
    run_migrations,
)
from .repositories import (
    SQLiteRequirementRepository,
    SQLiteFindingRepository,
    SQLiteDecisionRepository,
    SQLiteTaskRepository,
    SQLiteEvidenceRepository,
    SQLiteProjectRepository,
    SQLiteAssessmentRepository,
    SQLiteCatalogRepository,
    SQLiteKnowledgeRepository,
)
from .factories import (
    SQLiteRepositoryFactory,
    create_global_factory,
    create_project_factory,
)
from .events import (
    configure_event_log,
    log_event,
    log_task_changed,
    log_phase_changed,
    log_release_created,
    iter_events,
    iter_events_by_type,
)

__all__ = [
    # Conexiones
    "DatabaseConnection",
    "GlobalDatabase",
    "ProjectDatabase",
    "EphemeralDatabase",
    "get_global_db",
    "get_project_db",
    "get_ephemeral_db",
    # Migraciones
    "Migration",
    "MigrationManager",
    "PERSISTENCE_SCHEMA_VERSION",
    "run_migrations",
    # Repositorios
    "SQLiteRequirementRepository",
    "SQLiteFindingRepository",
    "SQLiteDecisionRepository",
    "SQLiteTaskRepository",
    "SQLiteEvidenceRepository",
    "SQLiteProjectRepository",
    "SQLiteAssessmentRepository",
    "SQLiteCatalogRepository",
    "SQLiteKnowledgeRepository",
    # Fábricas
    "SQLiteRepositoryFactory",
    "create_global_factory",
    "create_project_factory",
    # Eventos
    "configure_event_log",
    "log_event",
    "log_task_changed",
    "log_phase_changed",
    "log_release_created",
    "iter_events",
    "iter_events_by_type",
]