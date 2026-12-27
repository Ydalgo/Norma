# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Detección y ejecución opt-in de herramientas DEV-TOOL por lenguaje (`P1-6`)."""

from __future__ import annotations

import shutil
from pathlib import Path

from .comandos import ejecutar_comandos, limite_timeout

HERRAMIENTAS_POR_LENGUAJE: dict[str, tuple[str, ...]] = {
    "python": ("ruff", "mypy", "pytest"),
    "typescript": ("tsc", "eslint", "prettier"),
    "javascript": ("eslint", "prettier", "node"),
    "rust": ("cargo",),
    "c": ("clang-tidy", "clang-format"),
    "cpp": ("clang-tidy", "clang-format"),
    "csharp": ("dotnet",),
    "java": ("checkstyle", "spotbugs"),
    "go": ("go", "staticcheck"),
    "php": ("phpstan", "php-cs-fixer"),
    "sql": ("sqlfluff",),
    "html": ("html5validator",),
    "css": ("stylelint",),
    "shell": ("shellcheck",),
}

# Comandos seguros de solo lectura (sin shell) para ejecución opt-in `verificar.dev_tools`.
COMANDOS_DEV_TOOL: dict[str, list[str]] = {
    "ruff": ["ruff", "check", "."],
    "mypy": ["mypy", "."],
    "tsc": ["tsc", "--noEmit"],
    "eslint": ["eslint", "."],
    "cargo": ["cargo", "clippy", "--", "-D", "warnings"],
    "go": ["go", "vet", "./..."],
    "sqlfluff": ["sqlfluff", "lint", "."],
    "stylelint": ["stylelint", "**/*.css"],
}

_CODIGOS_DEV_TOOL = {
    "invalido": "DEV-TOOL-001",
    "timeout": "DEV-TOOL-002",
    "noejecutable": "DEV-TOOL-003",
    "fallo": "DEV-TOOL-004",
}


def detectar_herramientas_dev(tecnologias: list[str] | tuple[str, ...]) -> list[dict]:
    """Informa qué herramientas DEV-TOOL están disponibles para cada tecnología."""
    salida: list[dict] = []
    vistas: set[str] = set()
    for raw in tecnologias or ():
        tec = str(raw).strip().lower()
        if not tec or tec in vistas:
            continue
        vistas.add(tec)
        herramientas = HERRAMIENTAS_POR_LENGUAJE.get(tec)
        if not herramientas:
            continue
        disponibles = [h for h in herramientas if shutil.which(h) is not None]
        ausentes = [h for h in herramientas if h not in disponibles]
        salida.append({
            "tecnologia": tec,
            "disponibles": disponibles,
            "ausentes": ausentes,
        })
    return salida


def ejecutar_herramientas_dev(
    root: Path,
    tecnologias: list[str] | tuple[str, ...],
    dev_tools_cfg,
    *,
    timeout: int = 120,
) -> tuple[list[dict], list[dict], int, int]:
    """Ejecuta herramientas DEV-TOOL solo si está habilitado (`True` o lista explícita).

    Devuelve `(ejecutados, incidencias, fallos, superados)`.
    """
    if not dev_tools_cfg:
        return [], [], 0, 0
    if isinstance(dev_tools_cfg, list):
        candidatas = [str(h).strip().lower() for h in dev_tools_cfg if str(h).strip()]
    elif dev_tools_cfg is True:
        candidatas = []
        for item in detectar_herramientas_dev(tecnologias):
            for h in item["disponibles"]:
                if h not in candidatas:
                    candidatas.append(h)
    else:
        return [], [], 0, 0

    comandos = [
        list(COMANDOS_DEV_TOOL[h])
        for h in candidatas
        if h in COMANDOS_DEV_TOOL and shutil.which(h) is not None
    ]
    if not comandos:
        return [], [], 0, 0
    return ejecutar_comandos(
        comandos,
        root,
        limite_timeout(timeout),
        codigos=_CODIGOS_DEV_TOOL,
        tipo_incidencia="verificacion",
    )
