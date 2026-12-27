# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Helpers de ordenación por severidad, `run_id` y recorte preciso de `norma/v1`.

Principio rector (F5.1): *preciso y conciso, nunca conciso e impreciso*.
- Un error jamás puede quedar oculto tras advertencias.
- En `--detalle minimo` con `ok=true` (`fallidos == 0`) se omiten advertencias
  individuales (`incidencias: []`); su recuento permanece en `resumen.advertencias`.
- En `--detalle minimo` con `ok=false` (`fallidos > 0`) solo se emiten errores;
  si exceden el tope, se informa `errores_omitidos` junto a `run_id`.
- En comandos de consulta se preservan los campos mínimos accionables.
"""

from __future__ import annotations

from typing import Any

_PRIORIDAD_SEVERIDAD: dict[str, int] = {
    "error": 0,
    "critica": 0,
    "alta": 0,
    "advertencia": 1,
    "warning": 1,
    "info": 2,
}

_CLAVES_MINIMAS_POR_TIPO: dict[str, tuple[str, ...]] = {
    "preflight": (
        "normas_relevantes",
        "fast_path",
        "flujo",
        "nivel_sugerido",
        "reglas_aplicables",
        "tarea",
    ),
    "contexto": (
        "proyecto",
        "tecnologias",
        "normas_relevantes",
        "nivel_sugerido",
    ),
    "cambios": (
        "rama",
        "total_cambios",
        "modificados",
        "anadidos",
        "eliminados",
    ),
    "estado": (
        "rama",
        "limpio",
        "cambios_pendientes",
    ),
    "doctor": (
        "checks",
        "herramientas",
    ),
    "resultados": (
        "run_id",
        "runs",
        "total",
        "incidencias",
        "cadena_valida",
    ),
}

TOPE_ERRORES_MINIMO = 20


def prioridad_incidencia(inc: dict[str, Any]) -> int:
    """Devuelve la prioridad numérica (0=error, 1=advertencia, 2=info, 3=otra)."""
    sev = str(inc.get("severidad") or "").strip().lower()
    return _PRIORIDAD_SEVERIDAD.get(sev, 3)


def ordenar_por_severidad(incidencias: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ordena incidencias de mayor a menor severidad preservando orden relativo."""
    return sorted(incidencias, key=prioridad_incidencia)


def inyectar_run_id(resultado: dict[str, Any], run_id: str | None) -> dict[str, Any]:
    """Devuelve una copia del resultado con `run_id` en `evidencia` (si procede)."""
    if not run_id:
        return resultado
    ev = resultado.get("evidencia")
    nuevo = dict(resultado)
    if isinstance(ev, dict):
        nueva_ev = dict(ev)
        nueva_ev["run_id"] = run_id
        nuevo["evidencia"] = nueva_ev
    else:
        nuevo["evidencia"] = {"run_id": run_id}
    return nuevo


def _extraer_evidencia_minima(tipo: str | None, ev_orig: Any) -> dict[str, Any]:
    """Extrae `run_id` y, para tipos de consulta, las claves accionables mínimas."""
    ev_min: dict[str, Any] = {}
    if not isinstance(ev_orig, dict):
        return ev_min
    rid = ev_orig.get("run_id")
    if not rid and isinstance(ev_orig.get("evidencia_original"), dict):
        rid = ev_orig["evidencia_original"].get("run_id")
    if rid:
        ev_min["run_id"] = rid
    claves = _CLAVES_MINIMAS_POR_TIPO.get(str(tipo or ""), ())
    for clave in claves:
        if clave in ev_orig:
            ev_min[clave] = ev_orig[clave]
    return ev_min


def aplicar_detalle_minimo(
    resultado: dict[str, Any],
    *,
    schema: str,
    schema_version: int,
    tope_errores: int = TOPE_ERRORES_MINIMO,
) -> dict[str, Any]:
    """Construye la vista `--detalle minimo`: precisa primero, concisa después."""
    resumen = resultado.get("resumen") or {}
    fallidos = int(resumen.get("fallidos", 0) or 0)
    estado = resultado.get("estado")
    inc_orig = ordenar_por_severidad(list(resultado.get("incidencias") or []))
    ev_min = _extraer_evidencia_minima(resultado.get("tipo"), resultado.get("evidencia"))

    if fallidos == 0 and estado != "error":
        inc_salida: list[dict[str, Any]] = []
    else:
        solo_errores = [i for i in inc_orig if prioridad_incidencia(i) == 0]
        base = solo_errores if solo_errores else inc_orig
        if len(base) > tope_errores:
            inc_salida = base[:tope_errores]
            ev_min["errores_omitidos"] = len(base) - tope_errores
        else:
            inc_salida = base

    return {
        "schema": resultado.get("schema", schema),
        "ok": resultado.get("ok"),
        "version": resultado.get("version", schema_version),
        "tipo": resultado.get("tipo"),
        "estado": estado,
        "resumen": resumen,
        "incidencias": inc_salida,
        "evidencia": ev_min,
    }


def build_error(
    tipo: str,
    identificador: str,
    referencia: str,
    detalle: str,
    *,
    evidencia: Any = None,
) -> dict[str, Any]:
    """Construye un sobre `norma/v1` de error con una unica incidencia (fuente unica)."""
    from ..dependencias import SCHEMA, SCHEMA_VERSION

    return {
        "schema": SCHEMA,
        "ok": False,
        "version": SCHEMA_VERSION,
        "tipo": tipo,
        "estado": "error",
        "resumen": {"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
        "incidencias": [
            {
                "identificador": identificador,
                "tipo": tipo,
                "severidad": "error",
                "referencia": referencia,
                "detalle": detalle,
            }
        ],
        "evidencia": tipo if evidencia is None else evidencia,
    }


def build_resultado_escritura(
    tipo: str,
    prefijo_id: str,
    total_archivos: int,
    creados: list[str],
    omitidos: list[str],
    evidencia: dict[str, Any],
    *,
    offset_id: int = 1,
) -> dict[str, Any]:
    """Construye un sobre `norma/v1` tras escribir plantillas con avisos por omitidos."""
    from ..dependencias import SCHEMA, SCHEMA_VERSION

    return {
        "schema": SCHEMA,
        "ok": True,
        "version": SCHEMA_VERSION,
        "tipo": tipo,
        "estado": "ok",
        "resumen": {
            "verificados": total_archivos + 1,
            "superados": len(creados) + 1,
            "fallidos": 0,
            "advertencias": len(omitidos),
        },
        "incidencias": [
            {
                "identificador": f"{prefijo_id}-{i + offset_id:03d}",
                "tipo": tipo,
                "severidad": "advertencia",
                "referencia": nombre,
                "detalle": "ya existia y se ha conservado (usa --force para sobrescribir)",
            }
            for i, nombre in enumerate(omitidos)
        ],
        "evidencia": evidencia,
    }
