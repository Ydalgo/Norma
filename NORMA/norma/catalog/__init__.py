# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Catálogo normativo de NORMA: jurisdicciones, instrumentos, requisitos y aplicabilidad."""

from .models import (
    Jurisdiction,
    Instrument,
    InstrumentType,
    InstrumentStatus,
    Requirement,
    ApplicabilityRule,
    ApplicabilityStatus,
    CatalogSnapshot,
)
from .service import CatalogService
from .loader import load_initial_catalog
from .applicability import ApplicabilityEngine, ProjectProfile

__all__ = [
    # Modelos
    "Jurisdiction",
    "Instrument",
    "InstrumentType",
    "InstrumentStatus",
    "Requirement",
    "ApplicabilityRule",
    "ApplicabilityStatus",
    "CatalogSnapshot",
    # Servicio
    "CatalogService",
    # Cargador
    "load_initial_catalog",
    # Motor
    "ApplicabilityEngine",
    "ProjectProfile",
]