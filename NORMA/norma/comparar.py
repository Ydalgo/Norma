# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Comparador de cambios para DevTools."""

from pathlib import Path

from .core.output import build_result

TIPO = "comparacion"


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


def comparar(repo: str = ".", base: str = "HEAD", head: str = "HEAD") -> dict:
    root = Path(repo).resolve()
    diff = _run_git(root, ["diff", "--name-status", str(base), str(head)])
    if diff.returncode != 0:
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
                    "detalle": "no se pudo comparar los cambios con git",
                }
            ],
            evidencia=f"git diff {base} {head}",
        )

    lineas = [l for l in diff.stdout.splitlines() if l.strip()]
    cambios = []
    fallidos = 0
    advertencias = 0

    for linea in lineas:
        campos = linea.split("\t")
        estado_cambio = campos[0]
        ruta = campos[-1]
        severidad = "error" if estado_cambio.startswith("D") else "advertencia"
        if severidad == "error":
            fallidos += 1
        else:
            advertencias += 1
        cambios.append(
            {
                "identificador": f"CMP-{len(cambios) + 1:03d}",
                "tipo": TIPO,
                "severidad": severidad,
                "referencia": ruta,
                "detalle": f"cambio: {estado_cambio}",
            }
        )

    total = len(cambios)
    return build_result(
        tipo=TIPO,
        estado="ok" if total == 0 else "incidencias",
        resumen=_resumen(total, fallidos=fallidos, advertencias=advertencias),
        incidencias=cambios,
        evidencia=f"git diff {base} {head}",
    )
