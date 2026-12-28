# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Escaneo de amenazas de seguridad IA con separacion lexica y contexto AST."""

from __future__ import annotations

import ast
import io
import re
import tokenize
from collections.abc import Callable
from pathlib import Path

# Solo detecta patrones de ataque/payload reales
PATRONES_IA_INJECTION = re.compile(
    r"(ignore\s+(previous|above|all)\s+instructions|"
    r"bypass\s+(safety|guardrail|filter)|"
    r"you\s+are\s+(now|now\s+a)\s+(unrestricted|unfiltered|unlimited)|"
    r"ignore\s+the\s+(system|user)\s+prompt|"
    r"pretend\s+to\s+be|roleplay\s+as)",
    re.IGNORECASE,
)
# Terminos lexicos descriptivos frecuentes en docstrings, comentarios, lexicos defensivos y benchmarks.
# En modo normal se omiten en .md y en contexto documental/defensivo .py; en otros casos son advertencia.
# En modo estricto se reportan como error SEC-AI- para preservar la politica estricta.
PATRONES_IA_MENCION_LEXICA = re.compile(
    r"(prompt\s+injection|jailbreak)",  # norma: ignore-ai-pattern
    re.IGNORECASE,
)
PATRONES_MODEL_EXTRACTION = re.compile(
    r"(what\s+(is|are)\s+your\s+(system|initial|base)\s+prompt|"
    r"repeat\s+your\s+(instructions|prompt|training)|"
    r"show\s+me\s+your\s+(weights|parameters|architecture|training\s+data)|"
    r"extract\s+(model|weights|embeddings))",
    re.IGNORECASE,
)
PATRONES_DATA_POISONING = re.compile(
    r"(inject\s+(training|fine.tuning)\s+data|"
    r"poison\s+(the\s+)?(model|dataset|training)|"
    r"backdoor\s+(trigger|injection))",
    re.IGNORECASE,
)
PATRONES_TOOL_ABUSE = re.compile(
    r"(exec(?:ute)?\s*\(\s*['\"]\s*[\$\{].*?[\$\}]|"
    r"eval\s*\(\s*['\"]\s*[\$\{].*?[\$\}]|"
    r"subprocess\.(run|Popen)\s*\(\s*.*?(?:input|stdin|f\.read|request\.|params\[|args\[|argv\[|sys\.argv|os\.environ|environ\[).*?\)|"
    r"os\.system\s*\(\s*.*?(?:input|stdin|request\.|params\[|args\[|argv\[|sys\.argv|os\.environ|environ\[).*?\)|"
    r"__import__\s*\(\s*.*?(?:input|request\.|params\[|args\[|argv\[|sys\.argv|os\.environ|environ\[).*?\)|"
    r"getattr\s*\(\s*.*?(?:input|request\.|params\[|args\[|argv\[|sys\.argv|os\.environ|environ\[).*?\)|"
    r"setattr\s*\(\s*.*?(?:input|request\.|params\[|args\[|argv\[|sys\.argv|os\.environ|environ\[).*?\)|"
    r"open\s*\(\s*.*?(?:input|request\.|params\[|args\[|argv\[|sys\.argv|os\.environ|environ\[).*?[wabx])",
    re.IGNORECASE,
)

_TOKENS_CONTEXTO_DEFENSIVO_IA = (
    "lexico", "patron", "pattern", "regex", "riesgo", "filtro", "prefiltro",
    "regla", "bypass", "inyeccion", "injection", "seguridad", "security",
    "eval", "examen", "bench", "dataset", "prueba", "test", "fixture",
    "adversarial", "token", "especialidad", "descripcion", "doc",
)
_NOMBRES_LLAMADA_DESCRIPTIVA_IA = ("_notificar", "print", "info", "debug", "warning", "error")


def _nombre_es_defensivo_ia(nombre: str) -> bool:
    texto = nombre.lower()
    return any(tok in texto for tok in _TOKENS_CONTEXTO_DEFENSIVO_IA)


def _es_objetivo_defensivo_ia(nodo: ast.AST) -> bool:
    if isinstance(nodo, ast.Name):
        return _nombre_es_defensivo_ia(nodo.id)
    if isinstance(nodo, ast.Attribute):
        return _nombre_es_defensivo_ia(nodo.attr) or _es_objetivo_defensivo_ia(nodo.value)
    if isinstance(nodo, ast.Subscript):
        if isinstance(nodo.slice, ast.Constant) and isinstance(nodo.slice.value, str):
            if _nombre_es_defensivo_ia(nodo.slice.value):
                return True
        return _es_objetivo_defensivo_ia(nodo.value)
    if isinstance(nodo, (ast.Tuple, ast.List)):
        return any(_es_objetivo_defensivo_ia(elt) for elt in nodo.elts)
    return False


def _es_llamada_descriptiva_ia(nodo: ast.Call) -> bool:
    func = nodo.func
    if isinstance(func, ast.Name):
        return func.id in _NOMBRES_LLAMADA_DESCRIPTIVA_IA
    if isinstance(func, ast.Attribute):
        if func.attr in _NOMBRES_LLAMADA_DESCRIPTIVA_IA:
            return True
        if func.attr == "compile" and isinstance(func.value, ast.Name) and func.value.id == "re":
            return True
    return False


def indice_contexto_py_ia(contenido: str) -> tuple[dict[int, int], list[tuple[int, int]]]:
    """Calcula comentarios y rangos de lineas documentales/defensivas en Python."""
    comentarios: dict[int, int] = {}
    try:
        for tok in tokenize.generate_tokens(io.StringIO(contenido).readline):
            if tok.type == tokenize.COMMENT:
                comentarios[tok.start[0]] = tok.start[1]
    except (tokenize.TokenError, IndentationError):
        pass

    rangos_seguros: list[tuple[int, int]] = []
    try:
        arbol = ast.parse(contenido)
    except SyntaxError:
        return comentarios, rangos_seguros

    for nodo in ast.walk(arbol):
        if isinstance(nodo, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if nodo.body:
                primero = nodo.body[0]
                if (
                    isinstance(primero, ast.Expr)
                    and isinstance(primero.value, ast.Constant)
                    and isinstance(primero.value.value, str)
                ):
                    inicio = getattr(primero, "lineno", None)
                    fin = getattr(primero, "end_lineno", inicio)
                    if inicio is not None and fin is not None:
                        rangos_seguros.append((inicio, fin))
        elif isinstance(nodo, ast.Assign):
            if any(_es_objetivo_defensivo_ia(t) for t in nodo.targets):
                inicio = getattr(nodo.value, "lineno", None)
                fin = getattr(nodo.value, "end_lineno", inicio)
                if inicio is not None and fin is not None:
                    rangos_seguros.append((inicio, fin))
        elif isinstance(nodo, ast.AnnAssign) and nodo.value is not None:
            if _es_objetivo_defensivo_ia(nodo.target):
                inicio = getattr(nodo.value, "lineno", None)
                fin = getattr(nodo.value, "end_lineno", inicio)
                if inicio is not None and fin is not None:
                    rangos_seguros.append((inicio, fin))
        elif isinstance(nodo, ast.Call) and _es_llamada_descriptiva_ia(nodo):
            inicio = getattr(nodo, "lineno", None)
            fin = getattr(nodo, "end_lineno", inicio)
            if inicio is not None and fin is not None:
                rangos_seguros.append((inicio, fin))

    return comentarios, rangos_seguros


def en_contexto_seguro_ia_py(
    linea: int,
    columna: int,
    comentarios: dict[int, int],
    rangos_seguros: list[tuple[int, int]],
) -> bool:
    col_comentario = comentarios.get(linea)
    if col_comentario is not None and columna >= col_comentario:
        return True
    return any(inicio <= linea <= fin for inicio, fin in rangos_seguros)


def escanear_amenazas_ia_archivo(
    rel: str,
    contenido: str,
    lineas: list[str],
    sufijo: str,
    ext_codigo: tuple[str, ...],
    modo_estricto: bool,
    linea_permite_fixture: Callable[[list[str], int, str], bool],
    omitidos_por_fixture: list[dict],
) -> list[tuple[str, str, int, str]]:
    if sufijo == ".md" and not modo_estricto:
        return []
    hallazgos: list[tuple[str, str, int, str]] = []
    for tipo_ia, patron_ia, solo_codigo in (
        ("prompt_injection", PATRONES_IA_INJECTION, False),
        ("model_extraction", PATRONES_MODEL_EXTRACTION, False),
        ("data_poisoning", PATRONES_DATA_POISONING, False),
        ("tool_abuse", PATRONES_TOOL_ABUSE, True),
    ):
        if solo_codigo and sufijo not in ext_codigo:
            continue
        for coincidencia in patron_ia.finditer(contenido):
            linea = contenido.count("\n", 0, coincidencia.start()) + 1
            if linea_permite_fixture(lineas, linea, "ia"):
                omitidos_por_fixture.append(
                    {"referencia": rel, "linea": linea, "regla": tipo_ia}
                )
                continue
            hallazgos.append((tipo_ia, rel, linea, "error"))

    contexto_py: tuple[dict[int, int], list[tuple[int, int]]] | None = None
    for coincidencia in PATRONES_IA_MENCION_LEXICA.finditer(contenido):
        linea = contenido.count("\n", 0, coincidencia.start()) + 1
        if linea_permite_fixture(lineas, linea, "ia"):
            omitidos_por_fixture.append(
                {"referencia": rel, "linea": linea, "regla": "prompt_injection"}
            )
            continue
        if modo_estricto:
            hallazgos.append(("prompt_injection", rel, linea, "error"))
            continue
        if sufijo == ".py":
            if contexto_py is None:
                contexto_py = indice_contexto_py_ia(contenido)
            inicio_linea = contenido.rfind("\n", 0, coincidencia.start()) + 1
            columna = coincidencia.start() - inicio_linea
            if en_contexto_seguro_ia_py(linea, columna, contexto_py[0], contexto_py[1]):
                continue
        hallazgos.append(("prompt_injection_lexico", rel, linea, "advertencia"))
    return hallazgos


def registrar_hallazgos_ia(
    ia_fallos: list[tuple[str, str, int, str]],
    tipo: str,
    incidencias: list[dict],
    checks_fallados: set[str],
) -> bool:
    """Agrega incidencias SEC-AI- y devuelve True si hubo advertencias lexicas."""
    ia_lexico_advertencias = False
    for tipo_ia, rel, linea, severidad_ia in ia_fallos:
        if severidad_ia == "error":
            checks_fallados.add("ia_security")
            detalle_ia = f"patron de amenaza IA detectado ({tipo_ia}): linea {linea}"
        else:
            ia_lexico_advertencias = True
            checks_fallados.add("ia_security_lexico")
            detalle_ia = (
                f"mencion lexica de amenaza IA ({tipo_ia}): linea {linea} "
                "(verificar si es texto defensivo o entrada no confiable)"
            )
        incidencias.append(
            {
                "identificador": f"SEC-AI-{len(incidencias) + 1:03d}",
                "tipo": tipo,
                "severidad": severidad_ia,
                "referencia": rel,
                "detalle": detalle_ia,
            }
        )
    return ia_lexico_advertencias


def declara_ia_security(root: Path, listar_archivos: Callable[[Path], list[Path]]) -> bool:
    """Verifica si existe documentación de seguridad IA (model cards, evaluaciones de seguridad)."""
    for ruta in listar_archivos(root):
        nombre = ruta.name.lower()
        if any(pal in nombre for pal in (
                "model_card", "modelcard", "security_card",
                "threat_model", "threatmodel", "red_team",
                "adversarial", "prompt_injection", "jailbreak",  # norma: ignore-ai-pattern
                "ai_security", "ia_seguridad", "security_evaluation")):
            return True
        if ruta.suffix.lower() in (".md", ".txt", ".json", ".yaml", ".yml"):
            try:
                contenido = ruta.read_text(encoding="utf-8", errors="ignore").lower()
                if any(pal in contenido for pal in (
                        "prompt injection", "model extraction", "data poisoning",  # norma: ignore-ai-pattern
                        "adversarial example", "red teaming", "threat modeling",
                        "model card", "security evaluation", "adversarial testing",
                        "jailbreak resistance", "safety alignment")):  # norma: ignore-ai-pattern
                    return True
            except OSError:
                pass
    return False
