# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Cargadores de requisitos ENS y AI Act del catalogo inicial."""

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

