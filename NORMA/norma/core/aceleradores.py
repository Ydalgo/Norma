# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Detección y wrappers opcionales para aceleradores Python/pip (F5.5).

El núcleo de NORMA permanece 100 % stdlib y offline. Si el usuario instala
extras (`pip install norma[fast,ast,security,dev]`), estos helpers los
aprovechan automáticamente con fallback determinista a la biblioteca estándar.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
from typing import Any

from .output import build_result

MODULOS_OPCIONALES: dict[str, str] = {
    "orjson": "fast",
    "pathspec": "fast",
    "tree_sitter": "ast",
    "xdist": "dev",
}

BINARIOS_OPCIONALES: dict[str, str] = {
    "ruff": "dev",
    "uv": "fast",
    "pip-audit": "security",
}


def _tiene_modulo(nombre: str) -> bool:
    return importlib.util.find_spec(nombre) is not None


def _cargar_orjson():
    if not _tiene_modulo("orjson"):
        return None
    try:
        import orjson  # type: ignore[import-not-found]
        return orjson
    except ImportError:
        return None


def cargar_json_rapido(contenido: str | bytes) -> Any:
    """Decodifica JSON usando `orjson` si está instalado, si no `json` stdlib."""
    orjson_mod = _cargar_orjson()
    if orjson_mod is not None:
        return orjson_mod.loads(contenido)
    return json.loads(contenido)


def serializar_json_rapido(datos: Any, *, indent: bool = False) -> str:
    """Serializa JSON usando `orjson` si está instalado, si no `json` stdlib."""
    orjson_mod = _cargar_orjson()
    if orjson_mod is not None and not indent:
        return orjson_mod.dumps(datos).decode("utf-8")
    return json.dumps(datos, ensure_ascii=False, indent=2 if indent else None)


def disponibilidad_aceleradores() -> dict[str, Any]:
    """Informa qué extras opcionales están disponibles sin requerir red."""
    modulos = {
        nombre: {"extra": extra, "disponible": _tiene_modulo(nombre)}
        for nombre, extra in MODULOS_OPCIONALES.items()
    }
    binarios = {
        nombre: {"extra": extra, "disponible": shutil.which(nombre) is not None}
        for nombre, extra in BINARIOS_OPCIONALES.items()
    }
    total = len(modulos) + len(binarios)
    activos = sum(1 for v in (*modulos.values(), *binarios.values()) if v["disponible"])
    return {
        "modulos": modulos,
        "binarios": binarios,
        "activos": activos,
        "total": total,
        "nucleo_stdlib_ok": True,
    }


def informe_aceleradores() -> dict[str, Any]:
    """Devuelve el estado de aceleradores opcionales en esquema `norma/v1`."""
    datos = disponibilidad_aceleradores()
    return build_result(
        tipo="estado",
        estado="ok",
        resumen={"verificados": datos["total"], "superados": datos["activos"], "fallidos": 0, "advertencias": 0},
        incidencias=[],
        evidencia=datos,
    )
