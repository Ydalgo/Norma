# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Detectores AST cohesivos de calidad modular (sobre-fragmentación, ARQ-012 y ARQ-013)."""

from __future__ import annotations

import ast
import re
from functools import lru_cache
from pathlib import Path

from .config import EXTENSIONES_PYTHON


@lru_cache(maxsize=256)
def _parse_python_ast(rel: str, contenido: str) -> ast.Module | None:
    """Parsea un módulo Python una única vez por `(ruta, contenido)`."""
    try:
        return ast.parse(contenido, filename=rel)
    except (SyntaxError, ValueError):
        return None

_RE_BLOQUE_VACIO = re.compile(r"^\s*(#.*|//.*|/\*.*\*/|\*.*)?$")

_BUILTINS_TRIVIALES = frozenset({
    "bool", "int", "float", "str", "bytes", "list", "tuple", "set", "frozenset", "dict",
    "len", "repr", "hash", "sorted", "reversed", "enumerate", "any", "all", "sum", "min", "max",
})

_NODOS_RAMIFICACION = (
    ast.If,
    ast.For,
    ast.AsyncFor,
    ast.While,
    ast.With,
    ast.AsyncWith,
    ast.Try,
    ast.ExceptHandler,
    ast.IfExp,
    ast.comprehension,
)


def detectar_sobrefragmentacion(
    archivos_lineas: dict[str, list[str]],
    min_lineas_utiles: int = 20,
) -> list[dict]:
    """Detecta posibles micro-archivos pasamanos (excluyendo `__init__.py`)."""
    hallazgos: list[dict] = []
    for rel, lineas in sorted(archivos_lineas.items()):
        nombre = Path(rel).name
        if nombre in ("__init__.py", "__main__.py"):
            continue
        utiles = [ln.strip() for ln in lineas if ln.strip() and not _RE_BLOQUE_VACIO.match(ln)]
        if len(utiles) == 0 or len(utiles) >= min_lineas_utiles:
            continue
        no_import = [ln for ln in utiles if not ln.startswith(("import ", "from "))]
        if len(no_import) <= 5:
            hallazgos.append({
                "archivo": rel,
                "lineas_utiles": len(utiles),
                "lineas_no_import": len(no_import),
                "motivo": (
                    f"posible sobre-fragmentacion ({len(utiles)} lineas utiles, "
                    f"{len(no_import)} fuera de imports); revisar si aporta contrato propio"
                ),
            })
    return hallazgos


def _cuerpo_sin_docstring(body: list[ast.stmt]) -> list[ast.stmt]:
    if (
        body
        and isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
        and isinstance(body[0].value.value, str)
    ):
        return body[1:]
    return body


def _es_wrapper_pasamanos(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> str | None:
    if fn.decorator_list:
        return None
    sentencias = _cuerpo_sin_docstring(fn.body)
    if len(sentencias) != 1:
        return None
    stmt = sentencias[0]
    valor = stmt.value if isinstance(stmt, (ast.Return, ast.Expr)) else None
    if not isinstance(valor, ast.Call):
        return None
    if isinstance(valor.func, ast.Name):
        destino = valor.func.id
        if destino in _BUILTINS_TRIVIALES:
            return None
    elif isinstance(valor.func, ast.Attribute):
        destino = valor.func.attr
    else:
        return None
    if destino == fn.name:
        return None
    params = [a.arg for a in fn.args.args]
    if not params or fn.args.vararg or fn.args.kwarg or fn.args.kwonlyargs:
        return None
    if valor.keywords or len(valor.args) != len(params):
        return None
    for p, arg in zip(params, valor.args):
        if not isinstance(arg, ast.Name) or arg.id != p:
            return None
    return destino


def _nombre_llamada_y_primer_arg(expr: ast.expr) -> tuple[str, str] | None:
    if not isinstance(expr, ast.Call) or not expr.args:
        return None
    if isinstance(expr.func, ast.Name):
        nombre = expr.func.id
    elif isinstance(expr.func, ast.Attribute):
        nombre = expr.func.attr
    else:
        return None
    primero = expr.args[0]
    if not isinstance(primero, ast.Name):
        return None
    return nombre, primero.id


def _primer_llamada_stmt(stmt: ast.stmt) -> tuple[str, str] | None:
    if isinstance(stmt, ast.Expr):
        return _nombre_llamada_y_primer_arg(stmt.value)
    if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
        return _nombre_llamada_y_primer_arg(stmt.value)
    if isinstance(stmt, ast.Return) and stmt.value is not None:
        return _nombre_llamada_y_primer_arg(stmt.value)
    return None


def _es_guardia_y_accion(
    actual: ast.stmt,
    siguiente: ast.stmt,
    funcs_locales: set[str],
) -> tuple[str, str, str] | None:
    if not isinstance(actual, ast.If) or actual.orelse:
        return None
    if not actual.body or not isinstance(actual.body[-1], (ast.Return, ast.Raise)):
        return None
    test = actual.test
    if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
        test_call = _nombre_llamada_y_primer_arg(test.operand)
    else:
        return None
    next_call = _primer_llamada_stmt(siguiente)
    if not test_call or not next_call:
        return None
    fn1, arg1 = test_call
    fn2, arg2 = next_call
    if arg1 != arg2 or fn1 == fn2:
        return None
    if fn1 in funcs_locales and fn2 in funcs_locales:
        return fn1, fn2, arg1
    return None


def detectar_funciones_fusionables(
    archivos_lineas: dict[str, list[str]],
    max_hallazgos: int = 20,
    parse_fn=None,
) -> list[dict]:
    """Detecta wrappers pasamanos y pares guardia+accion fusionables (`ARQ-012`)."""
    if parse_fn is None:
        parse_fn = _parse_python_ast
    hallazgos: list[dict] = []
    for rel, lineas in sorted(archivos_lineas.items()):
        if not rel.endswith(EXTENSIONES_PYTHON):
            continue
        arbol = parse_fn(rel, "\n".join(lineas))
        if arbol is None:
            continue
        funcs_locales = {
            n.name for n in arbol.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        for nodo in ast.walk(arbol):
            if len(hallazgos) >= max_hallazgos:
                return hallazgos
            if not isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            destino = _es_wrapper_pasamanos(nodo)
            if destino is not None:
                hallazgos.append({
                    "archivo": rel,
                    "linea": nodo.lineno,
                    "patron": "wrapper_pasamanos",
                    "simbolos": [nodo.name, destino],
                    "sugerencia": (
                        f"'{nodo.name}' solo reenvia argumentos a '{destino}'; "
                        "fusionar o invocar directamente si no aporta contrato propio"
                    ),
                })
                continue
            stmts = _cuerpo_sin_docstring(nodo.body)
            for idx in range(len(stmts) - 1):
                if len(hallazgos) >= max_hallazgos:
                    return hallazgos
                par = _es_guardia_y_accion(stmts[idx], stmts[idx + 1], funcs_locales)
                if par is not None:
                    fn1, fn2, arg = par
                    hallazgos.append({
                        "archivo": rel,
                        "linea": stmts[idx].lineno,
                        "patron": "par_secuencial_fusionable",
                        "simbolos": [fn1, fn2],
                        "sugerencia": (
                            f"par guardia+accion '{fn1}({arg})' -> '{fn2}({arg})' en '{nodo.name}'; "
                            "evaluar fusionar en una llamada que devuelva ok o fallo"
                        ),
                    })
    return hallazgos


def _complejidad_nodo(nodo: ast.AST) -> int:
    cc = 1
    for hijo in ast.walk(nodo):
        if isinstance(hijo, _NODOS_RAMIFICACION):
            cc += 1
        elif isinstance(hijo, ast.BoolOp):
            cc += max(1, len(hijo.values) - 1)
    return cc


def detectar_complejidad_alta(
    archivos_lineas: dict[str, list[str]],
    max_complejidad: int = 15,
    max_hallazgos: int = 20,
    parse_fn=None,
) -> list[dict]:
    """Detecta funciones Python con complejidad ciclomática > `max_complejidad` (`ARQ-013`)."""
    if parse_fn is None:
        parse_fn = _parse_python_ast
    hallazgos: list[dict] = []
    for rel, lineas in sorted(archivos_lineas.items()):
        if not rel.endswith(EXTENSIONES_PYTHON):
            continue
        arbol = parse_fn(rel, "\n".join(lineas))
        if arbol is None:
            continue
        for nodo in ast.walk(arbol):
            if not isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            cc = _complejidad_nodo(nodo)
            if cc > max_complejidad:
                hallazgos.append({
                    "archivo": rel,
                    "linea": nodo.lineno,
                    "funcion": nodo.name,
                    "complejidad": cc,
                    "limite": max_complejidad,
                })
                if len(hallazgos) >= max_hallazgos:
                    return hallazgos
    return hallazgos
