# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Motor determinista de flujos (DAG) para `norma ejecutar --flujo`.

Coordina ejecutores existentes en modo secuencial, paralelo (solo lectura) y
condicional mediante operadores cerrados, compartiendo `sesion_cache_archivos()`.
"""

from __future__ import annotations

import contextvars
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable

from ..analyzers.arquitectura.auditor import auditar_arquitectura
from ..analyzers.changes import analyze as analizar_cambios
from ..analyzers.documentation import auditar_documentacion
from ..analyzers.duplicacion import auditar_codigo
from ..analyzers.security import auditar_seguridad
from ..verificar import verificar
from .output import build_result
from .preflight import generar_preflight
from .walker import sesion_cache_archivos

FLUJOS_VALIDOS = ("rapido", "cambios", "entrega", "publicacion")

_EXT_DOCS = (".md", ".rst", ".txt", ".adoc")
_EXT_CODIGO = (".py", ".js", ".jsx", ".ts", ".tsx", ".rs", ".go", ".java", ".cs", ".php", ".c", ".cpp", ".sql", ".sh")

# Operadores deterministas cerrados (nunca eval ni expresiones arbitrarias).
OPERADORES_CONDICION = (
    "siempre",
    "todos_superados",
    "alguno_fallido",
    "existen_cambios",
    "hay_archivos_codigo",
    "hay_archivos_docs",
    "preflight_superado",
    "tiene_incidencias_error",
)


def _archivos_cambiados(resultados: dict[str, dict]) -> list[str]:
    res = resultados.get("cambios") or {}
    ev = res.get("evidencia") or {}
    rutas: list[str] = []
    if isinstance(ev, dict):
        for clave in ("archivos", "modificados", "nuevos", "staged"):
            val = ev.get(clave)
            if isinstance(val, list):
                for item in val:
                    if isinstance(item, str) and item not in rutas:
                        rutas.append(item)
                    elif isinstance(item, dict) and item.get("archivo"):
                        rutas.append(str(item["archivo"]))
    return rutas


def _paso_superado(res: dict | None) -> bool:
    if not isinstance(res, dict):
        return False
    return res.get("estado") != "error" and int((res.get("resumen") or {}).get("fallidos", 0) or 0) == 0


def evaluar_condicion(
    operador: str,
    depende_de: tuple[str, ...],
    resultados: dict[str, dict],
) -> bool:
    """Evalua un operador determinista permitido sobre resultados previos."""
    if operador not in OPERADORES_CONDICION:
        raise ValueError(f"operador de condicion no permitido: {operador!r}")
    if operador == "siempre":
        return True
    if operador == "todos_superados":
        return all(_paso_superado(resultados.get(d)) for d in depende_de)
    if operador == "alguno_fallido":
        return any(not _paso_superado(resultados.get(d)) for d in depende_de)
    if operador == "existen_cambios":
        return bool(_archivos_cambiados(resultados))
    if operador == "hay_archivos_codigo":
        return any(r.lower().endswith(_EXT_CODIGO) for r in _archivos_cambiados(resultados))
    if operador == "hay_archivos_docs":
        return any(r.lower().endswith(_EXT_DOCS) for r in _archivos_cambiados(resultados))
    if operador == "preflight_superado":
        return _paso_superado(resultados.get("preflight"))
    if operador == "tiene_incidencias_error":
        for res in resultados.values():
            if any(i.get("severidad") == "error" for i in (res.get("incidencias") or [])):
                return True
        return False
    return False


def _pasos_por_flujo(flujo: str) -> list[dict[str, Any]]:
    """Definicion declarativa de flujos (grupos secuenciales con ramas paralelas)."""
    if flujo == "rapido":
        return [
            {"id": "cambios", "depende_de": (), "cuando": "siempre", "grupo": "inicio"},
            {"id": "preflight", "depende_de": ("cambios",), "cuando": "siempre", "grupo": "plan"},
            {"id": "verificar", "depende_de": ("preflight",), "cuando": "preflight_superado", "grupo": "cierre"},
        ]
    if flujo == "cambios":
        return [
            {"id": "cambios", "depende_de": (), "cuando": "siempre", "grupo": "inicio"},
            {"id": "preflight", "depende_de": ("cambios",), "cuando": "siempre", "grupo": "plan"},
            {"id": "seguridad", "depende_de": ("preflight",), "cuando": "siempre", "grupo": "auditorias"},
            {"id": "codigo", "depende_de": ("preflight",), "cuando": "siempre", "grupo": "auditorias"},
            {"id": "verificar", "depende_de": ("seguridad", "codigo"), "cuando": "todos_superados", "grupo": "cierre"},
        ]
    # entrega y publicacion ejecutan bateria ampliada en paralelo
    pasos = [
        {"id": "cambios", "depende_de": (), "cuando": "siempre", "grupo": "inicio"},
        {"id": "seguridad", "depende_de": ("cambios",), "cuando": "siempre", "grupo": "auditorias"},
        {"id": "documentacion", "depende_de": ("cambios",), "cuando": "siempre", "grupo": "auditorias"},
        {"id": "codigo", "depende_de": ("cambios",), "cuando": "siempre", "grupo": "auditorias"},
    ]
    if flujo == "publicacion":
        pasos.append(
            {"id": "arquitectura", "depende_de": ("cambios",), "cuando": "siempre", "grupo": "auditorias"}
        )
    deps_cierre = ("seguridad", "documentacion", "codigo") + (("arquitectura",) if flujo == "publicacion" else ())
    pasos.append({"id": "verificar", "depende_de": deps_cierre, "cuando": "todos_superados", "grupo": "cierre"})
    return pasos


def _ejecutores(repo: str, resultados: dict[str, dict]) -> dict[str, Callable[[], dict]]:
    archivos = _archivos_cambiados(resultados)
    return {
        "cambios": lambda: analizar_cambios(repo),
        "preflight": lambda: generar_preflight(repo, archivos=archivos or None),
        "seguridad": lambda: auditar_seguridad(repo),
        "documentacion": lambda: auditar_documentacion(repo),
        "codigo": lambda: auditar_codigo(repo),
        "arquitectura": lambda: auditar_arquitectura(repo),
        "verificar": lambda: verificar(repo),
    }


def _agrupar_por_oleadas(pasos: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Conserva el orden declarativo agrupando pasos consecutivos del mismo grupo."""
    oleadas: list[list[dict[str, Any]]] = []
    for paso in pasos:
        if oleadas and oleadas[-1][0]["grupo"] == paso["grupo"]:
            oleadas[-1].append(paso)
        else:
            oleadas.append([paso])
    return oleadas


def ejecutar_flujo(repo: str = ".", flujo: str = "cambios") -> dict:
    """Ejecuta un flujo declarativo y devuelve un sobre `norma/v1` agregado."""
    if flujo not in FLUJOS_VALIDOS:
        return build_result(
            tipo="verificacion",
            estado="error",
            resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
            incidencias=[
                {
                    "identificador": "FLUJO-001",
                    "tipo": "verificacion",
                    "severidad": "error",
                    "referencia": flujo,
                    "detalle": f"flujo no valido; opciones: {', '.join(FLUJOS_VALIDOS)}",
                }
            ],
            evidencia={"flujo": flujo, "pasos": [], "omitidos": []},
        )

    root = Path(repo).resolve()
    if not root.is_dir():
        return build_result(
            tipo="verificacion",
            estado="error",
            resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
            incidencias=[
                {
                    "identificador": "FLUJO-000",
                    "tipo": "verificacion",
                    "severidad": "error",
                    "referencia": str(repo),
                    "detalle": "repositorio no encontrado",
                }
            ],
            evidencia={"flujo": flujo, "pasos": [], "omitidos": []},
        )

    pasos = _pasos_por_flujo(flujo)
    oleadas = _agrupar_por_oleadas(pasos)
    resultados: dict[str, dict] = {}
    resumen_pasos: list[dict[str, Any]] = []
    omitidos: list[dict[str, str]] = []
    incidencias: list[dict[str, Any]] = []
    verificados = superados = fallidos = advertencias = 0

    with sesion_cache_archivos():
        for oleada in oleadas:
            ejecutables: list[dict[str, Any]] = []
            for paso in oleada:
                deps = paso["depende_de"]
                cuando = paso["cuando"]
                if evaluar_condicion(cuando, deps, resultados):
                    ejecutables.append(paso)
                else:
                    omitidos.append({"id": paso["id"], "motivo": f"condicion no cumplida: {cuando}"})

            if not ejecutables:
                continue

            mapa_exec = _ejecutores(str(root), resultados)
            if len(ejecutables) > 1:
                with ThreadPoolExecutor(max_workers=min(len(ejecutables), 4)) as pool:
                    futuros = {
                        p["id"]: pool.submit(contextvars.copy_context().run, mapa_exec[p["id"]])
                        for p in ejecutables
                    }
                    for p in ejecutables:
                        pid = p["id"]
                        try:
                            resultados[pid] = futuros[pid].result()
                        except Exception as exc:  # noqa: BLE001 - aisla fallo de un paso paralelo
                            resultados[pid] = build_result(
                                tipo="verificacion",
                                estado="error",
                                resumen={"verificados": 1, "superados": 0, "fallidos": 1, "advertencias": 0},
                                incidencias=[
                                    {
                                        "identificador": "FLUJO-002",
                                        "tipo": "verificacion",
                                        "severidad": "error",
                                        "referencia": pid,
                                        "detalle": f"error interno en paso '{pid}': {exc}",
                                    }
                                ],
                                evidencia={"paso": pid},
                            )
            else:
                p = ejecutables[0]
                pid = p["id"]
                try:
                    resultados[pid] = mapa_exec[pid]()
                except Exception as exc:  # noqa: BLE001 - aisla fallo de paso
                    resultados[pid] = build_result(
                        tipo="verificacion",
                        estado="error",
                        resumen={"verificados": 1, "superados": 0, "fallidos": 1, "advertencias": 0},
                        incidencias=[
                            {
                                "identificador": "FLUJO-002",
                                "tipo": "verificacion",
                                "severidad": "error",
                                "referencia": pid,
                                "detalle": f"error interno en paso '{pid}': {exc}",
                            }
                        ],
                        evidencia={"paso": pid},
                    )

            for p in ejecutables:
                pid = p["id"]
                res = resultados[pid]
                rsum = res.get("resumen") or {}
                verificados += int(rsum.get("verificados", 0) or 0)
                superados += int(rsum.get("superados", 0) or 0)
                fallidos += int(rsum.get("fallidos", 0) or 0)
                advertencias += int(rsum.get("advertencias", 0) or 0)
                resumen_pasos.append(
                    {
                        "id": pid,
                        "estado": res.get("estado", "error"),
                        "fallidos": int(rsum.get("fallidos", 0) or 0),
                        "advertencias": int(rsum.get("advertencias", 0) or 0),
                    }
                )
                for inc in res.get("incidencias") or []:
                    incidencias.append(inc)

    if any(p["estado"] == "error" for p in resumen_pasos):
        estado = "error"
    elif fallidos > 0 or advertencias > 0 or incidencias:
        estado = "incidencias"
    else:
        estado = "ok"

    return build_result(
        tipo="verificacion",
        estado=estado,
        resumen={
            "verificados": verificados,
            "superados": superados,
            "fallidos": fallidos,
            "advertencias": advertencias,
        },
        incidencias=incidencias,
        evidencia={
            "flujo": flujo,
            "pasos": resumen_pasos,
            "omitidos": omitidos,
            "paralelismo": True,
        },
    )
