# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Personalizador de capas por proyecto para DevTools."""

import json
from pathlib import Path

from .core.output import build_result

TIPO = "personalizacion"


def personalizar(proyecto: str, repo: str = ".", config: dict = None) -> dict:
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

    capa = root / ".norma"
    capa.mkdir(parents=True, exist_ok=True)

    config_path = capa / "config.json"
    existentes = {}
    if config_path.is_file():
        try:
            previos = json.loads(config_path.read_text(encoding="utf-8"))
            if isinstance(previos, dict):
                existentes = previos
        except (json.JSONDecodeError, OSError):
            existentes = {}

    datos = dict(existentes)
    datos["proyecto"] = proyecto
    datos["glosario"] = (config or {}).get("glosario") or existentes.get("glosario") or {}
    datos["estructuras"] = (config or {}).get("estructuras") or existentes.get("estructuras") or []
    datos["criterios"] = (config or {}).get("criterios") or existentes.get("criterios") or []
    config_path.write_text(
        json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    return build_result(
        tipo=TIPO,
        estado="ok",
        resumen={"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0},
        incidencias=[],
        evidencia=str(config_path),
    )
