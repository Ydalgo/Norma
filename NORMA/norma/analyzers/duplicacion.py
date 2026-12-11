# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Auditoria de codigo: fuentes unicas de verdad entre ficheros.

Detecta constantes de nivel de modulo definidas en mas de un fichero
Python (el fallo observado en el experimento v2: el mismo literal de
configuracion copiado en varios componentes en lugar de importarlo de
un unico modulo). Misma definicion en varios ficheros = advertencia
(copia de un literal que deberia tener una sola fuente). Valores
divergentes en constantes ESCALARES en mayusculas = error (las copias
ya no coinciden); los contenedores (dict/list) con el mismo nombre en
scripts independientes no se confunden con configuracion compartida.

Exclusiones de diseno: los directorios `plantillas/` (artefactos que se
copian tal cual a proyectos nuevos: duplicar es su proposito) y el
nombre `TIPO` (marcador de tipo de resultado por modulo del esquema
v1, no configuracion). Respeta ademas `seguridad.excluir` de
`.norma/config.json` (patrones glob sobre la ruta relativa), igual que
el auditor de seguridad.
"""

import ast
import fnmatch
import re
from pathlib import Path

from ..core.config import leer_config
from ..core.output import build_result

TIPO = "codigo"

_DIR_EXCLUIDOS = frozenset({
    ".git", "__pycache__", "node_modules", ".venv", "venv", "env",
    ".eggs", "dist", "build", "target", ".tox", "site-packages",
})


def _exclusiones(root: Path) -> list:
    seguridad = leer_config(root).get("seguridad") or {}
    excluir = seguridad.get("excluir") if isinstance(seguridad, dict) else None
    if not isinstance(excluir, list):
        return []
    return [p for p in excluir if isinstance(p, str)]


def _excluido(rel: str, patrones: list) -> bool:
    for patron in patrones:
        if patron.endswith("/**"):
            base = patron[:-3]
            if rel == base or rel.startswith(base + "/"):
                return True
        if patron.endswith("/") and (rel == patron[:-1] or rel.startswith(patron)):
            return True
        if fnmatch.fnmatch(rel, patron) or fnmatch.fnmatch(rel, patron.rstrip("/")):
            return True
    return False


_ESCALARES = (str, int, float, bool, type(None))
_RE_MAYUSCULAS = re.compile(r"^[A-Z][A-Z0-9_]*$")

# Marcador de tipo de resultado por modulo (esquema v1), no configuracion.
_NOMBRES_IGNORADOS = frozenset({"TIPO"})


def _valor_txt(nodo):
    """(representacion, es_escalar) del literal asignado."""
    try:
        valor = ast.literal_eval(nodo)
        return repr(valor), isinstance(valor, _ESCALARES)
    except (ValueError, SyntaxError, MemoryError, RecursionError):
        return ast.dump(nodo, annotate_fields=False)[:80], False


def _constantes(ruta: Path) -> dict:
    """Asignaciones simples de nivel de modulo: nombre -> (valor, linea)."""
    try:
        arbol = ast.parse(
            ruta.read_text(encoding="utf-8", errors="ignore"), filename=str(ruta))
    except (OSError, SyntaxError, ValueError):
        return {}
    constantes = {}
    for nodo in arbol.body:
        if isinstance(nodo, ast.Assign):
            destinos = [t.id for t in nodo.targets if isinstance(t, ast.Name)]
            valor = nodo.value
        elif isinstance(nodo, ast.AnnAssign) and isinstance(nodo.target, ast.Name):
            destinos = [nodo.target.id]
            valor = nodo.value
        else:
            continue
        if valor is None:
            continue
        for nombre in destinos:
            if nombre.startswith("_") or "__" in nombre or len(nombre) < 2:
                continue
            if nombre in _NOMBRES_IGNORADOS:
                continue
            texto, escalar = _valor_txt(valor)
            constantes[nombre] = (texto, nodo.lineno, escalar)
    return constantes


def auditar_codigo(root: str = ".") -> dict:
    root = Path(root).resolve()
    exclusiones = _exclusiones(root)
    definiciones: dict = {}
    analizados = 0
    for ruta in sorted(root.rglob("*.py")):
        if any(parte in _DIR_EXCLUIDOS for parte in ruta.parts):
            continue
        if "plantillas" in ruta.parts:
            continue  # copias autonomas por diseno (se distribuyen tal cual)
        rel = ruta.relative_to(root).as_posix()
        if _excluido(rel, exclusiones):
            continue
        constantes = _constantes(ruta)
        if constantes:
            analizados += 1
        for nombre, (valor, linea, escalar) in constantes.items():
            definiciones.setdefault(nombre, []).append((rel, valor, linea, escalar))

    incidencias = []
    hay_error = False
    for nombre in sorted(definiciones):
        entradas = sorted(definiciones[nombre])
        if len({rel for rel, _, _, _ in entradas}) < 2:
            continue
        valores = {valor for _, valor, _, _ in entradas}
        ficheros = ", ".join(rel for rel, _, _, _ in entradas)
        divergente = (
            len(valores) > 1
            and bool(_RE_MAYUSCULAS.match(nombre))
            and all(escalar for _, _, _, escalar in entradas))
        if divergente:
            hay_error = True
            detalle = (
                f"constante {nombre} con valores divergentes en "
                f"{len(entradas)} ficheros: {ficheros}; "
                "definir una unica fuente de verdad e importar desde ella")
        elif len(valores) == 1:
            detalle = (
                f"constante {nombre} duplicada en {len(entradas)} ficheros: "
                f"{ficheros}; sin fuente unica de verdad (mismo valor hoy, "
                "divergencia manana): extraer a un modulo comun")
        else:
            continue  # contenedores homonimos en scripts independientes
        incidencias.append(
            {
                "identificador": f"COD-{len(incidencias) + 1:03d}",
                "tipo": TIPO,
                "severidad": "error" if divergente else "advertencia",
                "referencia": entradas[0][0],
                "detalle": detalle,
            }
        )

    if incidencias:
        superados = 0
        fallidos = 1 if hay_error else 0
        advertencias = 0 if hay_error else 1
    else:
        superados, fallidos, advertencias = 1, 0, 0
    return build_result(
        tipo=TIPO,
        estado="ok" if not incidencias else "incidencias",
        resumen={
            "verificados": 1,
            "superados": superados,
            "fallidos": fallidos,
            "advertencias": advertencias,
        },
        incidencias=incidencias,
        evidencia=(
            f"auditoria de codigo: {analizados} ficheros Python con "
            "constantes de modulo; busqueda de duplicacion entre ficheros"),
    )
