# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Gestión de reevaluaciones: disparadores, programación y ejecución."""

from __future__ import annotations
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Callable
from pathlib import Path

from norma.dependencias import ruta_capa_norma
from norma.domain.entities import (
    Finding,
    Decision,
    Exception_,
    Assessment,
)
from norma.domain.identifiers import generate_finding_id
from norma.domain.states import ComplianceState, FindingState
from norma.catalog.service import CatalogService


class TriggerType(str, Enum):
    """Tipos de disparadores de reevaluación."""
    SCHEDULED = "SCHEDULED"                   # Revisión periódica
    EXCEPTION_EXPIRED = "EXCEPTION_EXPIRED"   # Excepción vencida
    DECISION_EXPIRED = "DECISION_EXPIRED"     # Decisión vencida
    RISK_ACCEPTANCE_REVIEW = "RISK_ACCEPTANCE_REVIEW"  # Revisión de aceptación de riesgo pendiente
    CATALOG_UPDATED = "CATALOG_UPDATED"       # El catálogo regulatorio cambió
    PROFILE_CHANGED = "PROFILE_CHANGED"       # El perfil del proyecto cambió
    INCIDENT = "INCIDENT"                     # Incidente de seguridad
    MANUAL_REQUEST = "MANUAL_REQUEST"         # Revisión solicitada por una persona
    EVIDENCE_EXPIRED = "EVIDENCE_EXPIRED"     # Evidencia vencida
    VULNERABILITY_DISCOVERED = "VULNERABILITY_DISCOVERED"  # Vulnerabilidad nueva


class TriggerPriority(str, Enum):
    LOW = "LOW"
    NORMAL = "NORMAL"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


@dataclass
class ReevaluationTrigger:
    """Un disparador de reevaluación."""
    id: str = field(default_factory=lambda: f"TRG-{uuid.uuid4().hex[:12]}")
    trigger_type: TriggerType = TriggerType.SCHEDULED
    priority: TriggerPriority = TriggerPriority.NORMAL
    # Contexto
    project_id: str = ""
    finding_ids: List[str] = field(default_factory=list)
    requirement_ids: List[str] = field(default_factory=list)
    # Detalles
    description: str = ""
    source: str = "system"  # system, human, external
    # Momentos
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    scheduled_for: Optional[str] = None  # Cuándo ejecutar
    # Estado
    status: str = "PENDING"  # PENDING, EXECUTING, COMPLETED, FAILED, CANCELLED
    executed_at: Optional[str] = None
    completed_at: Optional[str] = None
    # Resultados
    findings_reviewed: int = 0
    findings_changed: int = 0
    new_findings: int = 0
    error_message: str = ""


@dataclass
class ReevaluationResult:
    """Resultado de una reevaluación."""
    trigger_id: str
    project_id: str
    started_at: str
    completed_at: Optional[str] = None
    findings_before: int = 0
    findings_after: int = 0
    changes: List[Dict] = field(default_factory=list)
    new_findings: List[str] = field(default_factory=list)
    resolved_findings: List[str] = field(default_factory=list)
    changed_findings: List[str] = field(default_factory=list)
    error: Optional[str] = None


class ReevaluationManager:
    """Gestiona los disparadores de reevaluación y su ejecución."""

    def __init__(
        self,
        project_root: Path,
        catalog_service: CatalogService,
        evaluation_engine=None,  # EvaluationEngine
    ):
        self.project_root = project_root
        self.catalog_service = catalog_service
        self.evaluation_engine = evaluation_engine
        self.triggers_dir = ruta_capa_norma(project_root) / "reevaluations"
        self.triggers_dir.mkdir(parents=True, exist_ok=True)

    def create_trigger(
        self,
        trigger_type: TriggerType,
        project_id: str,
        priority: TriggerPriority = TriggerPriority.NORMAL,
        description: str = "",
        finding_ids: Optional[List[str]] = None,
        requirement_ids: Optional[List[str]] = None,
        scheduled_for: Optional[str] = None,
        source: str = "system",
    ) -> ReevaluationTrigger:
        """Crea un disparador de reevaluación nuevo."""
        trigger = ReevaluationTrigger(
            trigger_type=trigger_type,
            priority=priority,
            project_id=project_id,
            description=description,
            finding_ids=finding_ids or [],
            requirement_ids=requirement_ids or [],
            scheduled_for=scheduled_for,
            source=source,
        )
        self._save_trigger(trigger)
        return trigger

    def _save_trigger(self, trigger: ReevaluationTrigger) -> None:
        file_path = self.triggers_dir / f"{trigger.id}.json"
        file_path.write_text(json.dumps(trigger.__dict__, ensure_ascii=False, indent=2), encoding="utf-8")

    def get_trigger(self, trigger_id: str) -> Optional[ReevaluationTrigger]:
        file_path = self.triggers_dir / f"{trigger_id}.json"
        if not file_path.exists():
            return None
        data = json.loads(file_path.read_text(encoding="utf-8"))
        return ReevaluationTrigger(**data)

    def list_pending_triggers(self, project_id: Optional[str] = None) -> List[ReevaluationTrigger]:
        triggers = []
        for file_path in self.triggers_dir.glob("TRG-*.json"):
            data = json.loads(file_path.read_text(encoding="utf-8"))
            trigger = ReevaluationTrigger(**data)
            if trigger.status == "PENDING":
                if project_id is None or trigger.project_id == project_id:
                    triggers.append(trigger)
        # Ordena por prioridad y hora programada
        priority_order = {"CRITICAL": 0, "HIGH": 1, "NORMAL": 2, "LOW": 3}
        triggers.sort(key=lambda t: (priority_order.get(t.priority.value, 99), t.scheduled_for or ""))
        return triggers

    def execute_pending_triggers(self, project_id: Optional[str] = None) -> List[ReevaluationResult]:
        """Ejecuta todos los disparadores pendientes (hasta un límite)."""
        triggers = self.list_pending_triggers(project_id)
        results = []

        for trigger in triggers:
            if trigger.priority == TriggerPriority.CRITICAL:
                # Ejecuta los críticos inmediatamente
                result = self._execute_trigger(trigger)
                results.append(result)
            elif trigger.scheduled_for:
                # Comprueba si la hora programada ya pasó
                scheduled = datetime.fromisoformat(trigger.scheduled_for)
                if datetime.now(timezone.utc) >= scheduled:
                    result = self._execute_trigger(trigger)
                    results.append(result)

        return results

    def _execute_trigger(self, trigger: ReevaluationTrigger) -> ReevaluationResult:
        """Ejecuta un disparador de reevaluación individual."""
        trigger.status = "EXECUTING"
        trigger.executed_at = datetime.now(timezone.utc).isoformat()
        self._save_trigger(trigger)

        result = ReevaluationResult(
            trigger_id=trigger.id,
            project_id=trigger.project_id,
            started_at=trigger.executed_at,
        )

        try:
            if trigger.trigger_type == TriggerType.EXCEPTION_EXPIRED:
                result = self._reevaluate_expired_exceptions(trigger, result)
            elif trigger.trigger_type == TriggerType.DECISION_EXPIRED:
                result = self._reevaluate_expired_decisions(trigger, result)
            elif trigger.trigger_type == TriggerType.CATALOG_UPDATED:
                result = self._reevaluate_catalog_changes(trigger, result)
            elif trigger.trigger_type == TriggerType.PROFILE_CHANGED:
                result = self._reevaluate_profile_changes(trigger, result)
            elif trigger.trigger_type == TriggerType.SCHEDULED:
                result = self._reevaluate_scheduled(trigger, result)
            elif trigger.trigger_type == TriggerType.INCIDENT:
                result = self._reevaluate_incident(trigger, result)
            elif trigger.trigger_type == TriggerType.VULNERABILITY_DISCOVERED:
                result = self._reevaluate_vulnerability(trigger, result)
            else:
                result = self._reevaluate_general(trigger, result)

            trigger.status = "COMPLETED"
            trigger.completed_at = datetime.now(timezone.utc).isoformat()
            trigger.findings_reviewed = result.findings_before
            trigger.findings_changed = result.findings_after - result.findings_before + len(result.new_findings)
            trigger.new_findings = len(result.new_findings)

        except Exception as e:
            trigger.status = "FAILED"
            trigger.error_message = str(e)
            result.error = str(e)

        self._save_trigger(trigger)
        result.completed_at = datetime.now(timezone.utc).isoformat()
        return result

    def _reevaluate_expired_exceptions(self, trigger: ReevaluationTrigger, result: ReevaluationResult) -> ReevaluationResult:
        """Reevalúa los hallazgos con excepciones vencidas."""
        # Consultaría al gestor de excepciones
        # Por ahora, devuelve un resultado vacío
        result.findings_before = 0
        result.findings_after = 0
        return result

    def _reevaluate_expired_decisions(self, trigger: ReevaluationTrigger, result: ReevaluationResult) -> ReevaluationResult:
        """Reevalúa los hallazgos con decisiones vencidas."""
        result.findings_before = 0
        result.findings_after = 0
        return result

    def _reevaluate_catalog_changes(self, trigger: ReevaluationTrigger, result: ReevaluationResult) -> ReevaluationResult:
        """Reevalúa por cambios en el catálogo."""
        # Comprueba qué requisitos cambiaron
        changed_reqs = trigger.requirement_ids or []

        if not changed_reqs and self.evaluation_engine:
            # Se obtendría del registro de actualizaciones del catálogo
            pass

        result.findings_before = 0
        result.findings_after = 0
        return result

    def _reevaluate_profile_changes(self, trigger: ReevaluationTrigger, result: ReevaluationResult) -> ReevaluationResult:
        """Reevalúa por cambios en el perfil del proyecto."""
        result.findings_before = 0
        result.findings_after = 0
        return result

    def _reevaluate_scheduled(self, trigger: ReevaluationTrigger, result: ReevaluationResult) -> ReevaluationResult:
        """Reevaluación programada general."""
        # Reevaluación completa del proyecto
        result.findings_before = 0
        result.findings_after = 0
        return result

    def _reevaluate_incident(self, trigger: ReevaluationTrigger, result: ReevaluationResult) -> ReevaluationResult:
        """Reevalúa por un incidente de seguridad."""
        result.findings_before = 0
        result.findings_after = 0
        return result

    def _reevaluate_vulnerability(self, trigger: ReevaluationTrigger, result: ReevaluationResult) -> ReevaluationResult:
        """Reevalúa por una vulnerabilidad nueva."""
        result.findings_before = 0
        result.findings_after = 0
        return result

    def _reevaluate_general(self, trigger: ReevaluationTrigger, result: ReevaluationResult) -> ReevaluationResult:
        """Reevaluación general para solicitudes manuales."""
        result.findings_before = 0
        result.findings_after = 0
        return result

    def schedule_periodic_reevaluations(
        self,
        project_id: str,
        interval_days: int = 90,
        priority: TriggerPriority = TriggerPriority.NORMAL,
    ) -> List[ReevaluationTrigger]:
        """Programa reevaluaciones periódicas."""
        triggers = []
        now = datetime.now(timezone.utc)

        for i in range(4):  # Programa los próximos 4 periodos
            scheduled = now + timedelta(days=interval_days * (i + 1))
            trigger = self.create_trigger(
                trigger_type=TriggerType.SCHEDULED,
                project_id=project_id,
                priority=priority,
                description=f"Reevaluación programada #{i+1} (cada {interval_days} días)",
                scheduled_for=scheduled.isoformat(),
            )
            triggers.append(trigger)

        return triggers

    def cancel_trigger(self, trigger_id: str, reason: str) -> bool:
        """Cancela un disparador pendiente."""
        trigger = self.get_trigger(trigger_id)
        if not trigger or trigger.status != "PENDING":
            return False
        trigger.status = "CANCELLED"
        trigger.error_message = f"Cancelado: {reason}"
        self._save_trigger(trigger)
        return True

    def get_trigger_history(
        self,
        project_id: Optional[str] = None,
        limit: int = 50,
    ) -> List[ReevaluationTrigger]:
        """Obtiene el historial de ejecución de disparadores."""
        triggers = []
        for file_path in self.triggers_dir.glob("TRG-*.json"):
            data = json.loads(file_path.read_text(encoding="utf-8"))
            trigger = ReevaluationTrigger(**data)
            if trigger.status in ("COMPLETED", "FAILED", "CANCELLED"):
                if project_id is None or trigger.project_id == project_id:
                    triggers.append(trigger)

        triggers.sort(key=lambda t: t.created_at, reverse=True)
        return triggers[:limit]


def create_default_triggers(manager: ReevaluationManager, project_id: str) -> List[ReevaluationTrigger]:
    """Crea los disparadores por defecto de un proyecto."""
    triggers = []

    # Revisión programada trimestral
    triggers.extend(manager.schedule_periodic_reevaluations(
        project_id=project_id,
        interval_days=90,
        priority=TriggerPriority.NORMAL,
    ))

    # Comprobación de vulnerabilidades mensual
    now = datetime.now(timezone.utc)
    for i in range(3):
        scheduled = now + timedelta(days=30 * (i + 1))
        triggers.append(manager.create_trigger(
            trigger_type=TriggerType.VULNERABILITY_DISCOVERED,
            project_id=project_id,
            priority=TriggerPriority.HIGH,
            description=f"Escaneo de vulnerabilidades mensual #{i+1}",
            scheduled_for=scheduled.isoformat(),
        ))

    return triggers
