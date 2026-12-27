# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Métricas estáticas de arquitectura: líneas, funciones, duplicación y ciclos."""

from __future__ import annotations

import ast
import hashlib
import re
from functools import lru_cache
from pathlib import Path

from .config import EXTENSIONES_CSS, EXTENSIONES_JS, EXTENSIONES_PYTHON

_RE_FUNCION_JS = re.compile(
    r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*\("
)
_RE_METODO_FLECHA = re.compile(
    r"^\s*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?\([^)]*\)\s*=>"
)
_RE_IMPORT_JS = re.compile(
    r"""(?:import\s+.*?\s+from\s+|require\s*\(\s*)["'](\.[^"']+)["']"""
)
_RE_BLOQUE_VACIO = re.compile(r"^\s*(?:[#/*]|//|\*|$)")


def leer_lineas(ruta: Path) -> list[str]:
    """Lee un archivo de texto devolviendo sus líneas sin errores de codificación."""
    try:
        return ruta.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return []


@lru_cache(maxsize=256)
def _parse_python_ast(rel: str, contenido: str) -> ast.Module | None:
    """Parsea un módulo Python una única vez por `(ruta, contenido)`."""
    try:
        return ast.parse(contenido, filename=rel)
    except (SyntaxError, ValueError):
        return None


def _funciones_python(rel: str, contenido: str) -> list[dict]:
    """Extrae funciones y métodos de un módulo Python usando AST."""
    arbol = _parse_python_ast(rel, contenido)
    if arbol is None:
        return []
    salida = []
    for nodo in ast.walk(arbol):
        if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
            fin = getattr(nodo, "end_lineno", nodo.lineno) or nodo.lineno
            largo = max(1, fin - nodo.lineno + 1)
            salida.append({
                "archivo": rel,
                "funcion": nodo.name,
                "linea": nodo.lineno,
                "lineas": largo,
            })
    return salida


def _funciones_js(rel: str, lineas: list[str]) -> list[dict]:
    """Extracción ligera por conteo de llaves para funciones JS/TS."""
    salida = []
    i = 0
    total = len(lineas)
    while i < total:
        linea = lineas[i]
        coinc = _RE_FUNCION_JS.match(linea) or _RE_METODO_FLECHA.match(linea)
        if not coinc:
            i += 1
            continue
        nombre = coinc.group(1)
        profundidad = 0
        inicio = i + 1
        abierto = False
        j = i
        while j < total:
            profundidad += lineas[j].count("{") - lineas[j].count("}")
            if "{" in lineas[j]:
                abierto = True
            if abierto and profundidad <= 0:
                break
            j += 1
        if abierto:
            salida.append({
                "archivo": rel,
                "funcion": nombre,
                "linea": inicio,
                "lineas": max(1, j - i + 1),
            })
            i = max(i + 1, j + 1)
        else:
            i += 1
    return salida


def extraer_funciones(rel: str, ruta: Path, lineas: list[str]) -> list[dict]:
    """Devuelve las funciones/métodos encontrados en Python o JS/TS."""
    suf = ruta.suffix.lower()
    if suf in EXTENSIONES_PYTHON:
        return _funciones_python(rel, "\n".join(lineas))
    if suf in EXTENSIONES_JS:
        return _funciones_js(rel, lineas)
    return []


def detectar_bloques_duplicados(
    archivos_lineas: dict[str, list[str]],
    min_lineas: int = 8,
) -> list[dict]:
    """Detecta bloques consecutivos idénticos (normalizados) en >= 2 archivos."""
    if min_lineas < 3:
        return []
    indice: dict[str, list[dict]] = {}
    for rel, lineas in sorted(archivos_lineas.items()):
        norm = [
            (idx + 1, ln.strip())
            for idx, ln in enumerate(lineas)
            if ln.strip()
            and not _RE_BLOQUE_VACIO.match(ln)
            and not ln.lstrip().startswith(("import ", "from "))
        ]
        if len(norm) < min_lineas:
            continue
        for pos in range(0, len(norm) - min_lineas + 1):
            ventana = [t for _, t in norm[pos : pos + min_lineas]]
            firma = hashlib.sha256("\n".join(ventana).encode("utf-8")).hexdigest()[:12]
            indice.setdefault(firma, []).append({
                "archivo": rel,
                "inicio": norm[pos][0],
                "fin": norm[pos + min_lineas - 1][0],
            })

    duplicados = []
    vistos_pares: set[tuple[str, ...]] = set()
    for firma, ocurrencias in indice.items():
        archivos_unicos = sorted({o["archivo"] for o in ocurrencias})
        if len(archivos_unicos) < 2:
            continue
        clave_par = tuple(archivos_unicos)
        if clave_par in vistos_pares and len(duplicados) >= 20:
            continue
        vistos_pares.add(clave_par)
        primera_por_archivo = {}
        for o in ocurrencias:
            primera_por_archivo.setdefault(o["archivo"], o)
        duplicados.append({
            "hash": firma,
            "lineas": min_lineas,
            "ocurrencias": list(primera_por_archivo.values()),
        })
    return duplicados[:20]


def _modulo_desde_rel(rel: str) -> str:
    sin_ext = rel[:-3] if rel.endswith(".py") else rel
    partes = sin_ext.split("/")
    if partes[-1] == "__init__":
        partes = partes[:-1]
    return ".".join(partes)


def _imports_python(rel: str, contenido: str, mapa_modulos: dict[str, str]) -> set[str]:
    """Resuelve imports internos Python hacia rutas relativas del repositorio."""
    arbol = _parse_python_ast(rel, contenido)
    if arbol is None:
        return set()
    actual_mod = _modulo_desde_rel(rel)
    partes_actual = actual_mod.split(".") if actual_mod else []
    base_pkg = partes_actual[:-1] if not rel.endswith("__init__.py") else partes_actual
    destinos: set[str] = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.ImportFrom):
            if nodo.level > 0:
                sub = nodo.level - 1
                prefijo = base_pkg[: max(0, len(base_pkg) - sub)]
                candidato = ".".join(prefijo + ([nodo.module] if nodo.module else []))
            else:
                candidato = nodo.module or ""
            if candidato in mapa_modulos and mapa_modulos[candidato] != rel:
                destinos.add(mapa_modulos[candidato])
            for alias in nodo.names:
                submod = f"{candidato}.{alias.name}" if candidato else alias.name
                if submod in mapa_modulos and mapa_modulos[submod] != rel:
                    destinos.add(mapa_modulos[submod])
        elif isinstance(nodo, ast.Import):
            for alias in nodo.names:
                if alias.name in mapa_modulos and mapa_modulos[alias.name] != rel:
                    destinos.add(mapa_modulos[alias.name])
    return destinos


def _imports_js(rel: str, contenido: str, conjunto_rutas: set[str]) -> set[str]:
    """Resuelve imports relativos JS/TS hacia rutas existentes del repositorio."""
    base_dir = Path(rel).parent
    destinos: set[str] = set()
    for coinc in _RE_IMPORT_JS.finditer(contenido):
        crudo = coinc.group(1)
        candidato = (base_dir / crudo).as_posix()
        # Normalizar .. y .
        partes: list[str] = []
        for p in candidato.split("/"):
            if p in ("", "."):
                continue
            if p == "..":
                if partes:
                    partes.pop()
            else:
                partes.append(p)
        norm = "/".join(partes)
        opciones = [norm] + [norm + ext for ext in EXTENSIONES_JS] + [norm + "/index.js", norm + "/index.ts"]
        for opt in opciones:
            if opt in conjunto_rutas and opt != rel:
                destinos.add(opt)
                break
    return destinos


def detectar_ciclos_imports(archivos_lineas: dict[str, list[str]]) -> list[list[str]]:
    """Detecta ciclos simples de imports internos usando DFS."""
    mapa_py: dict[str, str] = {}
    rutas_js: set[str] = set()
    for rel in archivos_lineas:
        if rel.endswith(EXTENSIONES_PYTHON):
            mapa_py[_modulo_desde_rel(rel)] = rel
        elif rel.endswith(EXTENSIONES_JS):
            rutas_js.add(rel)

    grafo: dict[str, list[str]] = {}
    for rel, lineas in sorted(archivos_lineas.items()):
        texto = "\n".join(lineas)
        if rel.endswith(EXTENSIONES_PYTHON):
            grafo[rel] = sorted(_imports_python(rel, texto, mapa_py))
        elif rel.endswith(EXTENSIONES_JS):
            grafo[rel] = sorted(_imports_js(rel, texto, rutas_js))

    ciclos: list[list[str]] = []
    vistos: set[tuple[str, ...]] = set()
    estado: dict[str, int] = {}  # 0=no, 1=en_pila, 2=cerrado
    pila: list[str] = []

    def dfs(nodo: str) -> None:
        estado[nodo] = 1
        pila.append(nodo)
        for vecino in grafo.get(nodo, ()):
            est_v = estado.get(vecino, 0)
            if est_v == 1:
                idx = pila.index(vecino)
                ciclo = pila[idx:] + [vecino]
                canon = tuple(sorted(pila[idx:]))
                if canon not in vistos:
                    vistos.add(canon)
                    ciclos.append(ciclo)
            elif est_v == 0:
                dfs(vecino)
        pila.pop()
        estado[nodo] = 2

    for nodo in sorted(grafo):
        if estado.get(nodo, 0) == 0:
            dfs(nodo)
    return ciclos


def evaluar_cohesion_entrypoint(
    rel: str,
    lineas: list[str],
    funciones: list[dict],
    cfg: dict,
) -> list[dict]:
    """Comprueba que un entrypoint/controlador no concentre lógica de negocio."""
    nombre = Path(rel).name.lower()
    entrypoints = {e.lower() for e in cfg.get("entrypoints") or ()}
    if nombre not in entrypoints:
        return []
    hallazgos = []
    max_fn = cfg["max_lineas_funcion"]
    funciones_largas = [f for f in funciones if f["lineas"] > max_fn]
    if funciones_largas:
        top = sorted(funciones_largas, key=lambda f: f["lineas"], reverse=True)[0]
        hallazgos.append({
            "archivo": rel,
            "motivo": (
                f"entrypoint con funcion extensa '{top['funcion']}' ({top['lineas']} lineas > {max_fn}); "
                "delega la logica de negocio en servicios/, comun/ o lib/"
            ),
            "lineas": len(lineas),
        })
    elif len(lineas) > cfg["max_lineas_archivo"]:
        hallazgos.append({
            "archivo": rel,
            "motivo": (
                f"entrypoint sobredimensionado ({len(lineas)} lineas > {cfg['max_lineas_archivo']}); "
                "debe limitarse a enrutar y delegar"
            ),
            "lineas": len(lineas),
        })
    return hallazgos


def sugerir_extraccion(rel: str, lineas: int, funciones: list[dict]) -> str:
    """Genera una sugerencia concreta de extracción según tipo de archivo."""
    suf = Path(rel).suffix.lower()
    if suf in EXTENSIONES_CSS:
        return f"Dividir {rel} ({lineas} lineas) en hojas modulares (base.css, layout.css, componentes.css)."
    if suf in EXTENSIONES_JS:
        return f"Extraer logica de {rel} ({lineas} lineas) a modulos dedicados en lib/ o servicios/."
    top = sorted(funciones, key=lambda f: f["lineas"], reverse=True)[:2]
    if top:
        nombres = ", ".join(f"{f['funcion']} ({f['lineas']}L)" for f in top)
        return f"Extraer responsabilidades [{nombres}] de {rel} hacia servicios/, comun/ o submodulos."
    return f"Dividir {rel} ({lineas} lineas) en modulos cohesivos por responsabilidad."


def detectar_sobrefragmentacion(
    archivos_lineas: dict[str, list[str]],
    min_lineas_utiles: int = 20,
) -> list[dict]:
    """Detecta posibles micro-archivos pasamanos (excluyendo `__init__.py`).

    Senal informativa de revision para evitar particiones artificiales por
    numero de lineas sin contrato ni responsabilidad propia.
    """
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
