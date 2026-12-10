# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Analizador de cambios basico para DevTools."""

import json

from ..core.git import run_git as _run_git
from ..core.output import build_result

TIPO = "cambios"


def _resumen(total, fallidos=0, advertencias=0):
    return {
        "verificados": total,
        "superados": max(total - fallidos, 0),
        "fallidos": fallidos,
        "advertencias": advertencias,
    }


def analyze(repo: str = ".") -> dict:
    status = _run_git(repo, ["status", "--porcelain"])
    if status.returncode != 0:
        return build_result(
            tipo=TIPO,
            estado="error",
            resumen=_resumen(0, fallidos=1),
            incidencias=[
                {
                    "identificador": "GIT-001",
                    "tipo": "error",
                    "severidad": "error",
                    "referencia": "git",
                    "detalle": "no se pudo leer el estado git",
                }
            ],
            evidencia="git status",
        )

    modificados = []
    anadidos = []
    eliminados = []
    for line in status.stdout.splitlines():
        if not line.strip():
            continue
        xy = line[:2]
        path = line[3:].strip()
        if xy.startswith("A"):
            anadidos.append(path)
        elif xy.startswith("D"):
            eliminados.append(path)
        else:
            modificados.append(path)

    total = len(modificados) + len(anadidos) + len(eliminados)
    return build_result(
        tipo=TIPO,
        estado="ok",
        resumen=_resumen(total),
        incidencias=[],
        evidencia=json.dumps(
            {"modificados": modificados, "anadidos": anadidos, "eliminados": eliminados},
            ensure_ascii=False,
        ),
    )
