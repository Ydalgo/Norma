# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Paquete de auditoría de arquitectura modular y trinquete de deuda."""

from .auditor import auditar_arquitectura, generar_baseline
from .config import CONFIG_DEFECTO, RUTA_BASELINE_DEFECTO, cargar_config_arquitectura

__all__ = [
    "CONFIG_DEFECTO",
    "RUTA_BASELINE_DEFECTO",
    "auditar_arquitectura",
    "cargar_config_arquitectura",
    "generar_baseline",
]
