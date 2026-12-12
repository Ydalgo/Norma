# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Modelos de datos del catálogo normativo."""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional, List, Dict, Any
import json


class InstrumentType(str, Enum):
    """Tipos de instrumentos normativos."""
    LAW = "law"                    # Ley
    REGULATION = "regulation"      # Reglamento
    DIRECTIVE = "directive"        # Directiva
    ROYAL_DECREE = "royal_decree"  # Real Decreto
    ORDER = "order"                # Orden Ministerial
    STANDARD = "standard"          # Norma técnica (ISO, UNE, etc.)
    GUIDE = "guide"                # Guía, recomendación
    PROFILE = "profile"            # Perfil de cumplimiento
    CONTRACTUAL = "contractual"    # Requisito contractual


class InstrumentStatus(str, Enum):
    """Estado de un instrumento."""
    DRAFT = "DRAFT"
    IN_FORCE = "IN_FORCE"
    SUPERSEDED = "SUPERSEDED"
    REPEALED = "REPEALED"
    NOT_YET_IN_FORCE = "NOT_YET_IN_FORCE"


class ApplicabilityStatus(str, Enum):
    """Resultado de la evaluación de aplicabilidad."""
    APPLICABLE = "APPLICABLE"           # Obligatorio y aplicable
    NOT_APPLICABLE = "NOT_APPLICABLE"   # No aplica (con justificación)
    PENDING = "PENDING"                 # Pendiente de aclaración (datos faltantes)
    INCONCLUSIVE = "INCONCLUSIVE"       # La regla no proporciona respuesta definitiva
    VOLUNTARY = "VOLUNTARY"             # Voluntario/recomendado
    CONTRACTUAL = "CONTRACTUAL"         # Requisito contractual
    INFORMATIVE = "INFORMATIVE"         # Referencia informativa


@dataclass
class Jurisdiction:
    """Jurisdicción (país, región, etc.)."""
    id: str
    name: str
    level: str                          # Niveles: supranational, national, regional, local
    code: Optional[str] = None          # Código ISO
    parent_id: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "level": self.level,
            "code": self.code,
            "parent_id": self.parent_id,
            "created_at": self.created_at,
        }


@dataclass
class Instrument:
    """Instrumento normativo (ley, reglamento, norma, etc.)."""
    id: str
    jurisdiction_id: str
    type: InstrumentType
    title: str
    official_id: Optional[str] = None        # Número BOE, CELEX, ISBN
    official_url: Optional[str] = None
    language: str = "es"
    version: str = "1.0"
    previous_version_id: Optional[str] = None
    publication_date: Optional[str] = None
    entry_into_force_date: Optional[str] = None
    application_date: Optional[str] = None
    repeal_date: Optional[str] = None
    status: InstrumentStatus = InstrumentStatus.IN_FORCE
    authority_level: str = "binding"          # Valores: binding, harmonized, voluntary, contractual
    source_verification: str = "official"     # Valores: official, verified, unverified
    reproduction_license: Optional[str] = None
    content_hash: Optional[str] = None
    downloaded_at: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "jurisdiction_id": self.jurisdiction_id,
            "type": self.type.value,
            "title": self.title,
            "official_id": self.official_id,
            "official_url": self.official_url,
            "language": self.language,
            "version": self.version,
            "previous_version_id": self.previous_version_id,
            "publication_date": self.publication_date,
            "entry_into_force_date": self.entry_into_force_date,
            "application_date": self.application_date,
            "repeal_date": self.repeal_date,
            "status": self.status.value,
            "authority_level": self.authority_level,
            "source_verification": self.source_verification,
            "reproduction_license": self.reproduction_license,
            "content_hash": self.content_hash,
            "downloaded_at": self.downloaded_at,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass
class Requirement:
    """Requisito atómico de un instrumento."""
    id: str
    instrument_id: str
    instrument_version: str
    article: str
    annex: Optional[str] = None
    section: Optional[str] = None
    official_text: str = ""
    operative_paraphrase: str = ""
    obligated_subject: str = ""
    subject_role: str = ""
    applicability_condition: str = ""         # JSON: condiciones estructuradas
    criticality: str = "MEDIA"                # Valores: CRITICA, ALTA, MEDIA, BAJA
    known_consequences: str = ""
    required_evidence: str = ""
    associated_controls: List[str] = field(default_factory=list)
    automatic_verifier: Optional[str] = None
    requires_human_review: bool = False
    requires_specialist: bool = False
    implementation_status: str = "SUPPORTED"  # Valores: SUPPORTED, PARTIAL, NOT_SUPPORTED, PENDING_ANALYSIS
    last_reviewed: Optional[str] = None
    validated_by: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "instrument_id": self.instrument_id,
            "instrument_version": self.instrument_version,
            "article": self.article,
            "annex": self.annex,
            "section": self.section,
            "official_text": self.official_text,
            "operative_paraphrase": self.operative_paraphrase,
            "obligated_subject": self.obligated_subject,
            "subject_role": self.subject_role,
            "applicability_condition": self.applicability_condition,
            "criticality": self.criticality,
            "known_consequences": self.known_consequences,
            "required_evidence": self.required_evidence,
            "associated_controls": self.associated_controls,
            "automatic_verifier": self.automatic_verifier,
            "requires_human_review": self.requires_human_review,
            "requires_specialist": self.requires_specialist,
            "implementation_status": self.implementation_status,
            "last_reviewed": self.last_reviewed,
            "validated_by": self.validated_by,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass
class ApplicabilityRule:
    """Regla para determinar si un requisito aplica a un perfil de proyecto."""
    id: str
    requirement_id: str
    rule_type: str                          # Valores: include, exclude, conditional
    condition_json: str                     # Condición estructurada (JSON)
    description: str = ""
    confidence: float = 1.0                 # 0.0-1.0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def evaluate(self, profile: Dict[str, Any]) -> ApplicabilityStatus:
        """Evalúa la regla contra el perfil del proyecto. Devuelve el estado de aplicabilidad."""
        try:
            condition = json.loads(self.condition_json)
        except json.JSONDecodeError:
            return ApplicabilityStatus.PENDING

        if self.rule_type == "exclude":
            if self._matches(condition, profile):
                return ApplicabilityStatus.NOT_APPLICABLE
            return ApplicabilityStatus.INCONCLUSIVE  # Sin exclusión cumplida = inconcluso

        if self.rule_type == "include":
            if self._matches(condition, profile):
                return ApplicabilityStatus.APPLICABLE
            return ApplicabilityStatus.INCONCLUSIVE  # Sin inclusión explícita = inconcluso

        if self.rule_type == "conditional":
            if self._matches(condition, profile):
                return ApplicabilityStatus.APPLICABLE
            return ApplicabilityStatus.INCONCLUSIVE  # Condición no cumplida = inconcluso

        return ApplicabilityStatus.INCONCLUSIVE

    def _matches(self, condition: Dict[str, Any], profile: Dict[str, Any]) -> bool:
        """Comprobación simple de condiciones. Ampliar para lógica compleja."""
        for key, expected in condition.items():
            if key not in profile:
                return False
            actual = profile[key]
            
            # Normaliza ambos a listas para comparar
            if isinstance(expected, list):
                expected_vals = expected
            else:
                expected_vals = [expected]
                
            if isinstance(actual, list):
                actual_vals = actual
            else:
                actual_vals = [actual]
            
            # Caso especial: ambas listas vacías = coincidencia (sin categorías = sin categorías)
            if not expected_vals and not actual_vals:
                continue
            
            # Comprueba si algún valor real está entre los esperados
            if not any(v in expected_vals for v in actual_vals):
                return False
        return True


@dataclass
class CatalogSnapshot:
    """Instantánea del catálogo utilizada en una evaluación de proyecto."""
    id: str
    project_id: str
    catalog_version: str
    instrument_versions: Dict[str, str]     # instrument_id -> versión
    requirement_ids: List[str]
    profile_hash: str                       # Hash del perfil utilizado
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
