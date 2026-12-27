# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Separación auditable de advertencias aceptadas en arquitectura.

No desactiva controles ni oculta errores:
- Los `error` nunca pueden ser aceptados.
- `ARQ-004` congelada en baseline y `ARQ-002` sobre archivos ya en baseline se
  separan como deuda aceptada para ahorrar contexto en modo `vibecoding`.
- `config.json` -> `arquitectura.aceptadas` permite declarar explícitamente
  `{regla, referencia, motivo}` (por ejemplo `ARQ-005`/`ARQ-012`/`ARQ-013`).
- El recuento exacto queda siempre en `evidencia.aceptadas_baseline`.
"""

from __future__ import annotations

from typing import Any


def _coincide_declarada(inc: dict[str, Any], declaradas: list[dict[str, Any]]) -> bool:
    regla = str(inc.get("identificador") or "")
    ref = str(inc.get("referencia") or "")
    for item in declaradas:
        if not isinstance(item, dict):
            continue
        r_decl = str(item.get("regla") or "").strip()
        ref_decl = str(item.get("referencia") or "").strip()
        if not r_decl or r_decl != regla:
            continue
        if not ref_decl or ref == ref_decl or ref.startswith(ref_decl + ":"):
            return True
    return False


def es_advertencia_aceptada(
    inc: dict[str, Any],
    baseline_map: dict[str, Any],
    declaradas: list[dict[str, Any]],
) -> bool:
    """Devuelve True solo si es advertencia ya congelada en baseline o aceptada con motivo."""
    if str(inc.get("severidad") or "").lower() != "advertencia":
        return False
    ident = str(inc.get("identificador") or "")
    ref = str(inc.get("referencia") or "")
    detalle = str(inc.get("detalle") or "")
    if ident == "ARQ-004" and "congelada en baseline" in detalle:
        return True
    if ident == "ARQ-002" and ref in baseline_map:
        return True
    return _coincide_declarada(inc, declaradas)


def separar_aceptadas(
    incidencias: list[dict[str, Any]],
    baseline_map: dict[str, Any],
    cfg: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Devuelve `(activas, aceptadas)` preservando todos los errores en `activas`."""
    declaradas = cfg.get("aceptadas")
    lista_decl = declaradas if isinstance(declaradas, list) else []
    activas: list[dict[str, Any]] = []
    aceptadas: list[dict[str, Any]] = []
    for inc in incidencias:
        if es_advertencia_aceptada(inc, baseline_map, lista_decl):
            aceptadas.append(inc)
        else:
            activas.append(inc)
    return activas, aceptadas
