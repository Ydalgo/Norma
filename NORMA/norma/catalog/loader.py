# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Cargador del catálogo inicial para los marcos normativos de España/UE."""

from __future__ import annotations

from typing import Any, Dict

from .loader_ens_ai import load_ai_act_requirements, load_ens_requirements
from .loader_instruments import (
    load_ai_act_instruments,
    load_data_protection_instruments,
    load_ens_instruments,
    load_jurisdictions,
    load_other_instruments,
)
from .loader_rgpd_rules import load_applicability_rules, load_rgpd_requirements
from .service import CatalogService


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


__all__ = [
    "load_jurisdictions",
    "load_ens_instruments",
    "load_ai_act_instruments",
    "load_data_protection_instruments",
    "load_other_instruments",
    "load_ens_requirements",
    "load_ai_act_requirements",
    "load_rgpd_requirements",
    "load_applicability_rules",
    "load_initial_catalog",
]
