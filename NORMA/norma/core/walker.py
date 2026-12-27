# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Recorrido unico y reproducible de ficheros de un proyecto.

En repositorios Git se apoya en `git ls-files --cached --others
--exclude-standard -z`, de modo que respeta `.gitignore` sin recorrer
entornos virtuales, cachés ni artefactos ajenos al proyecto. Fuera de Git
(carpetas sueltas o entornos sin binario `git`) aplica un recorrido seguro
con las mismas exclusiones por defecto y una lectura basica de `.gitignore`.

Todas las auditorias y utilidades que necesitan inventariar ficheros deben
usar `listar_archivos` para garantizar un unico criterio de exclusion:
directorios por defecto (`runtime`, `binarios`, `datos`, compilaciones,
dependencias instaladas, etc.), patrones configurables en `.norma/config.json`
(`exclude_paths` y `seguridad.excluir`) y patrones explicitos de cada llamada.
"""

from __future__ import annotations

import contextvars
import fnmatch
import os
import subprocess
import threading
from contextlib import contextmanager
from pathlib import Path


class CacheSesionArchivos:
    """Caché de inventario compartible entre hilos dentro de una misma sesión."""

    def __init__(self) -> None:
        self._datos: dict = {}
        self._lock = threading.RLock()

    def obtener(self, clave):
        with self._lock:
            val = self._datos.get(clave)
            return list(val) if val is not None else None

    def guardar(self, clave, relativos: list) -> None:
        with self._lock:
            self._datos[clave] = list(relativos)


_CACHE_SESION: contextvars.ContextVar[CacheSesionArchivos | None] = contextvars.ContextVar(
    "norma_cache_archivos", default=None
)


@contextmanager
def sesion_cache_archivos():
    """Activa una cache por ejecucion para `listar_archivos` (O2 / AUD-003).

    Reentrante y compartible con hilos hijos mediante `contextvars.copy_context()`:
    evita repetir `git ls-files` o `os.walk` cuando varios auditores corren en
    paralelo sobre el mismo estado del repositorio.
    """
    actual = _CACHE_SESION.get()
    if actual is not None:
        yield actual
        return
    nueva = CacheSesionArchivos()
    marca_ctx = _CACHE_SESION.set(nueva)
    try:
        yield nueva
    finally:
        _CACHE_SESION.reset(marca_ctx)

DIRS_EXCLUIDOS_DEFECTO = frozenset({
    ".git",
    "runtime",
    "binarios",
    "datos",
    "compilaciones",
    "node_modules",
    ".venv",
    "venv",
    "env",
    "ENV",
    "site-packages",
    "__pycache__",
    "dist",
    "build",
    "target",
    ".eggs",
    "eggs",
    ".tox",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "htmlcov",
    ".cache",
    "wheels",
    "downloads",
    "parts",
})


def normalizar_rel(rel: str) -> str:
    """Normaliza una ruta relativa a separadores `/` sin prefijo `./`."""
    texto = str(rel).replace("\\", "/")
    while texto.startswith("./"):
        texto = texto[2:]
    return texto.lstrip("/")


def coincide_patron(rel: str, patron: str) -> bool:
    """Indica si una ruta relativa coincide con un patron de exclusion."""
    ruta = normalizar_rel(rel)
    limpio = str(patron).replace("\\", "/").strip()
    if not limpio:
        return False
    if limpio.endswith("/**"):
        base = limpio[:-3].rstrip("/")
        return ruta == base or ruta.startswith(base + "/")
    if limpio.endswith("/"):
        base = limpio.rstrip("/")
        return ruta == base or ruta.startswith(base + "/")
    if fnmatch.fnmatch(ruta, limpio) or fnmatch.fnmatch(ruta, limpio.rstrip("/")):
        return True
    if "/" not in limpio:
        return limpio in ruta.split("/")
    return False


def esta_excluido(rel: str, patrones) -> bool:
    """True si `rel` coincide con alguno de los patrones de exclusion."""
    return any(coincide_patron(rel, p) for p in (patrones or ()))


def _patrones_config(root: Path, config) -> list:
    """Patrones globales de infraestructura declarados en `.norma/config.json`.

    No incluye `seguridad.excluir` (AUD-001): las exclusiones específicas de
    seguridad se aplican únicamente dentro de `analyzers/security.py` para no
    cegar al resto de auditores.
    """
    if config is None:
        try:
            from .config import leer_config

            config = leer_config(root)
        except Exception:
            config = {}
    if not isinstance(config, dict):
        return []
    patrones = []
    for clave in ("exclude_paths", "rutas_excluidas"):
        valor = config.get(clave)
        if isinstance(valor, list):
            patrones.extend(p for p in valor if isinstance(p, str) and p.strip())
    return patrones


def _archivos_git(root: Path):
    """Lista relativa de ficheros vistos por Git, o None si no aplica."""
    try:
        proc = subprocess.run(
            [
                "git",
                "-C",
                str(root),
                "ls-files",
                "--cached",
                "--others",
                "--exclude-standard",
                "-z",
            ],
            capture_output=True,
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    datos = proc.stdout.decode("utf-8", errors="surrogateescape")
    return [normalizar_rel(x) for x in datos.split("\0") if x]


def _reglas_gitignore(carpeta: Path, base_rel: str) -> list:
    """Reglas basicas de un `.gitignore` local: (base, patron, negado, solo_dir, anclado)."""
    ruta = carpeta / ".gitignore"
    if not ruta.is_file():
        return []
    try:
        lineas = ruta.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return []
    reglas = []
    for linea in lineas:
        texto = linea.strip()
        if not texto or texto.startswith("#"):
            continue
        negado = texto.startswith("!")
        if negado:
            texto = texto[1:]
        if not texto:
            continue
        solo_dir = texto.endswith("/")
        texto = texto.rstrip("/")
        if not texto:
            continue
        anclado = texto.startswith("/") or "/" in texto
        texto = texto.lstrip("/")
        reglas.append((base_rel, texto, negado, solo_dir, anclado))
    return reglas


def _ignorado_por_reglas(rel: str, es_dir: bool, reglas: list) -> bool:
    ruta = normalizar_rel(rel)
    ignorado = False
    partes = ruta.split("/")
    for base, patron, negado, solo_dir, anclado in reglas:
        if base:
            if ruta != base and not ruta.startswith(base + "/"):
                continue
            sub = ruta[len(base) + 1:] if ruta.startswith(base + "/") else ""
        else:
            sub = ruta
        if not sub:
            continue
        coincide = False
        nombre = sub.rsplit("/", 1)[-1]
        if anclado:
            if fnmatch.fnmatch(sub, patron):
                coincide = True
            elif not solo_dir and any(
                fnmatch.fnmatch("/".join(partes[:i]), patron)
                for i in range(1, len(partes))
            ):
                coincide = True
            elif solo_dir and es_dir:
                coincide = fnmatch.fnmatch(sub, patron)
        else:
            if solo_dir:
                candidatos = partes[:-1] if not es_dir else partes
                coincide = any(fnmatch.fnmatch(p, patron) for p in candidatos)
                if es_dir and fnmatch.fnmatch(nombre, patron):
                    coincide = True
            else:
                coincide = fnmatch.fnmatch(nombre, patron) or fnmatch.fnmatch(
                    sub, patron
                )
        if coincide:
            ignorado = not negado
    return ignorado


def _archivos_fallback(root: Path, excluir: list, incluir_ocultos: bool) -> list:
    """Recorrido seguro sin Git que respeta exclusiones y `.gitignore`."""
    encontrados = []
    reglas_raiz = _reglas_gitignore(root, "")
    for dirpath, dirnames, filenames in os.walk(root):
        actual = Path(dirpath)
        rel_dir = normalizar_rel(actual.relative_to(root).as_posix())
        if rel_dir == ".":
            rel_dir = ""
        reglas = list(reglas_raiz)
        if rel_dir:
            reglas.extend(_reglas_gitignore(actual, rel_dir))
        visibles = []
        for nombre in sorted(dirnames):
            rel_hijo = f"{rel_dir}/{nombre}" if rel_dir else nombre
            if nombre in DIRS_EXCLUIDOS_DEFECTO:
                continue
            if not incluir_ocultos and nombre.startswith("."):
                continue
            if esta_excluido(rel_hijo, excluir):
                continue
            if _ignorado_por_reglas(rel_hijo, True, reglas):
                continue
            visibles.append(nombre)
        dirnames[:] = visibles
        for nombre in sorted(filenames):
            rel_archivo = f"{rel_dir}/{nombre}" if rel_dir else nombre
            if esta_excluido(rel_archivo, excluir):
                continue
            if _ignorado_por_reglas(rel_archivo, False, reglas):
                continue
            encontrados.append(rel_archivo)
    return encontrados


def listar_archivos(
    root,
    *,
    extensiones=None,
    excluir=(),
    usar_config: bool = True,
    config=None,
    incluir_ocultos: bool = True,
    usar_git: bool = True,
) -> list:
    """Devuelve los ficheros del proyecto ordenados por ruta relativa.

    - En Git: usa `git ls-files --cached --others --exclude-standard -z`.
    - Sin Git: recorrido seguro con `.gitignore` local y exclusiones base.
    - `extensiones`: sufijos admitidos (`.py`, `.md`, ...); None = todos.
    - `excluir`: patrones adicionales para esta llamada.
    - `usar_config`: aplica `exclude_paths` y `seguridad.excluir` de `.norma/`.
    """
    raiz = Path(root).resolve()
    if not raiz.is_dir():
        return []
    patrones = [p for p in (excluir or ()) if isinstance(p, str) and p.strip()]
    if usar_config:
        patrones.extend(_patrones_config(raiz, config))
    if isinstance(extensiones, str):
        extensiones = (extensiones,)
    exts = tuple(e.lower() for e in extensiones) if extensiones is not None else None

    cache = _CACHE_SESION.get()
    clave_cache = (str(raiz), usar_git, incluir_ocultos, tuple(patrones)) if cache is not None else None
    relativos = cache.obtener(clave_cache) if cache is not None else None
    if relativos is None:
        relativos = _archivos_git(raiz) if usar_git else None
        if relativos is None:
            relativos = _archivos_fallback(raiz, patrones, incluir_ocultos)
        if cache is not None:
            cache.guardar(clave_cache, relativos)

    resultado = []
    vistos = set()
    for rel in relativos:
        rel = normalizar_rel(rel)
        if not rel or rel in vistos:
            continue
        vistos.add(rel)
        partes = rel.split("/")
        if any(parte in DIRS_EXCLUIDOS_DEFECTO for parte in partes[:-1]):
            continue
        if not incluir_ocultos and any(parte.startswith(".") for parte in partes[:-1]):
            continue
        if esta_excluido(rel, patrones):
            continue
        if exts is not None and not any(rel.lower().endswith(ext) for ext in exts):
            continue
        ruta = raiz / rel
        if not ruta.is_file():
            continue
        resultado.append(ruta)
    resultado.sort(key=lambda p: p.relative_to(raiz).as_posix())
    return resultado


def listar_relativos(root, **kwargs) -> list:
    """Como `listar_archivos`, pero devuelve rutas relativas POSIX."""
    raiz = Path(root).resolve()
    return [
        p.relative_to(raiz).as_posix()
        for p in listar_archivos(raiz, **kwargs)
    ]
