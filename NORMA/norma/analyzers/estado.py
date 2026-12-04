# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Analizador de estado del repositorio para DevTools."""

from pathlib import Path

from ..core.output import build_result

TIPO = "estado"


def _run_git(repo, args):
    import subprocess

    try:
        return subprocess.run(
            ["git", "-C", str(repo)] + args,
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, returncode=1, stdout="", stderr="timeout")


def _resumen(total, fallidos=0, advertencias=0):
    return {
        "verificados": total,
        "superados": max(total - fallidos, 0),
        "fallidos": fallidos,
        "advertencias": advertencias,
    }


def estado(repo: str = ".") -> dict:
    root = Path(repo).resolve()
    status = _run_git(root, ["status", "--porcelain"])
    if status.returncode != 0:
        return build_result(
            tipo=TIPO,
            estado="error",
            resumen=_resumen(0),
            incidencias=[
                {
                    "identificador": "GIT-001",
                    "tipo": TIPO,
                    "severidad": "error",
                    "referencia": "git",
                    "detalle": "no se pudo leer el estado git",
                }
            ],
            evidencia="git status",
        )

    rama = "desconocida"
    revision = _run_git(root, ["rev-parse", "--abbrev-ref", "HEAD"])
    if revision.returncode == 0:
        rama = revision.stdout.strip() or "desconocida"

    cambios = []
    sin_agregar = []
    for line in status.stdout.splitlines():
        if not line.strip():
            continue
        xy = line[:2]
        path = line[3:].strip()
        if xy.startswith("??"):
            sin_agregar.append(path)
        elif xy.startswith("D"):
            cambios.append(path)
        else:
            cambios.append(path)

    total = len(cambios) + len(sin_agregar)
    incidencias = []
    if cambios:
        incidencias.append(
            {
                "identificador": "EST-001",
                "tipo": TIPO,
                "severidad": "advertencia",
                "referencia": "git status",
                "detalle": f"{len(cambios)} cambio{'s' if len(cambios) != 1 else ''} sin commitear",
            }
        )

    return build_result(
        tipo=TIPO,
        estado="incidencias" if incidencias else "ok",
        resumen=_resumen(total, advertencias=len(sin_agregar)),
        incidencias=incidencias,
        evidencia=f"git: {rama}",
    )
