# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Auditoria de seguridad para DevTools."""

import re
from pathlib import Path

from ..core.output import build_result

TIPO = "seguridad"

_PATRONES_SECRETOS = [
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"api[_-]?key"),
    re.compile(r"(password|passwd|secret|token)\s*[:=]\s*\S+"),
]


def _es_texto(path: Path) -> bool:
    return path.suffix.lower() in (
        ".md",
        ".py",
        ".toml",
        ".json",
        ".yaml",
        ".yml",
        ".txt",
        ".sh",
        ".ps1",
        ".cfg",
        ".ini",
    )


def auditar_seguridad(root: str = ".") -> dict:
    root = Path(root).resolve()
    incidencias = []
    secretos = 0

    for ruta in sorted(root.rglob("*")):
        if ".git" in ruta.parts:
            continue
        if not ruta.is_file() or not _es_texto(ruta):
            continue
        contenido = ruta.read_text(encoding="utf-8", errors="ignore")
        for patron in _PATRONES_SECRETOS:
            for coincidencia in patron.finditer(contenido):
                secretos += 1
                incidencias.append(
                    {
                        "identificador": f"SEC-{len(incidencias) + 1:03d}",
                        "tipo": TIPO,
                        "severidad": "error",
                        "referencia": str(ruta),
                        "detalle": f"se detecto un secreto: {coincidencia.group(0)[:60]}",
                    }
                )

    total = len(incidencias)
    return build_result(
        tipo=TIPO,
        estado="ok" if total == 0 else "incidencias",
        resumen={
            "verificados": secretos,
            "superados": 0 if total else 1,
            "fallidos": total,
            "advertencias": 0,
        },
        incidencias=incidencias,
        evidencia="informe: auditoria de seguridad",
    )
