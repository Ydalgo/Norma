# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Generador determinista de contratos previos (`norma preflight`, shift-left).

No reescribe el prompt humano: dada una intencion de tarea y/o rutas previstas,
emite una lista corta y cerrada de reglas verificables con su ID (0-8 lineas),
o `[]` cuando la tarea es trivial (coste de contexto casi cero).
"""

from __future__ import annotations

import re
from pathlib import Path

from ..contexto import _coincide, _nivel_sugerido
from .output import build_result

TIPO = "preflight"

_RE_TRIVIAL = re.compile(
    r"\b(typo|errata|ortograf|comentario|comment|espaciado|whitespace|formato menor|texto menor)\b",
    re.IGNORECASE,
)

# Reglas concisas de 1 linea: (id, triggers, regla, check_sugerido)
_REGLAS_PREFLIGHT: tuple[tuple[str, tuple[str, ...], str, str], ...] = (
    (
        "PY-ARQ-02",
        (".py", "cli.py", "server.py", "main.py"),
        "Mantener entrypoints delgados; delegar logica en modulos cohesivos.",
        "norma auditar arquitectura",
    ),
    (
        "PY-ERR-01",
        (".py",),
        "Capturar excepciones especificas; prohibido except desnudo o silencioso.",
        "ruff check",
    ),
    (
        "PY-PRU-01",
        (".py",),
        "Todo modulo nuevo requiere prueba unitaria o de contrato en tests/.",
        "pytest",
    ),
    (
        "TS-TIP-01",
        (".ts", ".tsx", ".mts", ".cts"),
        "Contratos publicos tipados sin 'any' y validacion de datos externos en frontera.",
        "tsc --noEmit",
    ),
    (
        "JS-ERR-01",
        (".js", ".jsx", ".mjs", ".cjs"),
        "Sin promesas sueltas ni catch vacios; evitar innerHTML no confiable.",
        "node --check",
    ),
    (
        "RS-ERR-01",
        (".rs",),
        "Usar Result/? en produccion; evitar unwrap() y justificar todo unsafe con SAFETY.",
        "cargo clippy",
    ),
    (
        "SQL-SEG-01",
        (".sql",),
        "Solo consultas parametrizadas; migraciones incrementales e inmutables.",
        "norma auditar seguridad",
    ),
    (
        "HTML-SEG-01",
        (".html", ".htm"),
        "Semantica nativa, accesibilidad (<label>, lang, alt) y sin HTML crudo inseguro.",
        "norma auditar documentacion",
    ),
    (
        "CSS-MOD-01",
        (".css",),
        "Organizar por capas (@layer), usar tokens CSS y evitar !important.",
        "stylelint",
    ),
    (
        "SH-ERR-01",
        (".sh", ".bash"),
        "Usar set -euo pipefail, entrecomillar expansiones y evitar eval dinamico.",
        "shellcheck",
    ),
    (
        "SEC-001",
        (
            "auth", "token", "secret", "secreto", "password", "passwd",
            "cripto", "crypto", "key", "pem", "cert", "credential", "session",
        ),
        "Cero secretos en codigo/docs; validar rutas contra path traversal y evitar cripto debil.",
        "norma auditar seguridad",
    ),
    (
        "DOC-TEC-001",
        ("docs/", "readme", "arquitectura", "adr"),
        "No afirmar certificaciones sin evidencia; mantener actualizado docs/DOCUMENTO_TECNICO_LOCAL.md.",
        "norma auditar documentacion",
    ),
)

_PALABRAS_DOMINIO: tuple[tuple[str, str], ...] = (
    ("python", ".py"),
    ("typescript", ".ts"),
    ("javascript", ".js"),
    ("rust", ".rs"),
    ("sql", ".sql"),
    ("migracion", ".sql"),
    ("html", ".html"),
    ("css", ".css"),
    ("bash", ".sh"),
    ("shell", ".sh"),
    ("auth", "auth"),
    ("seguridad", "secret"),
    ("token", "token"),
    ("clave", "key"),
    ("cripto", "crypto"),
    ("documento", "docs/"),
    ("roadmap", "docs/"),
)


def _rutas_efectivas(tarea: str, archivos: list[str] | tuple[str, ...] | None) -> list[str]:
    rutas = [str(a).strip() for a in (archivos or ()) if str(a).strip()]
    if rutas:
        return rutas
    baja = tarea.lower()
    inferidas: list[str] = []
    for palabra, pista in _PALABRAS_DOMINIO:
        if palabra in baja and pista not in inferidas:
            inferidas.append(pista)
    return inferidas


def _es_trivial(tarea: str, archivos: list[str] | tuple[str, ...] | None) -> bool:
    if archivos:
        return False
    texto = tarea.strip()
    if not texto:
        return False
    if _RE_TRIVIAL.search(texto) and not _rutas_efectivas(texto, None):
        return True
    return False


def generar_preflight(
    repo: str = ".",
    *,
    tarea: str = "",
    archivos: list[str] | tuple[str, ...] | None = None,
    max_reglas: int = 8,
) -> dict:
    """Emite un contrato previo corto y cerrado (`norma/v1`, tipo `preflight`)."""
    root = Path(repo).resolve()
    if not root.is_dir():
        return build_result(
            tipo=TIPO,
            estado="error",
            resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
            incidencias=[
                {
                    "identificador": "PRE-001",
                    "tipo": TIPO,
                    "severidad": "error",
                    "referencia": str(repo),
                    "detalle": "repositorio no encontrado",
                }
            ],
            evidencia={"reglas": [], "checks": []},
        )

    if _es_trivial(tarea, archivos):
        return build_result(
            tipo=TIPO,
            estado="ok",
            resumen={"verificados": 0, "superados": 0, "fallidos": 0, "advertencias": 0},
            incidencias=[],
            evidencia={
                "trivial": True,
                "fast_path": True,
                "flujo": "unico",
                "nivel_sugerido": "minimo",
                "reglas": [],
                "checks": [],
            },
        )

    rutas = _rutas_efectivas(tarea, archivos)
    limite = max(1, min(int(max_reglas), 12))
    seleccionadas: list[dict[str, str]] = []
    checks: list[str] = []

    for rid, triggers, texto, check in _REGLAS_PREFLIGHT:
        if len(seleccionadas) >= limite:
            break
        if any(_coincide(r, triggers) for r in rutas):
            seleccionadas.append({"id": rid, "regla": texto})
            if check not in checks:
                checks.append(check)

    nivel = _nivel_sugerido(rutas)
    ids_activos = {r["id"] for r in seleccionadas}
    bloqueos_fast_path = {"SEC-001", "SQL-SEG-01", "DOC-TEC-001"}
    fast_path = (
        len(rutas) <= 2
        and nivel != "critico"
        and not (ids_activos & bloqueos_fast_path)
    )
    return build_result(
        tipo=TIPO,
        estado="ok",
        resumen={
            "verificados": len(seleccionadas),
            "superados": len(seleccionadas),
            "fallidos": 0,
            "advertencias": 0,
        },
        incidencias=[],
        evidencia={
            "trivial": False,
            "fast_path": fast_path,
            "flujo": "unico" if fast_path else "separado",
            "nivel_sugerido": nivel,
            "reglas": seleccionadas,
            "checks": checks,
        },
    )
