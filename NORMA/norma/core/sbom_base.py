# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Tipos, catalogo y utilidades compartidas del SBOM (SEC-SUP).

Los usa `norma.core.sbom` (nucleo) y los analizadores por ecosistema
(`norma.core.sbom_py`, `norma.core.sbom_npm`).
"""

from __future__ import annotations

import fnmatch
import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

SPDX_VERSION = "SPDX-2.3"
SBOM_NOMBRES = ("sbom.spdx.json", "SBOM.spdx.json")
MAX_FICHERO = 10 * 1024 * 1024

# Catalogo explicito por ecosistema: manifiesto(s) y lockfile(s) propios.
# `implementado: False` = catalogado pero sin analizador en esta version:
# el descubrimiento lo declara no verificable, nunca lo ignora en silencio.
CATALOGO = {
    "python": {
        "manifiestos": ("pyproject.toml", "requirements*.txt", "Pipfile", "setup.cfg", "setup.py"),
        "locks": ("poetry.lock", "uv.lock", "Pipfile.lock"),
        "implementado": True,
    },
    "npm": {
        "manifiestos": ("package.json",),
        "locks": ("package-lock.json", "yarn.lock", "pnpm-lock.yaml"),
        "implementado": True,
    },
    "cargo": {"manifiestos": ("Cargo.toml",), "locks": ("Cargo.lock",), "implementado": False},
    "go": {"manifiestos": ("go.mod",), "locks": ("go.sum",), "implementado": False},
    "maven": {"manifiestos": ("pom.xml",), "locks": (), "implementado": False},
    "nuget": {
        "manifiestos": ("*.csproj", "packages.config"),
        "locks": ("packages.lock.json",),
        "implementado": False,
    },
    "composer": {
        "manifiestos": ("composer.json",),
        "locks": ("composer.lock",),
        "implementado": False,
    },
    "rubygems": {"manifiestos": ("Gemfile",), "locks": ("Gemfile.lock",), "implementado": False},
}

LOCKS_NO_ANALIZADOS = ("yarn.lock", "pnpm-lock.yaml")

# Directorios que nunca contienen dependencias del proyecto (entornos,
# artefactos y caches). Los directorios ocultos (`.git`, etc.) tambien
# se excluyen en el recorrido.
DIR_EXCLUIDOS = frozenset({
    "__pycache__", "node_modules", ".venv", "venv", "env", "ENV",
    ".tox", ".mypy_cache", ".pytest_cache", ".ruff_cache",
    "dist", "build", "target", ".eggs", "htmlcov", "site-packages",
})


@dataclass
class Dependencia:
    ecosistema: str
    nombre: str  # ya normalizado segun el ecosistema
    especificador: str = ""
    alcance: str = "runtime"  # runtime | desarrollo | construccion
    origen: str = ""
    extras: tuple = ()
    marcador: str = ""
    hash_declarado: str = ""
    local_rel: str | None = None  # ruta relativa si es dependencia local del arbol
    local_fuera: bool = False  # local pero fuera del arbol analizado


@dataclass
class Resuelta:
    ecosistema: str
    nombre: str
    version: str
    origen: str = ""
    url: str = ""
    directa: bool = False


@dataclass
class Hallazgo:
    severidad: str  # "error" | "advertencia"
    referencia: str
    detalle: str


@dataclass
class Descubrimiento:
    dependencias: list = field(default_factory=list)
    resueltas: dict = field(default_factory=dict)
    hallazgos: list = field(default_factory=list)
    ficheros: list = field(default_factory=list)  # relativos analizados (manifiestos+locks)
    manifiesto_impl: int = 0
    no_soportados: list = field(default_factory=list)  # (ecosistema, ruta relativa)
    raiz_paquete: dict = field(default_factory=dict)


def _slug(texto: str) -> str:
    limpio = re.sub(r"[^A-Za-z0-9._-]+", "-", texto).strip("-.")
    return limpio or "sin-nombre"


def _norm_python(nombre: str) -> str:
    return re.sub(r"[-_.]+", "-", nombre).lower()


def _norm_npm(nombre: str) -> str:
    return nombre.strip()


def _excluido(rel: str, patrones) -> bool:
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


def _sha256(ruta: Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def _leer(ruta: Path, rel: str, desc: Descubrimiento) -> str | None:
    try:
        if ruta.stat().st_size > MAX_FICHERO:
            desc.hallazgos.append(Hallazgo(
                "advertencia", rel,
                "manifiesto/lockfile omitido por tamano (>10 MB); no verificable"))
            return None
        return ruta.read_text(encoding="utf-8", errors="ignore")
    except OSError as exc:
        desc.hallazgos.append(Hallazgo(
            "advertencia", rel, f"no se pudo leer el fichero: {exc}"))
        return None


def _local(raiz: Path, base: Path, destino: str):
    """Resuelve una ruta local; devuelve (relativa al arbol, fuera)."""
    destino = destino.strip()
    destino = destino.removeprefix("file:")
    destino = destino.split("#", 1)[0].strip()
    candidato = (base / destino).resolve()
    try:
        rel = candidato.relative_to(raiz).as_posix()
    except ValueError:
        return None, True
    return rel, False


