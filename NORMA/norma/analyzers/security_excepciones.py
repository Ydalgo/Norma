# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Gestión auditable y ciclo de vida de excepciones de seguridad (`NOR-014` / `P1-3`)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from ..core.config import leer_config

# Controles criticos no excepcionables mediante configuracion ni por agente.
REGLAS_NO_EXCEPCIONABLES = frozenset({"secretos", "pem", "path_traversal", "clave_privada"})


def cargar_excepciones_cripto(root: Path) -> list[dict]:
    """Lista auditable de excepciones cripto con ciclo de vida (`NOR-014` / `P1-3`)."""
    seguridad = leer_config(root).get("seguridad") or {}
    raw = seguridad.get("excepciones_cripto") if isinstance(seguridad, dict) else None
    if not isinstance(raw, list):
        return []
    resultado: list[dict] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        regla = str(item.get("regla") or "").strip().lower()
        if regla in REGLAS_NO_EXCEPCIONABLES:
            continue
        ruta = str(item.get("ruta") or "").replace("\\", "/").lstrip("./")
        algoritmo = str(item.get("algoritmo") or "").strip().lower()
        motivo = str(item.get("motivo") or "").strip()
        if ruta and algoritmo and motivo:
            entrada = {"ruta": ruta, "algoritmo": algoritmo, "motivo": motivo}
            for campo in ("responsable", "aprobado_en", "caduca_en", "referencia"):
                val = item.get(campo)
                if isinstance(val, str) and val.strip():
                    entrada[campo] = val.strip()
            resultado.append(entrada)
    return resultado


def excepcion_vigente(exc: dict, hoy: date | None = None) -> tuple[bool, str]:
    """Comprueba si una excepción cripto sigue vigente según `caduca_en` (YYYY-MM-DD)."""
    caduca = exc.get("caduca_en")
    if not caduca:
        return True, "vigente_sin_caducidad"
    try:
        fecha_cad = date.fromisoformat(caduca)
    except ValueError:
        return False, "fecha_invalida"
    referencia = hoy if hoy is not None else date.today()
    if fecha_cad < referencia:
        return False, "caducada"
    return True, "vigente"


def excepcion_cripto_aplicable(
    rel: str,
    hallazgo: str,
    excepciones: list[dict],
    hoy: date | None = None,
) -> dict | None:
    """Devuelve la primera excepción vigente aplicable o `None`."""
    rel_norm = rel.replace("\\", "/").lstrip("./")
    hallazgo_bajo = hallazgo.lower()
    for exc in excepciones:
        if rel_norm == exc["ruta"] and exc["algoritmo"] in hallazgo_bajo:
            vigente, _ = excepcion_vigente(exc, hoy=hoy)
            if vigente:
                return exc
    return None
