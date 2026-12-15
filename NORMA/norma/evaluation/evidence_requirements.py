# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Definición de requisitos de evidencia por criticidad.

Fase 3.2: Validación completa con evidencias.
"""

from __future__ import annotations
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional, Dict, Set


class CriticalityLevel(str, Enum):
    """Niveles de criticidad."""
    CRITICA = "CRITICA"
    ALTA = "ALTA"
    MEDIA = "MEDIA"
    BAJA = "BAJA"


class EvidenceType(str, Enum):
    """Tipos de evidencia según arquitectura 1.5."""
    DOCUMENTAL = "DOCUMENTAL"       # Documentos, políticas, procedimientos
    TECNICA = "TECNICA"             # Salidas técnicas, registros, configuraciones
    TESTIGO = "TESTIGO"             # Declaraciones de testigos
    PERICIAL = "PERICIAL"           # Análisis de expertos
    AUTOMATICA = "AUTOMATICA"       # Salida de herramientas automatizadas
    CAPTURA_PANTALLA = "CAPTURA_PANTALLA"
    REGISTRO_AUDITORIA = "REGISTRO_AUDITORIA"


@dataclass(frozen=True)
class EvidenceRequirement:
    """Requisito de evidencia para un nivel de criticidad."""
    tipo: EvidenceType
    minimo: int = 1           # Mínimo número de evidencias de este tipo
    obligatorio: bool = True  # Si es obligatorio para este nivel


# Mapeo de criticidad a requisitos de evidencia
EVIDENCE_REQUIREMENTS_BY_CRITICALITY: Dict[CriticalityLevel, List[EvidenceRequirement]] = {
    CriticalityLevel.CRITICA: [
        EvidenceRequirement(EvidenceType.AUTOMATICA, minimo=1, obligatorio=True),
        EvidenceRequirement(EvidenceType.TECNICA, minimo=1, obligatorio=True),
        EvidenceRequirement(EvidenceType.DOCUMENTAL, minimo=1, obligatorio=True),
        EvidenceRequirement(EvidenceType.PERICIAL, minimo=1, obligatorio=False),
    ],
    CriticalityLevel.ALTA: [
        EvidenceRequirement(EvidenceType.AUTOMATICA, minimo=1, obligatorio=True),
        EvidenceRequirement(EvidenceType.TECNICA, minimo=1, obligatorio=True),
        EvidenceRequirement(EvidenceType.DOCUMENTAL, minimo=1, obligatorio=True),
    ],
    CriticalityLevel.MEDIA: [
        EvidenceRequirement(EvidenceType.AUTOMATICA, minimo=1, obligatorio=True),
        EvidenceRequirement(EvidenceType.DOCUMENTAL, minimo=1, obligatorio=False),
    ],
    CriticalityLevel.BAJA: [
        EvidenceRequirement(EvidenceType.DOCUMENTAL, minimo=1, obligatorio=False),
    ],
}


def get_required_evidence_types(criticidad: str) -> List[EvidenceType]:
    """Obtiene los tipos de evidencia requeridos para una criticidad dada.

    Args:
        criticidad: Nivel de criticidad (CRITICA, ALTA, MEDIA, BAJA)

    Returns:
        Lista de tipos de evidencia requeridos (solo los obligatorios)
    """
    try:
        level = CriticalityLevel(criticidad.upper())
    except ValueError:
        level = CriticalityLevel.MEDIA

    requirements = EVIDENCE_REQUIREMENTS_BY_CRITICALITY.get(level, [])
    return [req.tipo for req in requirements if req.obligatorio]


def get_all_evidence_requirements(criticidad: str) -> List[EvidenceRequirement]:
    """Obtiene todos los requisitos de evidencia (incluyendo opcionales) para una criticidad.

    Args:
        criticidad: Nivel de criticidad

    Returns:
        Lista completa de requisitos de evidencia
    """
    try:
        level = CriticalityLevel(criticidad.upper())
    except ValueError:
        level = CriticalityLevel.MEDIA

    return EVIDENCE_REQUIREMENTS_BY_CRITICALITY.get(level, [])


def validate_evidence_completeness(
    criticidad: str,
    evidence_types: List[str]
) -> Tuple[bool, List[str]]:
    """Valida si las evidencias proporcionadas cumplen los requisitos mínimos.

    Args:
        criticidad: Nivel de criticidad del hallazgo/requisito
        evidence_types: Lista de tipos de evidencia disponibles

    Returns:
        Tupla (es_completo, lista_de_faltantes)
    """
    required = get_required_evidence_types(criticidad)
    provided = set(evidence_types)

    missing = [req.value for req in required if req.value not in provided]
    return len(missing) == 0, missing


def get_minimum_evidence_count(criticidad: str) -> int:
    """Obtiene el número mínimo total de evidencias requeridas.

    Args:
        criticidad: Nivel de criticidad

    Returns:
        Número mínimo de evidencias
    """
    try:
        level = CriticalityLevel(criticidad.upper())
    except ValueError:
        level = CriticalityLevel.MEDIA

    requirements = EVIDENCE_REQUIREMENTS_BY_CRITICALITY.get(level, [])
    return sum(req.minimo for req in requirements if req.obligatorio)


# Validaciones específicas por tipo de evidencia
VALIDATION_RULES: Dict[EvidenceType, Dict] = {
    EvidenceType.AUTOMATICA: {
        "requires_hash": True,
        "requires_command": True,
        "requires_output": True,
    },
    EvidenceType.TECNICA: {
        "requires_hash": True,
        "requires_reference": True,
    },
    EvidenceType.DOCUMENTAL: {
        "requires_hash": True,
        "requires_file": True,
    },
    EvidenceType.PERICIAL: {
        "requires_hash": True,
        "requires_expert": True,
        "requires_credentials": True,
    },
    EvidenceType.TESTIGO: {
        "requires_witness": True,
        "requires_statement": True,
    },
    EvidenceType.CAPTURA_PANTALLA: {
        "requires_hash": True,
        "requires_image": True,
    },
    EvidenceType.REGISTRO_AUDITORIA: {
        "requires_hash": True,
        "requires_log_entries": True,
    },
}


def validate_evidence_content(evidence_type: EvidenceType, evidence_data: dict) -> Tuple[bool, List[str]]:
    """Valida que una evidencia tenga el contenido mínimo requerido.

    Args:
        evidence_type: Tipo de evidencia
        evidence_data: Datos de la evidencia (diccionario con campos)

    Returns:
        Tupla (es_valida, lista_de_errores)
    """
    rules = VALIDATION_RULES.get(evidence_type, {})
    errors = []

    if rules.get("requires_hash") and not evidence_data.get("contenido_hash"):
        errors.append(f"{evidence_type.value}: falta contenido_hash")

    if rules.get("requires_command") and not evidence_data.get("ejecutado_por"):
        errors.append(f"{evidence_type.value}: falta ejecutado_por (comando)")

    if rules.get("requires_output") and not evidence_data.get("salida"):
        errors.append(f"{evidence_type.value}: falta salida")

    if rules.get("requires_reference") and not evidence_data.get("contenido_ref"):
        errors.append(f"{evidence_type.value}: falta contenido_ref")

    if rules.get("requires_file") and not evidence_data.get("contenido_ref"):
        errors.append(f"{evidence_type.value}: falta contenido_ref (archivo)")

    if rules.get("requires_expert") and not evidence_data.get("ejecutado_por"):
        errors.append(f"{evidence_type.value}: falta experto (ejecutado_por)")

    if rules.get("requires_credentials") and "credentials" not in evidence_data.get("parametros", {}):
        errors.append(f"{evidence_type.value}: falta credentials en parametros")

    if rules.get("requires_witness") and not evidence_data.get("ejecutado_por"):
        errors.append(f"{evidence_type.value}: falta testigo (ejecutado_por)")

    if rules.get("requires_statement") and not evidence_data.get("parametros", {}).get("statement"):
        errors.append(f"{evidence_type.value}: falta declaración en parametros")

    if rules.get("requires_image") and not evidence_data.get("contenido_ref"):
        errors.append(f"{evidence_type.value}: falta imagen de referencia")

    if rules.get("requires_log_entries") and not evidence_data.get("parametros", {}).get("entry_count"):
        errors.append(f"{evidence_type.value}: falta entry_count en parametros")

    return len(errors) == 0, errors


from typing import Tuple