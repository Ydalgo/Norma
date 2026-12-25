# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Preparador de entrega para DevTools."""

from ..analyzers.documentation import auditar_documentacion
from ..analyzers.security import auditar_seguridad
from ..core.output import build_result
from ..core.walker import sesion_cache_archivos
from ..verificar import verificar

TIPO = "preparacion"


def preparar_entrega(repo: str = ".") -> dict:
    with sesion_cache_archivos():
        checks = [
            ("verificar", verificar(repo)),
            ("documentacion", auditar_documentacion(repo)),
            ("seguridad", auditar_seguridad(repo)),
        ]

    incidencias = []
    fallos = 0
    advertencias = 0

    for nombre, resultado in checks:
        if resultado.get("estado") == "error":
            fallos += 1
            incidencias.append(
                {
                    "identificador": f"ENT-{len(incidencias) + 1:03d}",
                    "tipo": TIPO,
                    "severidad": "error",
                    "referencia": nombre,
                    "detalle": f"check fallo: {resultado.get('estado')}",
                }
            )
            continue

        if resultado.get("estado") == "incidencias":
            errores_check = [
                inc
                for inc in resultado.get("incidencias") or []
                if inc.get("severidad") == "error"
            ]
            incidencias.extend(resultado.get("incidencias") or [])
            if errores_check:
                fallos += 1
            else:
                advertencias += 1

    verificados = len(checks)
    return build_result(
        tipo=TIPO,
        estado="ok" if fallos == 0 else "incidencias",
        resumen={
            "verificados": verificados,
            "superados": max(verificados - fallos, 0),
            "fallidos": fallos,
            "advertencias": advertencias,
        },
        incidencias=incidencias,
        evidencia="informe: preparacion de entrega",
    )
