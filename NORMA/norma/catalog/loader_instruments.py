# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Cargadores de jurisdicciones e instrumentos del catalogo inicial."""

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

