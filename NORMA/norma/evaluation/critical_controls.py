# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Políticas de controles críticos: controles no exceptuables y requisitos obligatorios."""

from __future__ import annotations
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple
from pathlib import Path

from norma.domain.entities import Requirement, Finding, ComplianceState
from norma.domain.identifiers import generate_finding_id
from norma.domain.states import FindingState


class ControlCategory(str, Enum):
    """Categorías de controles críticos."""
    LEGAL_MANDATORY = "LEGAL_MANDATORY"           # Requisito legal, sin excepciones
    SAFETY_CRITICAL = "SAFETY_CRITICAL"           # Seguridad de personas, sin excepciones
    DATA_PROTECTION_CORE = "DATA_PROTECTION_CORE"  # Principios nucleares del RGPD
    SECURITY_FUNDAMENTAL = "SECURITY_FUNDAMENTAL"  # Seguridad fundamental
    REGULATORY_NON_DEROGABLE = "REGULATORY_NON_DEROGABLE"  # Innegociable por normativa
    CONTRACTUAL_NON_DEROGABLE = "CONTRACTUAL_NON_DEROGABLE"  # Innegociable por contrato


class PolicyAction(str, Enum):
    """Acciones cuando se incumple un control crítico."""
    BLOCK_DEPLOYMENT = "BLOCK_DEPLOYMENT"
    REQUIRE_ESCALATION = "REQUIRE_ESCALATION"
    AUTO_CREATE_INCIDENT = "AUTO_CREATE_INCIDENT"
    NOTIFY_AUTHORITIES = "NOTIFY_AUTHORITIES"
    BLOCK_EXCEPTION = "BLOCK_EXCEPTION"  # No se puede crear la excepción


@dataclass
class CriticalControlRule:
    """Regla que define un control crítico."""
    id: str
    name: str
    category: ControlCategory
    description: str
    # Criterios de coincidencia
    requirement_patterns: List[str] = field(default_factory=list)  # Patrones regex para identificadores de requisito
    instrument_ids: List[str] = field(default_factory=list)  # Instrumentos concretos
    article_patterns: List[str] = field(default_factory=list)  # Patrones de artículo
    keywords: List[str] = field(default_factory=list)  # Palabras clave en el texto del requisito
    # Acciones
    actions: List[PolicyAction] = field(default_factory=list)
    # Condiciones de sustitución (excepcionales)
    allow_override: bool = False
    override_requires: List[str] = field(default_factory=list)  # Roles necesarios para sustituir
    override_justification_required: bool = True
    # Metadatos
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    created_by: str = ""
    active: bool = True

    def matches(self, requirement) -> bool:
        """Comprueba si esta regla se aplica a un requisito."""
        if not self.active:
            return False

        # Comprueba el instrumento
        if self.instrument_ids and getattr(requirement, 'instrument_id', None) not in self.instrument_ids:
            return False

        # Comprueba el artículo
        if self.article_patterns:
            article = getattr(requirement, 'article', '')
            if not any(pattern in article for pattern in self.article_patterns):
                return False

        # Comprueba los patrones de identificador de requisito
        if self.requirement_patterns:
            req_id = getattr(requirement, 'id', '')
            import re
            if not any(re.search(pattern, req_id) for pattern in self.requirement_patterns):
                return False

        # Comprueba las palabras clave en el texto
        if self.keywords:
            text = f"{getattr(requirement, 'operative_paraphrase', '')} {getattr(requirement, 'official_text', '')}".lower()
            if not any(kw.lower() in text for kw in self.keywords):
                return False

        return True


@dataclass
class CriticalControlViolation:
    """Registro de un incumplimiento de control crítico."""
    id: str
    rule_id: str
    finding_id: str
    requirement_id: str
    detected_at: str
    # Resolución
    resolved: bool = False
    resolved_at: Optional[str] = None
    resolved_by: str = ""
    resolution_type: str = ""  # REMEDIATED, ESCALATED, INCIDENT_CREATED, AUTHORITIES_NOTIFIED
    notes: str = ""


class CriticalControlPolicy:
    """Motor de políticas para los controles críticos."""

    def __init__(self, policy_dir: Path):
        self.policy_dir = policy_dir
        self.policy_dir.mkdir(parents=True, exist_ok=True)
        self.rules: List[CriticalControlRule] = []
        self.violations_dir = policy_dir / "violations"
        self.violations_dir.mkdir(parents=True, exist_ok=True)
        self._load_rules()

    def _load_rules(self) -> None:
        """Carga las reglas desde los ficheros."""
        for file_path in self.policy_dir.glob("*.json"):
            try:
                data = json.loads(file_path.read_text(encoding="utf-8"))
                # Reconvierte las enumeraciones de cadena en objetos de enumeración
                if "category" in data and isinstance(data["category"], str):
                    data["category"] = ControlCategory(data["category"])
                if "actions" in data and isinstance(data["actions"], list):
                    data["actions"] = [PolicyAction(a) for a in data["actions"]]
                self.rules.append(CriticalControlRule(**data))
            except Exception:
                pass  # Omite los ficheros no válidos

    def add_rule(self, rule: CriticalControlRule) -> None:
        """Añade una regla de control crítico nueva."""
        self.rules.append(rule)
        self._save_rule(rule)

    def _save_rule(self, rule: CriticalControlRule) -> None:
        file_path = self.policy_dir / f"{rule.id}.json"
        file_path.write_text(json.dumps(rule.__dict__, ensure_ascii=False, indent=2), encoding="utf-8")

    def remove_rule(self, rule_id: str) -> bool:
        """Elimina una regla."""
        for i, rule in enumerate(self.rules):
            if rule.id == rule_id:
                self.rules.pop(i)
                file_path = self.policy_dir / f"{rule_id}.json"
                if file_path.exists():
                    file_path.unlink()
                return True
        return False

    def get_applicable_rules(self, requirement) -> List[CriticalControlRule]:
        """Obtiene todas las reglas que se aplican a un requisito."""
        return [rule for rule in self.rules if rule.matches(requirement)]

    def check_requirement(self, requirement, finding_id: str = "") -> List[CriticalControlViolation]:
        """Comprueba si un requisito incumple alguna regla de control crítico."""
        violations = []
        applicable_rules = self.get_applicable_rules(requirement)

        for rule in applicable_rules:
            violation = CriticalControlViolation(
                id=f"VIOL-{uuid.uuid4().hex[:12]}",
                rule_id=rule.id,
                finding_id=finding_id,
                requirement_id=getattr(requirement, 'id', ''),
                detected_at=datetime.now(timezone.utc).isoformat(),
            )
            violations.append(violation)
            self._save_violation(violation)

        return violations

    def _save_violation(self, violation: CriticalControlViolation) -> None:
        file_path = self.violations_dir / f"{violation.id}.json"
        file_path.write_text(json.dumps(violation.__dict__, ensure_ascii=False, indent=2), encoding="utf-8")

    def can_create_exception(self, requirement) -> Tuple[bool, str]:
        """Comprueba si se puede crear una excepción para este requisito."""
        applicable_rules = self.get_applicable_rules(requirement)

        for rule in applicable_rules:
            if PolicyAction.BLOCK_EXCEPTION in rule.actions:
                if not rule.allow_override:
                    return False, f"Bloqueado por control crítico: {rule.name} ({rule.category.value})"
                else:
                    # La sustitución es posible pero exige justificación
                    override_reqs = ", ".join(rule.override_requires) if rule.override_requires else "autorización"
                    return False, f"Requiere {override_reqs} para excepción (control: {rule.name})"

        return True, ""

    def get_required_actions(self, requirement) -> List[PolicyAction]:
        """Obtiene las acciones necesarias ante un incumplimiento de control crítico."""
        actions = set()
        for rule in self.get_applicable_rules(requirement):
            actions.update(rule.actions)
        return list(actions)

    def apply_actions(self, finding, requirement, actions: List[PolicyAction]) -> Dict[str, Any]:
        """Aplica las acciones de política ante un incumplimiento."""
        results = {}

        for action in actions:
            if action == PolicyAction.BLOCK_DEPLOYMENT:
                results["deployment_blocked"] = True
                results["block_reason"] = "Violación de control crítico"
            elif action == PolicyAction.REQUIRE_ESCALATION:
                results["escalation_required"] = True
                results["escalation_reason"] = "Violación de control crítico"
            elif action == PolicyAction.AUTO_CREATE_INCIDENT:
                results["incident_created"] = True
                # Se integraría con la gestión de incidentes
            elif action == PolicyAction.NOTIFY_AUTHORITIES:
                results["authorities_notified"] = True
                # Se integraría con el sistema de notificaciones

        return results


# Reglas de control crítico predefinidas para las normativas habituales
def create_default_critical_controls(policy: CriticalControlPolicy) -> List[CriticalControlRule]:
    """Crea las reglas de control crítico por defecto para las normativas de España y la UE."""
    rules = []

    # Principios nucleares del RGPD: innegociables
    rules.append(CriticalControlRule(
        id="CC-GDPR-001",
        name="RGPD Principio de Licitud",
        category=ControlCategory.DATA_PROTECTION_CORE,
        description="El tratamiento debe tener base jurídica (Art. 6 RGPD)",
        instrument_ids=["REG-2016-679"],
        article_patterns=["Art. 6"],
        keywords=["base jurídica", "licitud", "consentimiento"],
        actions=[PolicyAction.BLOCK_EXCEPTION, PolicyAction.REQUIRE_ESCALATION],
        allow_override=False,
    ))

    rules.append(CriticalControlRule(
        id="CC-GDPR-002",
        name="RGPD Derechos de los Interesados",
        category=ControlCategory.DATA_PROTECTION_CORE,
        description="Garantizar derechos ARCO/ARSO (Art. 12-22 RGPD)",
        instrument_ids=["REG-2016-679"],
        article_patterns=["Art. 1[2-9]", "Art. 2[0-2]"],
        keywords=["derechos", "acceso", "rectificación", "supresión", "portabilidad"],
        actions=[PolicyAction.BLOCK_EXCEPTION, PolicyAction.REQUIRE_ESCALATION],
        allow_override=False,
    ))

    rules.append(CriticalControlRule(
        id="CC-GDPR-003",
        name="RGPD Notificación de Brechas",
        category=ControlCategory.DATA_PROTECTION_CORE,
        description="Notificar brechas en 72 horas (Art. 33 RGPD)",
        instrument_ids=["REG-2016-679"],
        article_patterns=["Art. 33"],
        keywords=["brecha", "violación", "notificación", "72 horas"],
        actions=[PolicyAction.BLOCK_EXCEPTION, PolicyAction.AUTO_CREATE_INCIDENT, PolicyAction.NOTIFY_AUTHORITIES],
        allow_override=False,
    ))

    # ENS: categorías altas
    rules.append(CriticalControlRule(
        id="CC-ENS-001",
        name="ENS Cifrado de Comunicaciones",
        category=ControlCategory.SECURITY_FUNDAMENTAL,
        description="Cifrado obligatorio para comunicaciones sensibles (RD 311/2022)",
        instrument_ids=["RD-311-2022"],
        article_patterns=["Art. 16"],
        keywords=["cifrado", "comunicaciones", "tls", "ssl"],
        actions=[PolicyAction.BLOCK_EXCEPTION, PolicyAction.REQUIRE_ESCALATION],
        allow_override=True,
        override_requires=["CISO", "DPO"],
    ))

    rules.append(CriticalControlRule(
        id="CC-ENS-002",
        name="ENS Control de Acceso",
        category=ControlCategory.SECURITY_FUNDAMENTAL,
        description="Control de acceso basado en menor privilegio (RD 311/2022)",
        instrument_ids=["RD-311-2022"],
        article_patterns=["Art. 18"],
        keywords=["acceso", "menor privilegio", "autenticación", "mfa"],
        actions=[PolicyAction.BLOCK_EXCEPTION, PolicyAction.REQUIRE_ESCALATION],
        allow_override=True,
        override_requires=["CISO"],
    ))

    rules.append(CriticalControlRule(
        id="CC-ENS-003",
        name="ENS Continuidad del Negocio",
        category=ControlCategory.SAFETY_CRITICAL,
        description="Plan de continuidad y recuperación (RD 311/2022)",
        instrument_ids=["RD-311-2022"],
        article_patterns=["Art. 22"],
        keywords=["continuidad", "recuperación", "desastre", "backup"],
        actions=[PolicyAction.BLOCK_EXCEPTION, PolicyAction.REQUIRE_ESCALATION],
        allow_override=False,
    ))

    # AI Act: sistemas de IA de alto riesgo
    rules.append(CriticalControlRule(
        id="CC-AI-001",
        name="IA Act Sistema de Gestión de Riesgos",
        category=ControlCategory.REGULATORY_NON_DEROGABLE,
        description="Sistema de gestión de riesgos obligatorio para IA de alto riesgo (Art. 9)",
        instrument_ids=["REG-2024-1689"],
        article_patterns=["Art. 9"],
        keywords=["gestión de riesgos", "alto riesgo", "ciclo de vida"],
        actions=[PolicyAction.BLOCK_EXCEPTION, PolicyAction.REQUIRE_ESCALATION],
        allow_override=False,
    ))

    rules.append(CriticalControlRule(
        id="CC-AI-002",
        name="IA Act Gobernanza de Datos",
        category=ControlCategory.REGULATORY_NON_DEROGABLE,
        description="Gobernanza de datos de entrenamiento/validación/prueba (Art. 10)",
        instrument_ids=["REG-2024-1689"],
        article_patterns=["Art. 10"],
        keywords=["gobernanza de datos", "entrenamiento", "validación", "sesgo"],
        actions=[PolicyAction.BLOCK_EXCEPTION, PolicyAction.REQUIRE_ESCALATION],
        allow_override=False,
    ))

    rules.append(CriticalControlRule(
        id="CC-AI-003",
        name="IA Act Supervisión Humana",
        category=ControlCategory.SAFETY_CRITICAL,
        description="Supervisión humana efectiva obligatoria (Art. 14)",
        instrument_ids=["REG-2024-1689"],
        article_patterns=["Art. 14"],
        keywords=["supervisión humana", "human-in-the-loop", "human-on-the-loop"],
        actions=[PolicyAction.BLOCK_EXCEPTION, PolicyAction.BLOCK_DEPLOYMENT],
        allow_override=False,
    ))

    rules.append(CriticalControlRule(
        id="CC-AI-004",
        name="IA Act Precisión y Robustez",
        category=ControlCategory.REGULATORY_NON_DEROGABLE,
        description="Precisión, robustez y ciberseguridad (Art. 15)",
        instrument_ids=["REG-2024-1689"],
        article_patterns=["Art. 15"],
        keywords=["precisión", "robustez", "ciberseguridad", "ataque adversarial"],
        actions=[PolicyAction.BLOCK_EXCEPTION, PolicyAction.REQUIRE_ESCALATION],
        allow_override=False,
    ))

    # CRA: Cyber Resilience Act
    rules.append(CriticalControlRule(
        id="CC-CRA-001",
        name="CRA Requisitos Esenciales de Ciberseguridad",
        category=ControlCategory.REGULATORY_NON_DEROGABLE,
        description="Requisitos esenciales de ciberseguridad para productos con elementos digitales",
        instrument_ids=["REG-2024-2847"],
        article_patterns=["Art. 1[0-9]", "Art. 2[0-9]"],
        keywords=["ciberseguridad", "producto", "vulnerabilidad", "parche"],
        actions=[PolicyAction.BLOCK_EXCEPTION, PolicyAction.REQUIRE_ESCALATION],
        allow_override=False,
    ))

    for rule in rules:
        rule.created_by = "system_default"
        policy.add_rule(rule)

    return rules


class NonExceptionableControl:
    """Ayudante para comprobar si un requisito es no exceptuable."""

    def __init__(self, policy: CriticalControlPolicy):
        self.policy = policy

    def is_non_exceptionable(self, requirement) -> Tuple[bool, str]:
        """Comprueba si un requisito no admite excepciones (es no exceptuable)."""
        can_create, reason = self.policy.can_create_exception(requirement)
        return (not can_create, reason)

    def get_blocking_rules(self, requirement) -> List[CriticalControlRule]:
        """Obtiene las reglas que bloquean excepciones para este requisito."""
        rules = self.policy.get_applicable_rules(requirement)
        return [r for r in rules if PolicyAction.BLOCK_EXCEPTION in r.actions and not r.allow_override]

    def get_override_requirements(self, requirement) -> List[str]:
        """Obtiene los roles necesarios para sustituir los bloqueos de excepción."""
        roles = set()
        for rule in self.policy.get_applicable_rules(requirement):
            if PolicyAction.BLOCK_EXCEPTION in rule.actions and rule.allow_override:
                roles.update(rule.override_requires)
        return list(roles)
