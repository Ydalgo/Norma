# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Configuración `.norma/config.json` compartida: carga, guardado y nivel."""

import json
from pathlib import Path


def leer_config(root) -> dict:
    """Lee `.norma/config.json`; devuelve {} si falta, es inválido o no es un objeto."""
    ruta = Path(root) / ".norma" / "config.json"
    if not ruta.is_file():
        return {}
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return datos if isinstance(datos, dict) else {}


def guardar_config(root, datos: dict) -> Path:
    """Escribe `.norma/config.json` creando la capa si hace falta."""
    capa = Path(root) / ".norma"
    capa.mkdir(parents=True, exist_ok=True)
    ruta = capa / "config.json"
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    return ruta


def nivel_estructura(config: dict) -> str:
    """Nivel de estructura configurado (`basica` o `completa`; defecto completa)."""
    estructura = config.get("estructura") or {}
    nivel = estructura.get("nivel") if isinstance(estructura, dict) else None
    return nivel if nivel in ("basica", "completa") else "completa"
