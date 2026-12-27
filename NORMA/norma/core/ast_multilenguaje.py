# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Análisis AST multilenguaje opcional con `tree-sitter` (1.2.x).

Si `tree_sitter` y `tree_sitter_language_pack` están instalados
(`pip install norma[ast]`), extrae funciones de código JS/TS/Go/Rust/Java/C#/PHP
mediante AST real. Si no están disponibles, aplica un fallback determinista
basado en expresiones regulares sin requerir dependencias externas.
"""

from __future__ import annotations

import importlib
import re
from pathlib import Path
from typing import Any

EXT_A_LENGUAJE: dict[str, str] = {
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".cs": "c_sharp",
    ".php": "php",
}

_NODOS_FUNCION = {
    "function_declaration",
    "method_definition",
    "method_declaration",
    "function_item",
    "function_definition",
}

_PATRONES_REGEX: dict[str, re.Pattern[str]] = {
    "javascript": re.compile(r"\bfunction\s+([A-Za-z_]\w*)\s*\("),
    "typescript": re.compile(r"\bfunction\s+([A-Za-z_]\w*)\s*\("),
    "tsx": re.compile(r"\bfunction\s+([A-Za-z_]\w*)\s*\("),
    "go": re.compile(r"\bfunc\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w*)\s*\("),
    "rust": re.compile(r"\bfn\s+([A-Za-z_]\w*)\s*\("),
    "java": re.compile(r"\b(?:public|private|protected)\s+(?:static\s+)?[\w<>\[\]]+\s+([A-Za-z_]\w*)\s*\("),
    "c_sharp": re.compile(r"\b(?:public|private|protected)\s+(?:static\s+)?[\w<>\[\]]+\s+([A-Za-z_]\w*)\s*\("),
    "php": re.compile(r"\bfunction\s+([A-Za-z_]\w*)\s*\("),
}


def tree_sitter_disponible() -> bool:
    """Indica si `tree_sitter_language_pack` está instalado en el entorno."""
    return importlib.util.find_spec("tree_sitter_language_pack") is not None


def _extraer_con_tree_sitter(lenguaje: str, codigo: str) -> list[dict[str, Any]] | None:
    try:
        pack = importlib.import_module("tree_sitter_language_pack")
        parser = pack.get_parser(lenguaje)
        arbol = parser.parse(codigo.encode("utf-8"))
    except Exception:
        return None
    funciones: list[dict[str, Any]] = []
    pila = [arbol.root_node]
    while pila:
        nodo = pila.pop()
        if nodo.type in _NODOS_FUNCION:
            nombre_nodo = nodo.child_by_field_name("name")
            nombre = nombre_nodo.text.decode("utf-8", errors="ignore") if nombre_nodo else "<anon>"
            funciones.append({"nombre": nombre, "linea": nodo.start_point[0] + 1, "motor": "tree-sitter"})
        pila.extend(reversed(nodo.children))
    return funciones


def _extraer_con_regex(lenguaje: str, codigo: str) -> list[dict[str, Any]]:
    patron = _PATRONES_REGEX.get(lenguaje)
    if patron is None:
        return []
    salida: list[dict[str, Any]] = []
    for num, linea in enumerate(codigo.splitlines(), 1):
        m = patron.search(linea)
        if m:
            salida.append({"nombre": m.group(1), "linea": num, "motor": "regex-fallback"})
    return salida


def extraer_funciones_multilenguaje(ruta: str | Path, codigo: str) -> dict[str, Any]:
    """Extrae funciones de un archivo soportado usando tree-sitter o fallback regex."""
    ext = Path(ruta).suffix.lower()
    lenguaje = EXT_A_LENGUAJE.get(ext)
    if lenguaje is None:
        return {"soportado": False, "motor": "ninguno", "lenguaje": None, "funciones": []}
    if tree_sitter_disponible():
        fns = _extraer_con_tree_sitter(lenguaje, codigo)
        if fns is not None:
            return {"soportado": True, "motor": "tree-sitter", "lenguaje": lenguaje, "funciones": fns}
    fns_fb = _extraer_con_regex(lenguaje, codigo)
    return {"soportado": True, "motor": "regex-fallback", "lenguaje": lenguaje, "funciones": fns_fb}
