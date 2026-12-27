# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Comparador de cambios para DevTools."""

from pathlib import Path

from .core.git import run_git as _run_git
from .core.output import build_result

TIPO = "comparacion"


def _resumen(total, fallidos=0, advertencias=0):
    return {
        "verificados": total,
        "superados": max(total - fallidos, 0),
        "fallidos": fallidos,
        "advertencias": advertencias,
    }


def _ref_valida(ref: object) -> bool:
    texto = str(ref or "").strip()
    return bool(texto) and not texto.startswith("-") and "\x00" not in texto


def comparar(repo: str = ".", base: str = "HEAD", head: str = "HEAD") -> dict:
    root = Path(repo).resolve()
    base_str = str(base or "").strip()
    head_str = str(head or "").strip()
    if not _ref_valida(base_str) or not _ref_valida(head_str):
        return build_result(
            tipo=TIPO,
            estado="error",
            resumen=_resumen(0, fallidos=1),
            incidencias=[
                {
                    "identificador": "GIT-002",
                    "tipo": TIPO,
                    "severidad": "error",
                    "referencia": "git",
                    "detalle": "referencia git invalida: no puede estar vacia ni empezar por '-'",
                }
            ],
            evidencia="git diff (referencia rechazada)",
        )
    diff = _run_git(root, ["diff", "--name-status", base_str, head_str, "--"])
    if diff.returncode != 0:
        return build_result(
            tipo=TIPO,
            estado="error",
            resumen=_resumen(0, fallidos=1),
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

    lineas = [linea for linea in diff.stdout.splitlines() if linea.strip()]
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
