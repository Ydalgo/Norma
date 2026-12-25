# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Gestión de decisiones: decisiones humanas, aceptación de riesgos y excepciones."""

from __future__ import annotations
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Set
from pathlib import Path

from norma.dependencias import ruta_capa_norma
from norma.domain.entities import (
    Decision,
    Exception_,
    Finding,
    RiskAcceptance,
    ComplianceState,
    RoadmapTask,
)
from norma.domain.identifiers import (
    generate_decision_id,
    generate_task_id,
    generate_id,
    ID_PREFIX_EXCEPTION,
)
from norma.domain.states import (
    DecisionState,
    FindingState,
    TaskState,
    ComplianceState,
    TransitionError,
    validate_transition,
)
from norma.domain.relationships import RelationshipType


class DecisionType(str, Enum):
    """Tipos de decisión."""
    TREATMENT = "TREATMENT"               # Tratamiento del riesgo
    EXCEPTION = "EXCEPTION"               # Excepción formal
    RISK_ACCEPTANCE = "RISK_ACCEPTANCE"   # Aceptación de riesgo
    NO_ACTION = "NO_ACTION"               # No acción (justificado)
    ESCALATION = "ESCALATION"             # Escalado a superior


class DecisionPriority(str, Enum):
    """Prioridad de la decisión."""
    URGENT = "URGENT"
    HIGH = "HIGH"
    NORMAL = "NORMAL"
    LOW = "LOW"


@dataclass
class DecisionProposal:
    """Propuesta de decisión (del agente a la persona)."""
    id: str = field(default_factory=lambda: f"PROP-{uuid.uuid4().hex[:12]}")
    finding_id: str = ""
    requirement_id: str = ""
    decision_type: DecisionType = DecisionType.TREATMENT
    title: str = ""
    description: str = ""
    justification: str = ""
    proposed_by: str = "agent"
    proposed_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    priority: DecisionPriority = DecisionPriority.NORMAL
    # Para excepciones
    exception_scope: str = ""
    exception_condition: str = ""
    exception_expires_at: Optional[str] = None
    # Para aceptación de riesgo
    risk_description: str = ""
    risk_impact: str = ""
    risk_likelihood: str = ""
    residual_risk: str = ""
    # Para tratamiento
    treatment_plan: str = ""
    treatment_deadline: Optional[str] = None
    required_evidence: List[str] = field(default_factory=list)
    # Flujo de trabajo
    status: str = "PENDING_REVIEW"  # PENDING_REVIEW, APPROVED, REJECTED, NEEDS_MORE_INFO
    reviewed_by: Optional[str] = None
    reviewed_at: Optional[str] = None
    review_notes: str = ""


class DecisionManager:
    """Gestiona el flujo de decisiones: el agente propone, la persona aprueba."""

    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.decisions_dir = ruta_capa_norma(project_root) / "decisions"
        self.decisions_dir.mkdir(parents=True, exist_ok=True)

    def propose_treatment(
        self,
        finding_id: str,
        requirement_id: str,
        description: str,
        justification: str,
        treatment_plan: str,
        deadline: Optional[str] = None,
        required_evidence: Optional[List[str]] = None,
        proposed_by: str = "agent",
    ) -> DecisionProposal:
        """El agente propone un tratamiento para un hallazgo."""
        proposal = DecisionProposal(
            finding_id=finding_id,
            requirement_id=requirement_id,
            decision_type=DecisionType.TREATMENT,
            title=f"Tratamiento para {finding_id}",
            description=description,
            justification=justification,
            proposed_by=proposed_by,
            treatment_plan=treatment_plan,
            treatment_deadline=deadline,
            required_evidence=required_evidence or [],
        )
        self._save_proposal(proposal)
        return proposal

    def propose_exception(
        self,
        finding_id: str,
        requirement_id: str,
        scope: str,
        condition: str,
        expires_at: Optional[str] = None,
        justification: str = "",
        proposed_by: str = "agent",
    ) -> DecisionProposal:
        """El agente propone una excepción."""
        proposal = DecisionProposal(
            finding_id=finding_id,
            requirement_id=requirement_id,
            decision_type=DecisionType.EXCEPTION,
            title=f"Excepción para {finding_id}",
            description=f"Excepción solicitada para {requirement_id}",
            justification=justification,
            proposed_by=proposed_by,
            exception_scope=scope,
            exception_condition=condition,
            exception_expires_at=expires_at,
        )
        self._save_proposal(proposal)
        return proposal

    def propose_risk_acceptance(
        self,
        finding_id: str,
        requirement_id: str,
        risk_description: str,
        risk_impact: str,
        risk_likelihood: str,
        residual_risk: str,
        justification: str = "",
        proposed_by: str = "agent",
    ) -> DecisionProposal:
        """El agente propone una aceptación de riesgo."""
        proposal = DecisionProposal(
            finding_id=finding_id,
            requirement_id=requirement_id,
            decision_type=DecisionType.RISK_ACCEPTANCE,
            title=f"Aceptación de riesgo para {finding_id}",
            description=f"Aceptación de riesgo para {requirement_id}",
            justification=justification,
            proposed_by=proposed_by,
            risk_description=risk_description,
            risk_impact=risk_impact,
            risk_likelihood=risk_likelihood,
            residual_risk=residual_risk,
        )
        self._save_proposal(proposal)
        return proposal

    def _save_proposal(self, proposal: DecisionProposal) -> None:
        """Guarda la propuesta en un fichero."""
        file_path = self.decisions_dir / f"{proposal.id}.json"
        file_path.write_text(json.dumps(proposal.__dict__, ensure_ascii=False, indent=2), encoding="utf-8")

    def load_proposal(self, proposal_id: str) -> Optional[DecisionProposal]:
        """Carga la propuesta desde el fichero."""
        file_path = self.decisions_dir / f"{proposal_id}.json"
        if not file_path.exists():
            return None
        data = json.loads(file_path.read_text(encoding="utf-8"))
        # Reconvierte las enumeraciones de cadena en objetos de enumeración
        if "decision_type" in data and isinstance(data["decision_type"], str):
            data["decision_type"] = DecisionType(data["decision_type"])
        if "priority" in data and isinstance(data["priority"], str):
            data["priority"] = DecisionPriority(data["priority"])
        return DecisionProposal(**data)

    def list_pending_proposals(self) -> List[DecisionProposal]:
        """Lista todas las propuestas pendientes de revisión."""
        proposals = []
        for file_path in self.decisions_dir.glob("PROP-*.json"):
            data = json.loads(file_path.read_text(encoding="utf-8"))
            proposal = DecisionProposal(**data)
            if proposal.status == "PENDING_REVIEW":
                proposals.append(proposal)
        return proposals

    def approve_proposal(
        self,
        proposal_id: str,
        reviewer: str,
        notes: str = "",
    ) -> Decision:
        """Una persona aprueba una propuesta, creando una decisión formal."""
        proposal = self.load_proposal(proposal_id)
        if not proposal:
            raise ValueError(f"Propuesta no encontrada: {proposal_id}")

        if proposal.status != "PENDING_REVIEW":
            raise ValueError(f"La propuesta no está en revisión: {proposal.status}")

        # Crea la decisión formal
        decision = Decision(
            id=generate_decision_id(),
            finding_id=proposal.finding_id,
            requirement_id=proposal.requirement_id,
            tipo=proposal.decision_type.value,
            descripcion=proposal.description,
            justificacion=proposal.justification,
            estado=DecisionState.APPROVED,
            propuesto_por=proposal.proposed_by,
            aprobado_por=reviewer,
            propuesto_en=proposal.proposed_at,
            aprobado_en=datetime.now(timezone.utc).isoformat(),
        )

        # Gestiona los campos específicos por tipo
        if proposal.decision_type == DecisionType.EXCEPTION:
            decision.vencimiento = proposal.exception_expires_at

        # Actualiza el estado de la propuesta
        proposal.status = "APPROVED"
        proposal.reviewed_by = reviewer
        proposal.reviewed_at = datetime.now(timezone.utc).isoformat()
        proposal.review_notes = notes
        self._save_proposal(proposal)

        # Guarda la decisión
        self._save_decision(decision)

        return decision

    def reject_proposal(
        self,
        proposal_id: str,
        reviewer: str,
        reason: str,
    ) -> DecisionProposal:
        """Una persona rechaza una propuesta."""
        proposal = self.load_proposal(proposal_id)
        if not proposal:
            raise ValueError(f"Propuesta no encontrada: {proposal_id}")

        proposal.status = "REJECTED"
        proposal.reviewed_by = reviewer
        proposal.reviewed_at = datetime.now(timezone.utc).isoformat()
        proposal.review_notes = f"RECHAZADA: {reason}"
        self._save_proposal(proposal)

        return proposal

    def request_more_info(
        self,
        proposal_id: str,
        reviewer: str,
        info_requested: str,
    ) -> DecisionProposal:
        """Una persona solicita más información."""
        proposal = self.load_proposal(proposal_id)
        if not proposal:
            raise ValueError(f"Propuesta no encontrada: {proposal_id}")

        proposal.status = "NEEDS_MORE_INFO"
        proposal.reviewed_by = reviewer
        proposal.reviewed_at = datetime.now(timezone.utc).isoformat()
        proposal.review_notes = f"SE REQUIERE MÁS INFO: {info_requested}"
        self._save_proposal(proposal)

        return proposal

    def _save_decision(self, decision: Decision) -> None:
        """Guarda la decisión en un fichero."""
        file_path = self.decisions_dir / f"{decision.id}.json"
        file_path.write_text(json.dumps(decision.__dict__, ensure_ascii=False, indent=2), encoding="utf-8")


class ExceptionManager:
    """Gestiona las excepciones (formales, limitadas en el tiempo y con seguimiento)."""

    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.exceptions_dir = ruta_capa_norma(project_root) / "exceptions"
        self.exceptions_dir.mkdir(parents=True, exist_ok=True)

    def create_exception(
        self,
        requirement_id: str,
        finding_id: str,
        decision_id: str,
        scope: str,
        review_condition: str,
        expires_at: Optional[str] = None,
        created_by: str = "",
    ) -> Exception_:
        """Crea una excepción formal a partir de una decisión aprobada."""
        exception = Exception_(
            id=generate_id(ID_PREFIX_EXCEPTION),
            requirement_id=requirement_id,
            finding_id=finding_id,
            decision_id=decision_id,
            alcance=scope,
            condicion_revision=review_condition,
            fecha_vencimiento=expires_at,
            activa=True,
            creada_en=datetime.now(timezone.utc).isoformat(),
            creada_por=created_by,
        )
        self._save_exception(exception)
        return exception

    def _save_exception(self, exception: Exception_) -> None:
        file_path = self.exceptions_dir / f"{exception.id}.json"
        file_path.write_text(json.dumps(exception.__dict__, ensure_ascii=False, indent=2), encoding="utf-8")

    def get_exception(self, exception_id: str) -> Optional[Exception_]:
        file_path = self.exceptions_dir / f"{exception_id}.json"
        if not file_path.exists():
            return None
        data = json.loads(file_path.read_text(encoding="utf-8"))
        return Exception_(**data)

    def list_active_exceptions(self, requirement_id: Optional[str] = None) -> List[Exception_]:
        exceptions = []
        for file_path in self.exceptions_dir.glob("EXC-*.json"):
            data = json.loads(file_path.read_text(encoding="utf-8"))
            exc = Exception_(**data)
            if exc.activa:
                if requirement_id is None or exc.requirement_id == requirement_id:
                    exceptions.append(exc)
        return exceptions

    def check_expirations(self) -> List[Exception_]:
        """Comprueba las excepciones vencidas."""
        now = datetime.now(timezone.utc).isoformat()
        expired = []
        for file_path in self.exceptions_dir.glob("EXC-*.json"):
            data = json.loads(file_path.read_text(encoding="utf-8"))
            exc = Exception_(**data)
            if exc.activa and exc.fecha_vencimiento and exc.fecha_vencimiento < now:
                exc.activa = False
                self._save_exception(exc)
                expired.append(exc)
        return expired

    def revoke_exception(self, exception_id: str, reason: str, revoked_by: str) -> Exception_:
        """Revoca una excepción activa."""
        exception = self.get_exception(exception_id)
        if not exception:
            raise ValueError(f"Excepción no encontrada: {exception_id}")

        if not exception.activa:
            raise ValueError(f"La excepción ya está inactiva: {exception_id}")

        exception.activa = False
        exception.condicion_revision = f"{exception.condicion_revision}\n[REVOCADA {datetime.now(timezone.utc).isoformat()} por {revoked_by}]: {reason}"
        self._save_exception(exception)
        return exception


class RiskAcceptanceManager:
    """Gestiona las aceptaciones de riesgo formales."""

    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.risk_dir = ruta_capa_norma(project_root) / "risk_acceptances"
        self.risk_dir.mkdir(parents=True, exist_ok=True)

    def create_acceptance(
        self,
        finding_id: str,
        requirement_id: str,
        decision_id: str,
        risk_description: str,
        risk_impact: str,
        risk_likelihood: str,
        residual_risk: str,
        mitigation_measures: List[str],
        accepted_by: str,
        review_date: Optional[str] = None,
    ) -> RiskAcceptance:
        """Crea el registro formal de aceptación de riesgo."""
        acceptance = RiskAcceptance(
            id=f"RISK-{uuid.uuid4().hex[:12]}",
            finding_id=finding_id,
            requirement_id=requirement_id,
            decision_id=decision_id,
            risk_description=risk_description,
            risk_impact=risk_impact,
            risk_likelihood=risk_likelihood,
            residual_risk=residual_risk,
            mitigation_measures=mitigation_measures,
            accepted_by=accepted_by,
            accepted_at=datetime.now(timezone.utc).isoformat(),
            review_date=review_date,
            active=True,
        )
        self._save_acceptance(acceptance)
        return acceptance

    def _save_acceptance(self, acceptance: RiskAcceptance) -> None:
        file_path = self.risk_dir / f"{acceptance.id}.json"
        file_path.write_text(json.dumps(acceptance.__dict__, ensure_ascii=False, indent=2), encoding="utf-8")

    def get_acceptance(self, acceptance_id: str) -> Optional[RiskAcceptance]:
        file_path = self.risk_dir / f"{acceptance_id}.json"
        if not file_path.exists():
            return None
        data = json.loads(file_path.read_text(encoding="utf-8"))
        return RiskAcceptance(**data)

    def list_active_acceptances(self) -> List[RiskAcceptance]:
        acceptances = []
        for file_path in self.risk_dir.glob("RISK-*.json"):
            data = json.loads(file_path.read_text(encoding="utf-8"))
            acc = RiskAcceptance(**data)
            if acc.active:
                acceptances.append(acc)
        return acceptances

    def review_acceptance(self, acceptance_id: str, reviewer: str, continue_acceptance: bool, notes: str) -> RiskAcceptance:
        """Revisa una aceptación de riesgo (revisión periódica)."""
        acceptance = self.get_acceptance(acceptance_id)
        if not acceptance:
            raise ValueError(f"Aceptación no encontrada: {acceptance_id}")

        if not continue_acceptance:
            acceptance.active = False
            acceptance.active = False  # Asignación repetida para satisfacer el comprobador de tipos
            # RiskAcceptance no tiene el campo 'active' en el dominio, pero puede añadirse

        acceptance.review_date = (datetime.now(timezone.utc) + timedelta(days=365)).isoformat()  # Próxima revisión en 1 año
        self._save_acceptance(acceptance)
        return acceptance
