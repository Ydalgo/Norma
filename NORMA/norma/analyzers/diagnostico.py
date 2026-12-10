# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Analizador de errores y logs para DevTools."""

import re
from pathlib import Path

from ..core.output import build_result

TIPO = "diagnostico"

_PATRON_ERROR = re.compile(r"(\w*(?:Error|ERROR|Exception|FAIL|Traceback)\w*)")


def _leer_lineas(ruta: Path):
    return [l for l in ruta.read_text(encoding="utf-8", errors="ignore").splitlines() if l.strip()]


def _extraer_errores(ruta: Path):
    errores = []
    vistas = {}
    for linea in _leer_lineas(ruta):
        if not _PATRON_ERROR.search(linea):
            continue
        clave = linea.strip()
        if clave in vistas:
            continue
        vistas[clave] = True
        errores.append(
            {
                "identificador": f"ERR-{len(errores) + 1:03d}",
                "tipo": TIPO,
                "severidad": "error",
                "referencia": _extraer_referencia(linea),
                "detalle": linea.strip(),
            }
        )
    return errores


def _extraer_referencia(linea: str):
    coincidencia = re.match(r"(.+?):(\d+):", linea)
    if coincidencia:
        return f"{coincidencia.group(1)}:{coincidencia.group(2)}"
    return "log"


def diagnosticar(log: str, repo: str = ".") -> dict:
    """Analiza un fichero de log y emite el esquema v1."""

    ruta = Path(log)
    if not ruta.exists():
        return build_result(
            tipo=TIPO,
            estado="error",
            resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
            incidencias=[
                {
                    "identificador": "LOG-001",
                    "tipo": TIPO,
                    "severidad": "error",
                    "referencia": str(ruta),
                    "detalle": "archivo de log no encontrado",
                }
            ],
            evidencia="log",
        )

    errores = _extraer_errores(ruta)
    estado = "ok" if not errores else "incidencias"
    return build_result(
        tipo=TIPO,
        estado=estado,
        resumen={
            "verificados": len(errores),
            "superados": 0,
            "fallidos": len(errores),
            "advertencias": 0,
        },
        incidencias=errores,
        evidencia=str(ruta),
    )
