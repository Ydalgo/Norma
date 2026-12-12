# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Modelos de datos para el actualizador regulatorio."""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Optional, List, Dict, Any
import hashlib
import json


class SourceType(str, Enum):
    """Tipo de fuente oficial."""
    BOE = "BOE"                    # Boletín Oficial del Estado
    EURLEX = "EURLEX"              # EUR-Lex (derecho de la UE)
    CCNCERT = "CCNCERT"            # Guías del CCN-CERT
    AEPD = "AEPD"                  # Agencia Española de Protección de Datos
    DOUE = "DOUE"                  # Diario Oficial de la UE
    MINISTERIO = "MINISTERIO"      # Sedes ministeriales
    CUSTOM = "CUSTOM"              # Fuente personalizada configurada


class ChangeType(str, Enum):
    """Tipo de cambio detectado."""
    NEW_INSTRUMENT = "NEW_INSTRUMENT"
    NEW_VERSION = "NEW_VERSION"
    MODIFIED = "MODIFIED"
    REPEALED = "REPEALED"
    CORRECTION = "CORRECTION"
    NEW_REQUIREMENT = "NEW_REQUIREMENT"
    MODIFIED_REQUIREMENT = "MODIFIED_REQUIREMENT"
    REMOVED_REQUIREMENT = "REMOVED_REQUIREMENT"
    DATE_CHANGE = "DATE_CHANGE"
    STATUS_CHANGE = "STATUS_CHANGE"


class ChangeSeverity(str, Enum):
    """Severidad del cambio para la evaluación de impacto."""
    CRITICAL = "CRITICAL"      # Cambio disruptivo, exige acción inmediata
    HIGH = "HIGH"              # Cambio significativo, requiere revisión
    MEDIUM = "MEDIUM"          # Cambio notable, vigilar
    LOW = "LOW"                # Cambio menor, informativo
    INFORMATIONAL = "INFORMATIONAL"  # Sin acción necesaria


@dataclass
class UpdateSource:
    """Configuración de una fuente oficial de actualizaciones."""
    id: str
    name: str
    type: SourceType
    base_url: str
    # Autenticación (si es necesaria)
    auth_config: Dict[str, Any] = field(default_factory=dict)
    # Limitación de tasa
    rate_limit_rps: float = 1.0
    # Cabeceras personalizadas
    headers: Dict[str, str] = field(default_factory=dict)
    # Configuración específica de la fuente
    config: Dict[str, Any] = field(default_factory=dict)
    # Habilitada
    enabled: bool = True
    # Última comprobación
    last_checked: Optional[str] = None
    # Última actualización correcta
    last_updated: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "type": self.type.value,
            "base_url": self.base_url,
            "auth_config": self.auth_config,
            "rate_limit_rps": self.rate_limit_rps,
            "headers": self.headers,
            "config": self.config,
            "enabled": self.enabled,
            "last_checked": self.last_checked,
            "last_updated": self.last_updated,
        }


@dataclass
class UpdateCheckResult:
    """Resultado de comprobar actualizaciones en una fuente."""
    source_id: str
    checked_at: str
    has_updates: bool
    new_instruments: List[str] = field(default_factory=list)
    updated_instruments: List[str] = field(default_factory=list)
    error: Optional[str] = None
    raw_response_hash: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source_id": self.source_id,
            "checked_at": self.checked_at,
            "has_updates": self.has_updates,
            "new_instruments": self.new_instruments,
            "updated_instruments": self.updated_instruments,
            "error": self.error,
            "raw_response_hash": self.raw_response_hash,
        }


@dataclass
class InstrumentChange:
    """Cambio detectado en un instrumento."""
    instrument_id: str
    change_type: ChangeType
    severity: ChangeSeverity
    previous_version: Optional[str] = None
    new_version: Optional[str] = None
    description: str = ""
    affected_articles: List[str] = field(default_factory=list)
    detected_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    raw_diff: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "instrument_id": self.instrument_id,
            "change_type": self.change_type.value,
            "severity": self.severity.value,
            "previous_version": self.previous_version,
            "new_version": self.new_version,
            "description": self.description,
            "affected_articles": self.affected_articles,
            "detected_at": self.detected_at,
            "raw_diff": self.raw_diff,
        }


@dataclass
class RequirementChange:
    """Cambio detectado en un requisito."""
    requirement_id: str
    instrument_id: str
    change_type: ChangeType
    severity: ChangeSeverity
    description: str = ""
    previous_text: Optional[str] = None
    new_text: Optional[str] = None
    previous_criticality: Optional[str] = None
    new_criticality: Optional[str] = None
    previous_verifier: Optional[str] = None
    new_verifier: Optional[str] = None
    detected_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "requirement_id": self.requirement_id,
            "instrument_id": self.instrument_id,
            "change_type": self.change_type.value,
            "severity": self.severity.value,
            "description": self.description,
            "previous_text": self.previous_text,
            "new_text": self.new_text,
            "previous_criticality": self.previous_criticality,
            "new_criticality": self.new_criticality,
            "previous_verifier": self.previous_verifier,
            "new_verifier": self.new_verifier,
            "detected_at": self.detected_at,
        }


@dataclass
class UpdatePackage:
    """Paquete de actualización completo listo para revisión."""
    id: str
    source_id: str
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    instrument_changes: List[InstrumentChange] = field(default_factory=list)
    requirement_changes: List[RequirementChange] = field(default_factory=list)
    # Evaluación de impacto
    affected_instruments: List[str] = field(default_factory=list)
    affected_requirements: List[str] = field(default_factory=list)
    # Estado de revisión
    status: str = "PENDING_REVIEW"  # PENDING_REVIEW, APPROVED, REJECTED, APPLIED
    reviewed_at: Optional[str] = None
    reviewed_by: Optional[str] = None
    review_notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "source_id": self.source_id,
            "created_at": self.created_at,
            "instrument_changes": [c.to_dict() for c in self.instrument_changes],
            "requirement_changes": [c.to_dict() for c in self.requirement_changes],
            "affected_instruments": self.affected_instruments,
            "affected_requirements": self.affected_requirements,
            "status": self.status,
            "reviewed_at": self.reviewed_at,
            "reviewed_by": self.reviewed_by,
            "review_notes": self.review_notes,
        }

    @classmethod
    def create(cls, source_id: str) -> "UpdatePackage":
        pkg_id = f"UPD-{hashlib.sha256(f'{source_id}{datetime.now(timezone.utc).isoformat()}'.encode()).hexdigest()[:12]}"
        return cls(id=pkg_id, source_id=source_id)

    def add_instrument_change(self, change: InstrumentChange) -> None:
        self.instrument_changes.append(change)
        if change.instrument_id not in self.affected_instruments:
            self.affected_instruments.append(change.instrument_id)

    def add_requirement_change(self, change: RequirementChange) -> None:
        self.requirement_changes.append(change)
        if change.requirement_id not in self.affected_requirements:
            self.affected_requirements.append(change.requirement_id)

    def get_summary(self) -> Dict[str, int]:
        return {
            "total_instrument_changes": len(self.instrument_changes),
            "total_requirement_changes": len(self.requirement_changes),
            "by_severity_instrument": self._count_by_severity(self.instrument_changes),
            "by_severity_requirement": self._count_by_severity(self.requirement_changes),
            "by_type_instrument": self._count_by_type(self.instrument_changes),
            "by_type_requirement": self._count_by_type(self.requirement_changes),
        }

    def _count_by_severity(self, changes: List) -> Dict[str, int]:
        counts = {}
        for c in changes:
            counts[c.severity.value] = counts.get(c.severity.value, 0) + 1
        return counts

    def _count_by_type(self, changes: List) -> Dict[str, int]:
        counts = {}
        for c in changes:
            counts[c.change_type.value] = counts.get(c.change_type.value, 0) + 1
        return counts


@dataclass
class UpdateReview:
    """Registro de la revisión humana de un paquete de actualización."""
    package_id: str
    reviewer: str
    decision: str  # APPROVED, REJECTED, NEEDS_MORE_INFO
    notes: str = ""
    reviewed_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    # Aprobación selectiva
    approved_changes: List[str] = field(default_factory=list)  # Identificadores de cambio
    rejected_changes: List[str] = field(default_factory=list)


class ScheduleFrequency(str, Enum):
    """Frecuencia de las comprobaciones programadas."""
    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    CUSTOM = "custom"


@dataclass
class ScheduledJob:
    """Una comprobación de actualizaciones programada."""
    source_id: str
    frequency: ScheduleFrequency
    custom_interval_hours: Optional[int] = None  # Para la frecuencia CUSTOM
    last_run: Optional[str] = None
    next_run: Optional[str] = None
    enabled: bool = True
    consecutive_failures: int = 0
    max_failures: int = 3

    def calculate_next_run(self, from_time: Optional[datetime] = None) -> datetime:
        """Calcula la próxima ejecución según la frecuencia."""
        base = from_time or datetime.now(timezone.utc)

        if self.frequency == ScheduleFrequency.HOURLY:
            return base + timedelta(hours=1)
        elif self.frequency == ScheduleFrequency.DAILY:
            # Ejecuta a las 3 de la mañana UTC por defecto
            next_run = base.replace(hour=3, minute=0, second=0, microsecond=0)
            if next_run <= base:
                next_run += timedelta(days=1)
            return next_run
        elif self.frequency == ScheduleFrequency.WEEKLY:
            # Ejecuta el lunes a las 3 de la mañana UTC
            days_ahead = (0 - base.weekday()) % 7  # Lunes = 0
            if days_ahead == 0 and base.hour >= 3:
                days_ahead = 7
            next_run = base.replace(hour=3, minute=0, second=0, microsecond=0) + timedelta(days=days_ahead)
            return next_run
        elif self.frequency == ScheduleFrequency.MONTHLY:
            # Ejecuta el día 1 de mes a las 3 de la mañana UTC
            if base.day == 1 and base.hour < 3:
                next_run = base.replace(hour=3, minute=0, second=0, microsecond=0)
            else:
                # Primer día del mes siguiente
                if base.month == 12:
                    next_run = base.replace(year=base.year + 1, month=1, day=1, hour=3, minute=0, second=0, microsecond=0)
                else:
                    next_run = base.replace(month=base.month + 1, day=1, hour=3, minute=0, second=0, microsecond=0)
            return next_run
        elif self.frequency == ScheduleFrequency.CUSTOM:
            hours = self.custom_interval_hours or 24
            return base + timedelta(hours=hours)

        return base + timedelta(days=1)  # Diario por defecto
