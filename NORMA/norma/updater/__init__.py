# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Actualizador regulatorio para NORMA: actualización segura desde fuentes oficiales."""

from .models import (
    UpdateSource,
    SourceType,
    UpdateCheckResult,
    UpdatePackage,
    ChangeType,
    ChangeSeverity,
    InstrumentChange,
    RequirementChange,
)
from .connectors import (
    BaseConnector,
    BOEConnector,
    EURLEXConnector,
    CCNCERTConnector,
    AEPDConnector,
    ConnectorRegistry,
)
from .diff import (
    diff_instruments,
    diff_requirements,
    classify_changes,
    generate_change_summary,
)
from .service import UpdaterService
from .scheduler import UpdateScheduler

__all__ = [
    # Modelos
    "UpdateSource",
    "SourceType",
    "UpdateCheckResult",
    "UpdatePackage",
    "ChangeType",
    "ChangeSeverity",
    "InstrumentChange",
    "RequirementChange",
    # Conectores
    "BaseConnector",
    "BOEConnector",
    "EURLEXConnector",
    "CCNCERTConnector",
    "AEPDConnector",
    "ConnectorRegistry",
    # Diff
    "diff_instruments",
    "diff_requirements",
    "classify_changes",
    "generate_change_summary",
    # Servicio
    "UpdaterService",
    # Programador
    "UpdateScheduler",
]