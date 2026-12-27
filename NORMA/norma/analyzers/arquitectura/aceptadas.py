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


def detectar_crecimientos_baseline(
    baseline_map: dict[str, Any],
    conteo: dict[str, int],
    funcs_largas: dict[str, dict[str, int]],
    max_archivo: int,
) -> list[str]:
    """Devuelve la lista de archivos o funciones que crecieron sobre la baseline."""
    crecimientos: list[str] = []
    for rel, info in sorted(baseline_map.items()):
        antes = int(info.get("lineas") or 0)
        ahora = conteo.get(rel, 0)
        if antes > max_archivo and ahora > antes:
            crecimientos.append(f"{rel} ({antes} -> {ahora})")
        actual_fns = funcs_largas.get(rel, {})
        for fname, flin_antes in sorted((info.get("funciones") or {}).items()):
            flin_ahora = actual_fns.get(fname, 0)
            if flin_ahora > int(flin_antes):
                crecimientos.append(f"{rel}:{fname} ({flin_antes} -> {flin_ahora})")
    return crecimientos


def _limitar_funciones_archivo(
    info: dict[str, Any],
    actual_fns: dict[str, int],
    hay_funciones_en_base: bool,
    max_fn: int,
) -> dict[str, int]:
    base_fns = info.get("funciones") or {}
    if base_fns:
        return {
            fn: min(actual_fns[fn], int(base_fns[fn]))
            for fn in sorted(base_fns)
            if fn in actual_fns and actual_fns[fn] > max_fn
        }
    return dict(actual_fns) if not hay_funciones_en_base else {}


def encoger_baseline(
    baseline_map: dict[str, Any],
    conteo: dict[str, int],
    funcs_largas: dict[str, dict[str, int]],
    max_archivo: int,
    max_fn: int,
) -> dict[str, dict[str, Any]]:
    """Encoge entradas existentes sin permitir añadir deuda nueva."""
    encogidos: dict[str, dict[str, Any]] = {}
    hay_funciones = any(bool(info.get("funciones")) for info in baseline_map.values())
    for rel, n in sorted(conteo.items()):
        info = baseline_map.get(rel)
        actual_fns = funcs_largas.get(rel, {})
        if info is None:
            if not hay_funciones and actual_fns:
                encogidos[rel] = {"lineas": n, "funciones": dict(actual_fns)}
            continue
        lineas_lim = min(n, int(info.get("lineas") or n))
        fns_lim = _limitar_funciones_archivo(info, actual_fns, hay_funciones, max_fn)
        if lineas_lim > max_archivo or fns_lim:
            item: dict[str, Any] = {"lineas": lineas_lim}
            if fns_lim:
                item["funciones"] = fns_lim
            encogidos[rel] = item
    return encogidos
