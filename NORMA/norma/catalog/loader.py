# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Cargador del catálogo inicial para los marcos normativos de España/UE."""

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
# JURISDICCIONES
# =============================================================================

def load_jurisdictions(service: CatalogService) -> List[Jurisdiction]:
    """Carga las jurisdicciones iniciales (UE, España, regiones)."""
    jurisdictions = [
        Jurisdiction(id="EU", name="Unión Europea", level="supranational", code="EU"),
        Jurisdiction(id="ES", name="España", level="national", code="ES", parent_id="EU"),
        Jurisdiction(id="ES-CT", name="Cataluña", level="regional", code="CT", parent_id="ES"),
        Jurisdiction(id="ES-MD", name="Comunidad de Madrid", level="regional", code="MD", parent_id="ES"),
        Jurisdiction(id="ES-AN", name="Andalucía", level="regional", code="AN", parent_id="ES"),
        Jurisdiction(id="ES-VC", name="Comunidad Valenciana", level="regional", code="VC", parent_id="ES"),
        Jurisdiction(id="ES-GA", name="Galicia", level="regional", code="GA", parent_id="ES"),
        Jurisdiction(id="ES-PV", name="País Vasco", level="regional", code="PV", parent_id="ES"),
    ]

    for j in jurisdictions:
        existing = service.get_jurisdiction(j.id)
        if not existing:
            service.create_jurisdiction(j)

    return jurisdictions


# =============================================================================
# INSTRUMENTOS - ENS (España)
# =============================================================================

def load_ens_instruments(service: CatalogService) -> List[Instrument]:
    """Carga los instrumentos del ENS (Esquema Nacional de Seguridad)."""
    instruments = [
        Instrument(
            id="RD-311-2022",
            jurisdiction_id="ES",
            type=InstrumentType.ROYAL_DECREE,
            title="Real Decreto 311/2022, de 3 de mayo, por el que se regula el Esquema Nacional de Seguridad",
            official_id="BOE-A-2022-7336",
            official_url="https://www.boe.es/eli/es/rd/2022/05/03/311/con",
            language="es",
            version="1.0",
            publication_date="2022-05-04",
            entry_into_force_date="2022-05-05",
            application_date="2022-05-05",
            status=InstrumentStatus.IN_FORCE,
            authority_level="binding",
            source_verification="official",
            reproduction_license="CC-BY-4.0 (BOE)",
        ),
        Instrument(
            id="CCN-STIC-803",
            jurisdiction_id="ES",
            type=InstrumentType.GUIDE,
            title="Guía CCN-STIC 803: Guía para la aplicación del ENS",
            official_id="CCN-STIC-803",
            official_url="https://www.ccn-cert.cni.es/es/guia-ccn-stic-803.html",
            language="es",
            version="2.0",
            publication_date="2022-07-01",
            entry_into_force_date="2022-07-01",
            status=InstrumentStatus.IN_FORCE,
            authority_level="harmonized",
            source_verification="official",
            reproduction_license="CC-BY-4.0",
        ),
        Instrument(
            id="CCN-STIC-804",
            jurisdiction_id="ES",
            type=InstrumentType.GUIDE,
            title="Guía CCN-STIC 804: Guía de auditoría del ENS",
            official_id="CCN-STIC-804",
            official_url="https://www.ccn-cert.cni.es/es/guia-ccn-stic-804.html",
            language="es",
            version="1.0",
            publication_date="2022-07-01",
            entry_into_force_date="2022-07-01",
            status=InstrumentStatus.IN_FORCE,
            authority_level="harmonized",
            source_verification="official",
            reproduction_license="CC-BY-4.0",
        ),
    ]

    for inst in instruments:
        existing = service.get_instrument(inst.id)
        if not existing:
            service.create_instrument(inst)

    return instruments


# =============================================================================
# INSTRUMENTOS - Reglamento de IA de la UE
# =============================================================================

def load_ai_act_instruments(service: CatalogService) -> List[Instrument]:
    """Carga los instrumentos del Reglamento de IA de la UE."""
    instruments = [
        Instrument(
            id="REG-2024-1689",
            jurisdiction_id="EU",
            type=InstrumentType.REGULATION,
            title="Reglamento (UE) 2024/1689 del Parlamento Europeo y del Consejo, de 13 de junio de 2024, por el que se establecen normas armonizadas en materia de inteligencia artificial",
            official_id="CELEX:32024R1689",
            official_url="https://eur-lex.europa.eu/eli/reg/2024/1689/oj",
            language="es",
            version="1.0",
            publication_date="2024-07-12",
            entry_into_force_date="2024-08-01",
            application_date="2026-08-02",  # General application
            status=InstrumentStatus.IN_FORCE,
            authority_level="binding",
            source_verification="official",
            reproduction_license="EU Public Domain",
        ),
    ]

    for inst in instruments:
        existing = service.get_instrument(inst.id)
        if not existing:
            service.create_instrument(inst)

    return instruments


# =============================================================================
# INSTRUMENTOS - Protección de datos (RGPD + LOPDGDD)
# =============================================================================

def load_data_protection_instruments(service: CatalogService) -> List[Instrument]:
    """Carga los instrumentos del RGPD y la LOPDGDD."""
    instruments = [
        Instrument(
            id="REG-2016-679",
            jurisdiction_id="EU",
            type=InstrumentType.REGULATION,
            title="Reglamento (UE) 2016/679 del Parlamento Europeo y del Consejo, de 27 de abril de 2016, relativo a la protección de las personas físicas en lo que respecta al tratamiento de datos personales y a la libre circulación de estos datos (RGPD)",
            official_id="CELEX:32016R0679",
            official_url="https://eur-lex.europa.eu/eli/reg/2016/679/oj",
            language="es",
            version="1.0",
            publication_date="2016-05-04",
            entry_into_force_date="2016-05-24",
            application_date="2018-05-25",
            status=InstrumentStatus.IN_FORCE,
            authority_level="binding",
            source_verification="official",
            reproduction_license="EU Public Domain",
        ),
        Instrument(
            id="LOPDGDD-3-2018",
            jurisdiction_id="ES",
            type=InstrumentType.LAW,
            title="Ley Orgánica 3/2018, de 5 de diciembre, de Protección de Datos Personales y garantía de los derechos digitales (LOPDGDD)",
            official_id="BOE-A-2018-16673",
            official_url="https://www.boe.es/eli/es/lo/2018/12/05/3/con",
            language="es",
            version="1.0",
            publication_date="2018-12-06",
            entry_into_force_date="2018-12-07",
            application_date="2018-12-07",
            status=InstrumentStatus.IN_FORCE,
            authority_level="binding",
            source_verification="official",
            reproduction_license="CC-BY-4.0 (BOE)",
        ),
    ]

    for inst in instruments:
        existing = service.get_instrument(inst.id)
        if not existing:
            service.create_instrument(inst)

    return instruments


# =============================================================================
# INSTRUMENTOS - Otros marcos (CRA, NIS2, etc.)
# =============================================================================

def load_other_instruments(service: CatalogService) -> List[Instrument]:
    """Carga otros instrumentos relevantes para el análisis."""
    instruments = [
        Instrument(
            id="REG-2024-2847",
            jurisdiction_id="EU",
            type=InstrumentType.REGULATION,
            title="Reglamento (UE) 2024/2847 del Parlamento Europeo y del Consejo, de 23 de octubre de 2024, sobre requisitos de ciberresiliencia (CRA)",
            official_id="CELEX:32024R2847",
            official_url="https://eur-lex.europa.eu/eli/reg/2024/2847/oj",
            language="es",
            version="1.0",
            publication_date="2024-11-20",
            entry_into_force_date="2024-12-10",
            application_date="2027-12-11",
            status=InstrumentStatus.IN_FORCE,
            authority_level="binding",
            source_verification="official",
            reproduction_license="EU Public Domain",
        ),
        Instrument(
            id="DIR-2022-2555",
            jurisdiction_id="EU",
            type=InstrumentType.DIRECTIVE,
            title="Directiva (UE) 2022/2555 del Parlamento Europeo y del Consejo, de 14 de diciembre de 2022, relativa a medidas para un nivel común elevado de ciberseguridad en la Unión (NIS2)",
            official_id="CELEX:32022L2555",
            official_url="https://eur-lex.europa.eu/eli/dir/2022/2555/oj",
            language="es",
            version="1.0",
            publication_date="2022-12-27",
            entry_into_force_date="2023-01-16",
            application_date="2024-10-18",  # Fecha límite de transposición
            status=InstrumentStatus.IN_FORCE,
            authority_level="binding",
            source_verification="official",
            reproduction_license="EU Public Domain",
        ),
    ]

    for inst in instruments:
        existing = service.get_instrument(inst.id)
        if not existing:
            service.create_instrument(inst)

    return instruments


# =============================================================================
# REQUISITOS - ENS (muestra)
# =============================================================================

def load_ens_requirements(service: CatalogService) -> List[Requirement]:
    """Carga requisitos del ENS (muestra de medidas clave)."""
    requirements = [
        # ORGANIZACIÓN
        Requirement(
            id=f"{ID_PREFIX_REQUIREMENT}-{generate_id('').split('-')[1]}",
            instrument_id="RD-311-2022",
            instrument_version="1.0",
            article="Art. 7",
            annex="Anexo I",
            section="org.1",
            official_text="La organización definirá y documentará una política de seguridad de la información...",
            operative_paraphrase="Definir y documentar política de seguridad de la información aprobada por la dirección",
            obligated_subject="Responsable del sistema",
            subject_role="OWNER",
            criticality="ALTA",
            required_evidence="Documento de política de seguridad firmado por dirección",
            associated_controls=["POL-001", "POL-002"],
            implementation_status="SUPPORTED",
        ),
        Requirement(
            id=f"{ID_PREFIX_REQUIREMENT}-{generate_id('').split('-')[1]}",
            instrument_id="RD-311-2022",
            instrument_version="1.0",
            article="Art. 8",
            annex="Anexo I",
            section="org.2",
            official_text="La organización identificará los activos de información y les asignará un responsable...",
            operative_paraphrase="Inventariar activos de información y asignar responsables",
            obligated_subject="Responsable del sistema",
            subject_role="OWNER",
            criticality="ALTA",
            required_evidence="Inventario de activos con responsables asignados",
            associated_controls=["AST-001"],
            implementation_status="SUPPORTED",
        ),
        # PERSONAL
        Requirement(
            id=f"{ID_PREFIX_REQUIREMENT}-{generate_id('').split('-')[1]}",
            instrument_id="RD-311-2022",
            instrument_version="1.0",
            article="Art. 12",
            annex="Anexo I",
            section="per.1",
            official_text="La organización garantizará que todo el personal... recibe formación en seguridad...",
            operative_paraphrase="Formar a todo el personal en seguridad de la información",
            obligated_subject="Responsable del sistema",
            subject_role="OWNER",
            criticality="MEDIA",
            required_evidence="Registros de formación y concienciación",
            associated_controls=["HR-001"],
            implementation_status="SUPPORTED",
        ),
        # PROTECCIÓN DE LA INFORMACIÓN
        Requirement(
            id=f"{ID_PREFIX_REQUIREMENT}-{generate_id('').split('-')[1]}",
            instrument_id="RD-311-2022",
            instrument_version="1.0",
            article="Art. 15",
            annex="Anexo I",
            section="mp.info.1",
            official_text="La organización clasificará la información según su sensibilidad...",
            operative_paraphrase="Clasificar la información según sensibilidad y criticidad",
            obligated_subject="Responsable del sistema",
            subject_role="OWNER",
            criticality="ALTA",
            required_evidence="Esquema de clasificación y ejemplos de aplicación",
            associated_controls=["CLS-001"],
            implementation_status="SUPPORTED",
        ),
        Requirement(
            id=f"{ID_PREFIX_REQUIREMENT}-{generate_id('').split('-')[1]}",
            instrument_id="RD-311-2022",
            instrument_version="1.0",
            article="Art. 16",
            annex="Anexo I",
            section="mp.com.1",
            official_text="La organización protegerá las comunicaciones mediante cifrado...",
            operative_paraphrase="Cifrar comunicaciones que transmitan información sensible",
            obligated_subject="Responsable del sistema",
            subject_role="OWNER",
            criticality="CRITICA",
            required_evidence="Configuración TLS/cifrado en sistemas y evidencias de pruebas",
            associated_controls=["CRY-001", "NET-001"],
            implementation_status="SUPPORTED",
        ),
        # GESTIÓN DE ACCESOS
        Requirement(
            id=f"{ID_PREFIX_REQUIREMENT}-{generate_id('').split('-')[1]}",
            instrument_id="RD-311-2022",
            instrument_version="1.0",
            article="Art. 18",
            annex="Anexo I",
            section="mp.acc.1",
            official_text="La organización controlará el acceso a los sistemas de información...",
            operative_paraphrase="Implementar control de acceso basado en principio de menor privilegio",
            obligated_subject="Responsable del sistema",
            subject_role="OWNER",
            criticality="CRITICA",
            required_evidence="Matriz de accesos, revisiones periódicas, MFA en accesos críticos",
            associated_controls=["IAM-001", "IAM-002"],
            implementation_status="SUPPORTED",
        ),
        # CONTINUIDAD
        Requirement(
            id=f"{ID_PREFIX_REQUIREMENT}-{generate_id('').split('-')[1]}",
            instrument_id="RD-311-2022",
            instrument_version="1.0",
            article="Art. 22",
            annex="Anexo I",
            section="mp.con.1",
            official_text="La organización definirá y mantendrá planes de continuidad...",
            operative_paraphrase="Definir y probar planes de continuidad y recuperación ante desastres",
            obligated_subject="Responsable del sistema",
            subject_role="OWNER",
            criticality="ALTA",
            required_evidence="Planes de continuidad, resultados de pruebas (DR test)",
            associated_controls=["BCP-001", "BCP-002"],
            implementation_status="PARTIAL",
        ),
    ]

    for req in requirements:
        existing = service.get_requirement(req.id)
        if not existing:
            service.create_requirement(req)

    return requirements


# =============================================================================
# REQUISITOS - Reglamento de IA de la UE (muestra)
# =============================================================================

def load_ai_act_requirements(service: CatalogService) -> List[Requirement]:
    """Carga requisitos del Reglamento de IA de la UE (muestra para sistemas de IA de alto riesgo)."""
    requirements = [
        # ART. 9 - Sistema de gestión de riesgos
        Requirement(
            id=f"{ID_PREFIX_REQUIREMENT}-{generate_id('').split('-')[1]}",
            instrument_id="REG-2024-1689",
            instrument_version="1.0",
            article="Art. 9",
            annex=None,
            section="1",
            official_text="Se establecerá, aplicará, documentará y mantendrá un sistema de gestión de riesgos...",
            operative_paraphrase="Implementar sistema de gestión de riesgos para IA de alto riesgo a lo largo de su ciclo de vida",
            obligated_subject="Proveedor de sistema de IA de alto riesgo",
            subject_role="PROVIDER",
            criticality="CRITICA",
            required_evidence="Documentación del sistema de gestión de riesgos, análisis de riesgos actualizado",
            associated_controls=["AI-RISK-001"],
            implementation_status="PARTIAL",
            requires_human_review=True,
        ),
        # ART. 10 - Gobernanza de datos
        Requirement(
            id=f"{ID_PREFIX_REQUIREMENT}-{generate_id('').split('-')[1]}",
            instrument_id="REG-2024-1689",
            instrument_version="1.0",
            article="Art. 10",
            annex=None,
            section="1",
            official_text="Los conjuntos de datos de entrenamiento, validación y prueba se someterán a prácticas de gobernanza de datos...",
            operative_paraphrase="Aplicar gobernanza de datos en conjuntos de entrenamiento, validación y prueba",
            obligated_subject="Proveedor de sistema de IA de alto riesgo",
            subject_role="PROVIDER",
            criticality="CRITICA",
            required_evidence="Documentación de calidad de datos, análisis de sesgos, procedimientos de gobernanza",
            associated_controls=["AI-DATA-001"],
            implementation_status="PARTIAL",
            requires_human_review=True,
        ),
        # ART. 11 - Documentación técnica
        Requirement(
            id=f"{ID_PREFIX_REQUIREMENT}-{generate_id('').split('-')[1]}",
            instrument_id="REG-2024-1689",
            instrument_version="1.0",
            article="Art. 11",
            annex=None,
            section="1",
            official_text="Se elaborará la documentación técnica del sistema de IA de alto riesgo...",
            operative_paraphrase="Elaborar y mantener documentación técnica conforme al Anexo IV",
            obligated_subject="Proveedor de sistema de IA de alto riesgo",
            subject_role="PROVIDER",
            criticality="ALTA",
            required_evidence="Documentación técnica completa (Anexo IV)",
            associated_controls=["AI-DOC-001"],
            implementation_status="SUPPORTED",
        ),
        # ART. 12 - Registro de acontecimientos
        Requirement(
            id=f"{ID_PREFIX_REQUIREMENT}-{generate_id('').split('-')[1]}",
            instrument_id="REG-2024-1689",
            instrument_version="1.0",
            article="Art. 12",
            annex=None,
            section="1",
            official_text="Los sistemas de IA de alto riesgo permitirán el registro automático de acontecimientos...",
            operative_paraphrase="Implementar registro automático de eventos (logs) para trazabilidad",
            obligated_subject="Proveedor de sistema de IA de alto riesgo",
            subject_role="PROVIDER",
            criticality="ALTA",
            required_evidence="Sistema de logging implementado, muestras de logs, política de retención",
            associated_controls=["AI-LOG-001"],
            implementation_status="SUPPORTED",
        ),
        # ART. 13 - Transparencia
        Requirement(
            id=f"{ID_PREFIX_REQUIREMENT}-{generate_id('').split('-')[1]}",
            instrument_id="REG-2024-1689",
            instrument_version="1.0",
            article="Art. 13",
            annex=None,
            section="1",
            official_text="Los sistemas de IA de alto riesgo se diseñarán y desarrollarán de forma que su funcionamiento sea suficientemente transparente...",
            operative_paraphrase="Garantizar transparencia: proporcionar instrucciones de uso y información al usuario",
            obligated_subject="Proveedor de sistema de IA de alto riesgo",
            subject_role="PROVIDER",
            criticality="ALTA",
            required_evidence="Instrucciones de uso, información al usuario, métricas de rendimiento",
            associated_controls=["AI-TRANS-001"],
            implementation_status="SUPPORTED",
        ),
        # ART. 14 - Supervisión humana
        Requirement(
            id=f"{ID_PREFIX_REQUIREMENT}-{generate_id('').split('-')[1]}",
            instrument_id="REG-2024-1689",
            instrument_version="1.0",
            article="Art. 14",
            annex=None,
            section="1",
            official_text="Los sistemas de IA de alto riesgo se diseñarán y desarrollarán de forma que puedan ser supervisados eficazmente por personas físicas...",
            operative_paraphrase="Diseñar para supervisión humana efectiva (human-in-the-loop / human-on-the-loop)",
            obligated_subject="Proveedor de sistema de IA de alto riesgo",
            subject_role="PROVIDER",
            criticality="CRITICA",
            required_evidence="Diseño de interfaz de supervisión, procedimientos de escalado, formación de supervisores",
            associated_controls=["AI-HOV-001"],
            implementation_status="PARTIAL",
            requires_human_review=True,
        ),
        # ART. 15 - Exactitud, solidez y ciberseguridad
        Requirement(
            id=f"{ID_PREFIX_REQUIREMENT}-{generate_id('').split('-')[1]}",
            instrument_id="REG-2024-1689",
            instrument_version="1.0",
            article="Art. 15",
            annex=None,
            section="1",
            official_text="Los sistemas de IA de alto riesgo se diseñarán y desarrollarán de forma que alcancen un nivel adecuado de precisión, robustez y ciberseguridad...",
            operative_paraphrase="Garantizar precisión, robustez y ciberseguridad del sistema de IA",
            obligated_subject="Proveedor de sistema de IA de alto riesgo",
            subject_role="PROVIDER",
            criticality="CRITICA",
            required_evidence="Métricas de precisión, pruebas de robustez, evaluación de ciberseguridad",
            associated_controls=["AI-ROB-001", "AI-SEC-001"],
            implementation_status="PARTIAL",
            requires_specialist=True,
        ),
    ]

    for req in requirements:
        existing = service.get_requirement(req.id)
        if not existing:
            service.create_requirement(req)

    return requirements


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


# =============================================================================
# CARGADOR PRINCIPAL
# =============================================================================

def load_initial_catalog(service: CatalogService) -> Dict[str, Any]:
    """Carga el catálogo inicial completo para España/UE."""
    results = {
        "jurisdictions": 0,
        "instruments": 0,
        "requirements": 0,
        "applicability_rules": 0,
    }

    # Jurisdicciones
    j = load_jurisdictions(service)
    results["jurisdictions"] = len(j)

    # Instrumentos
    inst = []
    inst.extend(load_ens_instruments(service))
    inst.extend(load_ai_act_instruments(service))
    inst.extend(load_data_protection_instruments(service))
    inst.extend(load_other_instruments(service))
    results["instruments"] = len(inst)

    # Requisitos
    req = []
    req.extend(load_ens_requirements(service))
    req.extend(load_ai_act_requirements(service))
    req.extend(load_rgpd_requirements(service))
    results["requirements"] = len(req)

    # Reglas de aplicabilidad
    r = load_applicability_rules(service)
    results["applicability_rules"] = len(r)

    return results


import json