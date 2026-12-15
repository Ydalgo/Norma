# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Modelos de dominio para la plataforma de cumplimiento normativo NORMA."""

from .identifiers import (
    generate_id,
    generate_requirement_id,
    generate_finding_id,
    generate_decision_id,
    generate_task_id,
    generate_evidence_id,
    generate_project_id,
    generate_assessment_id,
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
    RequirementState,
    FindingState,
    DecisionState,
    TaskState,
    EvidenceState,
    ComplianceState,
    TransitionError,
    validate_transition,
)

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
    RiskAcceptance,
    Run,
    CriticalityLevel,
)

from .relationships import (
    RelationshipType,
    Relationship,
    DependencyGraph,
    CycleDetectedError,
)

from .criticality import (
    IntrinsicCriticality,
    EffectivePriority,
    CriticalityLevel,
    PriorityLevel,
    calculate_effective_priority,
    propagate_priority,
)

from .contracts import (
    RequirementRepository,
    FindingRepository,
    DecisionRepository,
    TaskRepository,
    EvidenceRepository,
    ProjectRepository,
    AssessmentRepository,
    RunRepository,
    ComplianceEngine,
    CatalogService,
)

__all__ = [
    # Identifiers
    "generate_id",
    "generate_requirement_id",
    "generate_finding_id",
    "generate_decision_id",
    "generate_task_id",
    "generate_evidence_id",
    "generate_project_id",
    "generate_assessment_id",
    "ID_PREFIX_REQUIREMENT",
    "ID_PREFIX_FINDING",
    "ID_PREFIX_DECISION",
    "ID_PREFIX_EXCEPTION",
    "ID_PREFIX_TASK",
    "ID_PREFIX_EVIDENCE",
    "ID_PREFIX_PROJECT",
    "ID_PREFIX_ASSESSMENT",
    # States
    "RequirementState",
    "FindingState",
    "DecisionState",
    "TaskState",
    "EvidenceState",
    "ComplianceState",
    "TransitionError",
    "validate_transition",
    # Entities
    "Requirement",
    "Finding",
    "Decision",
    "Exception_",
    "RoadmapTask",
    "Evidence",
    "Project",
    "ProjectProfile",
    "Assessment",
    "AssessmentItem",
    "RiskAcceptance",
    "Run",
    "CriticalityLevel",
    # Relationships
    "RelationshipType",
    "Relationship",
    "DependencyGraph",
    "CycleDetectedError",
    # Criticality
    "IntrinsicCriticality",
    "EffectivePriority",
    "CriticalityLevel",
    "PriorityLevel",
    "calculate_effective_priority",
    "propagate_priority",
    # Contracts
    "RequirementRepository",
    "FindingRepository",
    "DecisionRepository",
    "TaskRepository",
    "EvidenceRepository",
    "ProjectRepository",
    "AssessmentRepository",
    "RunRepository",
    "ComplianceEngine",
    "CatalogService",
]