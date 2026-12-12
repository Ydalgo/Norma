# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Módulo de informes para NORMA: generación de hoja de ruta, resúmenes operativos e informes ejecutivos."""

from .roadmap import RoadmapGenerator, RoadmapView, TaskView, OperationalSummary
from .summary import SummaryGenerator
from .executive import ExecutiveReportGenerator, ExecutiveReport
from .html import HTMLReportGenerator

__all__ = [
    # Hoja de ruta
    "RoadmapGenerator",
    "RoadmapView",
    "TaskView",
    # Resúmenes
    "OperationalSummary",
    "SummaryGenerator",
    # Ejecutivos
    "ExecutiveReportGenerator",
    "ExecutiveReport",
    # HTML
    "HTMLReportGenerator",
]