# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Generación de resúmenes operativos para NORMA."""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from collections import defaultdict

from norma.domain.entities import (
    Finding,
    Requirement,
    Project,
    Assessment,
    ComplianceState,
)
from norma.catalog.models import Requirement as CatalogRequirement


@dataclass
class DomainSummary:
    """Resumen de un dominio concreto."""
    domain: str
    total: int
    conformes: int
    no_conformes: int
    pendientes: int
    no_aplica: int
    no_verificable: int
    excepciones: int

    @property
    def compliance_rate(self) -> float:
        if self.total == 0:
            return 0.0
        return (self.conformes + self.no_aplica) / self.total * 100


@dataclass
class CriticalitySummary:
    """Resumen de un nivel de criticidad."""
    criticality: str
    total: int
    conformes: int
    no_conformes: int
    pendientes: int
    no_aplica: int
    no_verificable: int
    excepciones: int

    @property
    def non_compliant_critical(self) -> int:
        return self.no_conformes + self.pendientes + self.no_verificable


class SummaryGenerator:
    """Genera resúmenes operativos a partir de los hallazgos de la evaluación."""

    def __init__(
        self,
        project_id: str,
        project_name: str,
        findings: List[Finding],
        requirements: Dict[str, Requirement],
        assessment_id: str,
        catalog_id: str,
        catalog_version: str,
    ):
        self.project_id = project_id
        self.project_name = project_name
        self.findings = findings
        self.requirements = requirements
        self.assessment_id = assessment_id
        self.catalog_id = catalog_id
        self.catalog_version = catalog_version

    def generate(self) -> Dict:
        """Genera el resumen operativo completo."""
        state_counts = self._count_by_state()
        by_criticality = self._summarize_by_criticality()
        by_domain = self._summarize_by_domain()
        alerts = self._generate_alerts(state_counts)

        return {
            "project_id": self.project_id,
            "project_name": self.project_name,
            "assessment_id": self.assessment_id,
            "catalog_id": self.catalog_id,
            "catalog_version": self.catalog_version,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_controls": len(self.findings),
            "conformes": state_counts.get("CONFORME", 0),
            "no_conformes": state_counts.get("NO_CONFORME", 0),
            "pendientes": state_counts.get("PENDIENTE", 0),
            "no_aplica": state_counts.get("NO_APLICA", 0),
            "no_verificable": state_counts.get("NO_VERIFICABLE", 0),
            "excepciones": state_counts.get("EXCEPCION_ACEPTADA", 0),
            "by_criticality": by_criticality,
            "by_domain": by_domain,
            "alerts": alerts,
        }

    def _count_by_state(self) -> Dict[str, int]:
        counts = defaultdict(int)
        for f in self.findings:
            counts[f.compliance_state.value] += 1
        return dict(counts)

    def _summarize_by_criticality(self) -> Dict[str, Dict[str, int]]:
        crit_counts = defaultdict(lambda: defaultdict(int))
        for f in self.findings:
            crit_counts[f.criticidad_intrinseca][f.compliance_state.value] += 1
        return {k: dict(v) for k, v in crit_counts.items()}

    def _summarize_by_domain(self) -> Dict[str, Dict[str, int]]:
        domain_counts = defaultdict(lambda: defaultdict(int))
        for f in self.findings:
            req = self.requirements.get(f.requirement_id)
            if req:
                domain = self._extract_domain(req)
                domain_counts[domain][f.compliance_state.value] += 1
        return {k: dict(v) for k, v in domain_counts.items()}

    def _extract_domain(self, req) -> str:
        """Extrae el dominio de un requisito."""
        if hasattr(req, 'anexo') and req.anexo:
            return f"Anexo {req.anexo}"
        if hasattr(req, 'article') and req.article:
            parts = req.article.split()
            if len(parts) >= 2:
                return f"{parts[0]} {parts[1].split('.')[0]}"
        return "General"

    def _generate_alerts(self, state_counts: Dict[str, int]) -> List[str]:
        alerts = []
        if state_counts.get("NO_CONFORME", 0) > 0:
            alerts.append(f"{state_counts['NO_CONFORME']} controles NO_CONFORME")
        if state_counts.get("NO_VERIFICABLE", 0) > 0:
            alerts.append(f"{state_counts['NO_VERIFICABLE']} controles NO_VERIFICABLE")
        if state_counts.get("PENDIENTE", 0) > 10:
            alerts.append(f"Muchos pendientes ({state_counts['PENDIENTE']})")
        return alerts