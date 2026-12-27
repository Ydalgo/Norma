# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Controles estructurales de alta señal (ARQ-014 anidamiento, ARQ-015 fan-out).

Sustituyen el ruido de contar líneas (funciones 46-60 L o archivos 301-400 L)
por métricas directamente correlacionadas con legibilidad y acoplamiento real.
"""

from __future__ import annotations

import ast
from typing import Any

from .calidad_ast import _parse_python_ast

MAX_ANIDAMIENTO_DEFECTO = 4
MAX_FAN_OUT_DEFECTO = 12
_NODOS_BLOQUE = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With, ast.AsyncWith)


def _profundidad_nodo(nodo: ast.AST, actual: int = 0) -> int:
    max_prof = actual
    orelse_elif = (
        isinstance(nodo, ast.If)
        and len(nodo.orelse) == 1
        and isinstance(nodo.orelse[0], ast.If)
    )
    for hijo in ast.iter_child_nodes(nodo):
        if isinstance(hijo, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        es_elif = orelse_elif and hijo is nodo.orelse[0]
        siguiente = actual if es_elif else (actual + 1 if isinstance(hijo, _NODOS_BLOQUE) else actual)
        max_prof = max(max_prof, _profundidad_nodo(hijo, siguiente))
    return max_prof


def detectar_anidamiento_profundo(
    archivos_lineas: dict[str, list[str]],
    limite: int = MAX_ANIDAMIENTO_DEFECTO,
) -> list[dict[str, Any]]:
    """Detecta funciones Python con profundidad de control anidado > `limite` (ARQ-014)."""
    hallazgos: list[dict[str, Any]] = []
    for rel, lineas in sorted(archivos_lineas.items()):
        if not rel.endswith(".py"):
            continue
        arbol = _parse_python_ast(rel, "\n".join(lineas))
        if arbol is None:
            continue
        for nodo in ast.walk(arbol):
            if not isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            prof = _profundidad_nodo(nodo)
            if prof > limite:
                hallazgos.append({
                    "archivo": rel,
                    "linea": nodo.lineno,
                    "funcion": nodo.name,
                    "profundidad": prof,
                    "limite": limite,
                })
    return hallazgos


def detectar_fan_out_alto(
    archivos_lineas: dict[str, list[str]],
    limite: int = MAX_FAN_OUT_DEFECTO,
) -> list[dict[str, Any]]:
    """Detecta archivos Python con demasiados imports internos relativos/locales (ARQ-015)."""
    hallazgos: list[dict[str, Any]] = []
    for rel, lineas in sorted(archivos_lineas.items()):
        if not rel.endswith(".py") or rel.endswith("__init__.py"):
            continue
        arbol = _parse_python_ast(rel, "\n".join(lineas))
        if arbol is None:
            continue
        modulos: set[str] = set()
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.ImportFrom) and (nodo.level > 0 or (nodo.module or "").startswith("norma.")):
                modulos.add(f"{'.' * nodo.level}{nodo.module or ''}")
        if len(modulos) > limite:
            hallazgos.append({
                "archivo": rel,
                "fan_out": len(modulos),
                "limite": limite,
            })
    return hallazgos


def evaluar_estructurales(archivos_lineas: dict[str, list[str]]) -> list[dict[str, str]]:
    """Devuelve incidencias `norma/v1` para ARQ-014 (anidamiento) y ARQ-015 (fan-out)."""
    incidencias: list[dict[str, str]] = []
    for item in detectar_anidamiento_profundo(archivos_lineas):
        incidencias.append({
            "identificador": "ARQ-014",
            "tipo": "arquitectura",
            "severidad": "advertencia",
            "referencia": f"{item['archivo']}:{item['linea']}",
            "detalle": f"funcion '{item['funcion']}' con anidamiento profundo ({item['profundidad']} > {item['limite']}); usar retornos tempranos o extraer subpasos",
        })
    for item in detectar_fan_out_alto(archivos_lineas):
        incidencias.append({
            "identificador": "ARQ-015",
            "tipo": "arquitectura",
            "severidad": "advertencia",
            "referencia": item["archivo"],
            "detalle": f"acoplamiento fan-out alto ({item['fan_out']} > {item['limite']} imports internos); revisar cohesión",
        })
    return incidencias
