# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Cargadores de requisitos RGPD y reglas de aplicabilidad del catalogo inicial."""

from __future__ import annotations
import json
from typing import List, Dict, Any
from datetime import datetime, timezone

from .models import (
    Jurisdiction,
    Instrument,
    InstrumentType,
    InstrumentStatus,
    Requirement,
    ApplicabilityRule,
    ApplicabilityStatus,
)
from .service import CatalogService
from norma.domain.identifiers import (
    generate_id,
    ID_PREFIX_REQUIREMENT,
)





# =============================================================================
# REQUISITOS - RGPD (muestra)
# =============================================================================

def load_rgpd_requirements(service: CatalogService) -> List[Requirement]:
    """Carga requisitos del RGPD (muestra)."""
    requirements = [
        Requirement(
            id=f"{ID_PREFIX_REQUIREMENT}-{generate_id('').split('-')[1]}",
            instrument_id="REG-2016-679",
            instrument_version="1.0",
            article="Art. 5",
            annex=None,
            section="1-2",
            official_text="Los datos personales serán tratados de manera lícita, leal y transparente...",
            operative_paraphrase="Garantizar principios de licitud, lealtad, transparencia, limitación de finalidad, minimización, exactitud, limitación del plazo de conservación, integridad y confidencialidad",
            obligated_subject="Responsable del tratamiento",
            subject_role="CONTROLLER",
            criticality="CRITICA",
            required_evidence="Políticas de tratamiento, registros de actividades (Art. 30), DPIA cuando proceda",
            associated_controls=["GDPR-PRINC-001"],
            implementation_status="SUPPORTED",
        ),
        Requirement(
            id=f"{ID_PREFIX_REQUIREMENT}-{generate_id('').split('-')[1]}",
            instrument_id="REG-2016-679",
            instrument_version="1.0",
            article="Art. 6",
            annex=None,
            section="1",
            official_text="El tratamiento solo será lícito si se cumple al menos una de las condiciones siguientes...",
            operative_paraphrase="Identificar y documentar base jurídica para cada tratamiento",
            obligated_subject="Responsable del tratamiento",
            subject_role="CONTROLLER",
            criticality="CRITICA",
            required_evidence="Registro de actividades con base jurídica por tratamiento",
            associated_controls=["GDPR-LAWFUL-001"],
            implementation_status="SUPPORTED",
        ),
        Requirement(
            id=f"{ID_PREFIX_REQUIREMENT}-{generate_id('').split('-')[1]}",
            instrument_id="REG-2016-679",
            instrument_version="1.0",
            article="Art. 25",
            annex=None,
            section="1-2",
            official_text="El responsable del tratamiento aplicará, tanto en el momento de determinar los medios del tratamiento como en el momento del propio tratamiento...",
            operative_paraphrase="Implementar protección de datos desde el diseño y por defecto",
            obligated_subject="Responsable del tratamiento",
            subject_role="CONTROLLER",
            criticality="ALTA",
            required_evidence="Documentación de medidas técnicas/organizativas (privacy by design/default)",
            associated_controls=["GDPR-PBD-001"],
            implementation_status="PARTIAL",
        ),
        Requirement(
            id=f"{ID_PREFIX_REQUIREMENT}-{generate_id('').split('-')[1]}",
            instrument_id="REG-2016-679",
            instrument_version="1.0",
            article="Art. 32",
            annex=None,
            section="1-2",
            official_text="El responsable y el encargado aplicarán medidas técnicas y organizativas apropiadas...",
            operative_paraphrase="Implementar medidas de seguridad adecuadas al riesgo (cifrado, confidencialidad, integridad, disponibilidad, resiliencia)",
            obligated_subject="Responsable del tratamiento / Encargado",
            subject_role="CONTROLLER",
            criticality="CRITICA",
            required_evidence="Análisis de riesgo, medidas implementadas, pruebas de seguridad",
            associated_controls=["GDPR-SEC-001"],
            implementation_status="SUPPORTED",
        ),
        Requirement(
            id=f"{ID_PREFIX_REQUIREMENT}-{generate_id('').split('-')[1]}",
            instrument_id="REG-2016-679",
            instrument_version="1.0",
            article="Art. 33",
            annex=None,
            section="1-5",
            official_text="En caso de violación de la seguridad de los datos personales, el responsable del tratamiento la notificará a la autoridad de control...",
            operative_paraphrase="Notificar violaciones de datos a la autoridad de control en 72 horas",
            obligated_subject="Responsable del tratamiento",
            subject_role="CONTROLLER",
            criticality="CRITICA",
            required_evidence="Procedimiento de notificación, registros de violaciones, evidencias de notificación",
            associated_controls=["GDPR-BREACH-001"],
            implementation_status="SUPPORTED",
        ),
        Requirement(
            id=f"{ID_PREFIX_REQUIREMENT}-{generate_id('').split('-')[1]}",
            instrument_id="REG-2016-679",
            instrument_version="1.0",
            article="Art. 35",
            annex=None,
            section="1",
            official_text="Cuando un tipo de tratamiento, en particular cuando se utilicen nuevas tecnologías... pueda entrañar un alto riesgo para los derechos y libertades...",
            operative_paraphrase="Realizar Evaluación de Impacto en Protección de Datos (EIPD/DPIA) cuando el tratamiento entrañe alto riesgo",
            obligated_subject="Responsable del tratamiento",
            subject_role="CONTROLLER",
            criticality="ALTA",
            required_evidence="EIPD/DPIA documentada, consulta a DPD si existe",
            associated_controls=["GDPR-DPIA-001"],
            implementation_status="PARTIAL",
        ),
    ]

    for req in requirements:
        existing = service.get_requirement(req.id)
        if not existing:
            service.create_requirement(req)

    return requirements


# =============================================================================
# REGLAS DE APLICABILIDAD (muestra)
# =============================================================================

def load_applicability_rules(service: CatalogService) -> List[ApplicabilityRule]:
    """Carga reglas de aplicabilidad de muestra para los requisitos anteriores."""
    rules = []

    # Reglas del ENS: aplica a sistemas del sector público español
    for req in service.list_requirements(instrument_id="RD-311-2022"):
        # Regla base: aplica al sector público en España
        rules.append(ApplicabilityRule(
            id=f"RULE-{generate_id('').split('-')[1]}",
            requirement_id=req.id,
            rule_type="include",
            condition_json=json.dumps({
                "pais_operacion": ["ES"],
                "naturaleza_publica": True,
            }),
            description="ENS aplica a sistemas de administraciones públicas españolas",
            confidence=1.0,
        ))

        # Regla contractual: también aplica si el contrato exige el ENS
        rules.append(ApplicabilityRule(
            id=f"RULE-{generate_id('').split('-')[1]}",
            requirement_id=req.id,
            rule_type="include",
            condition_json=json.dumps({
                "requisitos_contractuales": ["ENS"],
            }),
            description="ENS aplica por requisito contractual",
            confidence=1.0,
        ))

    # Reglas del Reglamento de IA: aplica a proveedores/desplegadores de IA de alto riesgo en la UE
    for req in service.list_requirements(instrument_id="REG-2024-1689"):
        rules.append(ApplicabilityRule(
            id=f"RULE-{generate_id('').split('-')[1]}",
            requirement_id=req.id,
            rule_type="include",
            condition_json=json.dumps({
                "pais_operacion": ["EU"],
                "usa_ia": True,
                "rol_ia": ["provider", "deployer"],
            }),
            description="AI Act aplica a proveedores/desplegadores de IA de alto riesgo en UE",
            confidence=0.9,
        ))

        # Excluye si no es de alto riesgo
        rules.append(ApplicabilityRule(
            id=f"RULE-{generate_id('').split('-')[1]}",
            requirement_id=req.id,
            rule_type="exclude",
            condition_json=json.dumps({
                "finalidad_ia": ["minimal_risk"],
            }),
            description="No aplica a IA de riesgo mínimo",
            confidence=0.8,
        ))

    # Reglas del RGPD: aplica a cualquier tratamiento de datos personales en la UE
    for req in service.list_requirements(instrument_id="REG-2016-679"):
        rules.append(ApplicabilityRule(
            id=f"RULE-{generate_id('').split('-')[1]}",
            requirement_id=req.id,
            rule_type="include",
            condition_json=json.dumps({
                "categorias_datos": ["personal"],
                "pais_operacion": ["EU", "ES"],
            }),
            description="RGPD aplica a tratamiento de datos personales en UE/EEE",
            confidence=1.0,
        ))

        # Excluye si no hay tratamiento de datos personales
        rules.append(ApplicabilityRule(
            id=f"RULE-{generate_id('').split('-')[1]}",
            requirement_id=req.id,
            rule_type="exclude",
            condition_json=json.dumps({
                "categorias_datos": [],
            }),
            description="No aplica si no hay tratamiento de datos personales",
            confidence=1.0,
        ))

    for rule in rules:
        existing = service.conn.execute(
            "SELECT id FROM catalog_applicability_rules WHERE id = ?", (rule.id,)
        ).fetchone()
        if not existing:
            service.create_applicability_rule(rule)

    return rules

