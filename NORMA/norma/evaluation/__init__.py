# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Motor de evaluación para NORMA: evaluación de cumplimiento, evidencias y decisiones."""

from .engine import EvaluationEngine, EvaluationContext, VerificationMethod
from .evidence import EvidenceCollector, EvidenceValidator, AutomatedEvidence, ManualEvidence
from .decision import DecisionManager, ExceptionManager, RiskAcceptanceManager
from .reevaluation import ReevaluationManager, TriggerType, ReevaluationTrigger, create_default_triggers
from .critical_controls import CriticalControlPolicy, NonExceptionableControl
from norma.domain.entities import RiskAcceptance

__all__ = [
    # Motor
    "EvaluationEngine",
    "EvaluationContext",
    "VerificationMethod",
    # Evidencias
    "EvidenceCollector",
    "EvidenceValidator",
    "AutomatedEvidence",
    "ManualEvidence",
    # Decisiones
    "DecisionManager",
    "RiskAcceptance",
    "ExceptionManager",
    "RiskAcceptanceManager",
    # Reevaluación
    "ReevaluationManager",
    "TriggerType",
    "ReevaluationTrigger",
    "create_default_triggers",
    # Controles críticos
    "CriticalControlPolicy",
    "NonExceptionableControl",
]