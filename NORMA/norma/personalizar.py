# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Personalizador de capas por proyecto para DevTools."""

from __future__ import annotations

from pathlib import Path

from .core.config import guardar_config, leer_config
from .core.output import build_result

TIPO = "personalizacion"


def personalizar(proyecto: str, repo: str = ".", config: dict | None = None) -> dict:
    root = Path(repo).resolve()

    def _error(identificador: str, referencia: str, detalle: str) -> dict:
        return build_result(
            tipo=TIPO,
            estado="error",
            resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
            incidencias=[
                {
                    "identificador": identificador,
                    "tipo": TIPO,
                    "severidad": "error",
                    "referencia": referencia,
                    "detalle": detalle,
                }
            ],
            evidencia="personalizacion",
        )

    if not root.is_dir():
        return _error("PER-001", str(root), "repositorio no encontrado")
    if not str(proyecto).strip():
        return _error("PER-002", "proyecto", "nombre de proyecto vacio")
    if config is not None and not isinstance(config, dict):
        return _error("PER-003", "config", "la configuracion debe ser un objeto JSON")

    existentes = leer_config(root)

    datos = dict(existentes)
    datos["proyecto"] = proyecto
    datos["glosario"] = (config or {}).get("glosario") or existentes.get("glosario") or {}
    datos["estructuras"] = (config or {}).get("estructuras") or existentes.get("estructuras") or []
    datos["criterios"] = (config or {}).get("criterios") or existentes.get("criterios") or []

    guardar_config(root, datos)

    return build_result(
        tipo=TIPO,
        estado="ok",
        resumen={"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0},
        incidencias=[],
        evidencia=".norma/config.json",
    )
