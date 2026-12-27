# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Verificadores deterministas de infraestructura, shell, SQL, CORS y licencias (F5.5).

Cubre controles antes solo documentados en `TECNOLOGIAS/` y `UNIVERSALES/`
sin añadir dependencias externas.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from ..core.config import exclude_paths, leer_config
from ..core.output import build_result
from ..core.walker import listar_archivos

_RE_FROM_LATEST = re.compile(r"^\s*FROM\s+\S+:latest(?:\s|$)", re.IGNORECASE | re.MULTILINE)
_RE_USER_ROOT = re.compile(r"^\s*USER\s+root\s*$", re.IGNORECASE | re.MULTILINE)
_RE_USER_ANY = re.compile(r"^\s*USER\s+\S+", re.IGNORECASE | re.MULTILINE)
_RE_SET_STRICT = re.compile(r"\bset\s+-[a-zA-Z]*e[a-zA-Z]*\b")
_RE_CORS_WILDCARD = re.compile(
    r"(?:Access-Control-Allow-Origin['\"]?\s*[:=]\s*['\"]\*['\"]|allow_origins\s*=\s*\[\s*['\"]\*['\"]\s*\])",
    re.IGNORECASE,
)
_RE_SQL_FSTRING = re.compile(
    r"""f['"](?:\s*(?:SELECT|INSERT|UPDATE|DELETE)\b[^'"]*\{)""",
    re.IGNORECASE,
)


def _inc(ident: str, sev: str, ref: str, detalle: str) -> dict[str, str]:
    return {"identificador": ident, "tipo": "infraestructura", "severidad": sev, "referencia": ref, "detalle": detalle}


def _revisar_dockerfile(rel: str, texto: str) -> list[dict[str, str]]:
    hallazgos: list[dict[str, str]] = []
    if _RE_FROM_LATEST.search(texto):
        hallazgos.append(_inc("DKR-002", "advertencia", rel, "imagen base usa etiqueta :latest; fija version o digest"))
    if _RE_USER_ROOT.search(texto):
        hallazgos.append(_inc("DKR-001", "error", rel, "contenedor ejecutado como USER root"))
    elif not _RE_USER_ANY.search(texto):
        hallazgos.append(_inc("DKR-001", "advertencia", rel, "Dockerfile sin directiva USER no-root explicita"))
    return hallazgos


def _revisar_archivo(rel: str, nombre: str, texto: str) -> list[dict[str, str]]:
    hallazgos: list[dict[str, str]] = []
    lower_name = nombre.lower()
    if lower_name == "dockerfile" or lower_name.startswith("dockerfile."):
        hallazgos.extend(_revisar_dockerfile(rel, texto))
    if lower_name.endswith(".sh") and not _RE_SET_STRICT.search(texto):
        hallazgos.append(_inc("SHL-001", "advertencia", rel, "script shell sin 'set -e' / 'set -euo pipefail'"))
    if lower_name.endswith((".py", ".js", ".ts", ".java", ".php", ".go", ".rb")):
        if _RE_CORS_WILDCARD.search(texto):
            hallazgos.append(_inc("CORS-001", "advertencia", rel, "CORS permisivo con comodin '*'"))
    if lower_name.endswith(".py") and _RE_SQL_FSTRING.search(texto):
        hallazgos.append(_inc("SQL-001", "advertencia", rel, "consulta SQL con f-string; confirmar allowlist para identificadores y parametros '?' para valores"))
    return hallazgos


def auditar_infraestructura(repo: str | Path = ".") -> dict[str, Any]:
    """Ejecuta controles deterministas de Docker, shell, SQL, CORS y licencias."""
    root = Path(repo).resolve()
    if not root.is_dir():
        return build_result(
            tipo="seguridad", estado="error",
            resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
            incidencias=[_inc("INF-000", "error", str(root), "repositorio no encontrado")],
            evidencia={},
        )
    cfg = leer_config(root)
    excl = exclude_paths(cfg)
    incidencias: list[dict[str, str]] = []
    verificados = 0

    for ruta in listar_archivos(root, excluir=excl):
        rel = ruta.relative_to(root).as_posix()
        try:
            texto = ruta.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        verificados += 1
        incidencias.extend(_revisar_archivo(rel, ruta.name, texto))

    if (root / "LICENSE").is_file() and not (root / "REUSE.toml").is_file() and not (root / "NOTICE").is_file():
        incidencias.append(_inc("LIC-COH-001", "advertencia", "LICENSE", "LICENSE sin REUSE.toml ni NOTICE de atribucion"))

    fallidos = sum(1 for i in incidencias if i["severidad"] == "error")
    advertencias = sum(1 for i in incidencias if i["severidad"] == "advertencia")
    return build_result(
        tipo="seguridad",
        estado="error" if fallidos else ("incidencias" if advertencias else "ok"),
        resumen={"verificados": verificados, "superados": max(0, verificados - fallidos), "fallidos": fallidos, "advertencias": advertencias},
        incidencias=incidencias,
        evidencia={"controles": ["DKR-001", "DKR-002", "SHL-001", "CORS-001", "SQL-001", "LIC-COH-001"]},
    )
