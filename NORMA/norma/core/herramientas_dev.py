# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Detección determinista de herramientas DEV-TOOL por lenguaje."""

from __future__ import annotations

import shutil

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
