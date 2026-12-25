# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Analizador de errores y logs en streaming con agrupacion por tipo (O4)."""

import re
from pathlib import Path

from ..core.output import build_result

TIPO = "diagnostico"

_PATRON_ERROR = re.compile(r"(\w*(?:Error|ERROR|Exception|FAIL|Traceback)\w*)")


def _extraer_referencia(linea: str) -> str:
    coincidencia = re.match(r"(.+?):(\d+):", linea)
    if coincidencia:
        return f"{coincidencia.group(1)}:{coincidencia.group(2)}"
    return "log"


def _extraer_errores_streaming(ruta: Path) -> tuple[list, dict, int]:
    """Recorre el log linea a linea sin cargarlo completo en memoria."""
    errores = []
    vistas = set()
    grupos: dict[str, int] = {}
    lineas_procesadas = 0

    with ruta.open("r", encoding="utf-8", errors="ignore") as fh:
        for bruta in fh:
            linea = bruta.strip()
            if not linea:
                continue
            lineas_procesadas += 1
            coincidencia = _PATRON_ERROR.search(linea)
            if not coincidencia:
                continue
            tipo_error = coincidencia.group(1)
            grupos[tipo_error] = grupos.get(tipo_error, 0) + 1
            if linea in vistas:
                continue
            vistas.add(linea)
            errores.append(
                {
                    "identificador": f"ERR-{len(errores) + 1:03d}",
                    "tipo": TIPO,
                    "severidad": "error",
                    "referencia": _extraer_referencia(linea),
                    "detalle": linea,
                }
            )
    return errores, grupos, lineas_procesadas


def diagnosticar(log: str, repo: str = ".") -> dict:
    """Analiza un fichero de log en streaming y emite el esquema v1."""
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

    errores, grupos, lineas_procesadas = _extraer_errores_streaming(ruta)
    grupos_ordenados = [
        {"tipo": tipo, "cantidad": cantidad}
        for tipo, cantidad in sorted(grupos.items(), key=lambda item: (-item[1], item[0]))
    ]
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
        evidencia={
            "archivo": ruta.name,
            "lineas_procesadas": lineas_procesadas,
            "grupos_por_tipo": grupos_ordenados,
        },
    )
