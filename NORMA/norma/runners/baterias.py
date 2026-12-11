# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Ejecutor de baterias para DevTools.

Cada batería resuelve a uno o varios checks ejecutables por código
(`verificar` real con los comandos configurados, auditoria documental,
auditoria de seguridad). COMPLETAS y PUBLICACION fusionan las tres.
Las baterías sin ejecutor (DATOS, DESPLIEGUE, INTEGRACION, RENDIMIENTO,
CUMPLIMIENTO) se reportan como registradas pero no implementadas.
"""

import json

from ..analyzers.documentation import auditar_documentacion
from ..analyzers.security import auditar_seguridad
from ..core.output import build_result
from ..verificar import verificar

BATERIAS = (
    "RAPIDAS",
    "CAMBIOS",
    "CODIGO",
    "SEGURIDAD",
    "DOCUMENTACION",
    "DATOS",
    "REGRESION",
    "DESPLIEGUE",
    "INTEGRACION",
    "RENDIMIENTO",
    "COMPLETAS",
    "PUBLICACION",
    "FUNCIONALES",
    "CUMPLIMIENTO",
)

_CHECKS = {
    "CAMBIOS": ["verificar"],
    "RAPIDAS": ["verificar"],
    "CODIGO": ["verificar"],
    "REVISION": ["verificar"],
    "REGRESION": ["verificar"],
    "FUNCIONALES": ["verificar"],
    "SEGURIDAD": ["auditar_seguridad"],
    "DOCUMENTACION": ["auditar_documentacion"],
    "COMPLETAS": ["verificar", "auditar_documentacion", "auditar_seguridad"],
    "PUBLICACION": ["verificar", "auditar_documentacion", "auditar_seguridad"],
}

_EJECUTORES = {
    "verificar": verificar,
    "auditar_seguridad": auditar_seguridad,
    "auditar_documentacion": auditar_documentacion,
}

_TIPO_UNICO = {
    "verificar": "cambios",
    "auditar_seguridad": "seguridad",
    "auditar_documentacion": "documentacion",
}


def ejecutar_bateria(bateria: str, repo: str = ".") -> dict:
    nombre = bateria.strip().upper()
    checks = _CHECKS.get(nombre)
    if not checks:
        detalle = (
            "bateria registrada pero aun no implementada"
            if nombre in BATERIAS
            else "bateria no reconocida"
        )
        return build_result(
            tipo="pruebas",
            estado="error",
            resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
            incidencias=[
                {
                    "identificador": "BAT-001",
                    "tipo": "error",
                    "severidad": "error",
                    "referencia": bateria,
                    "detalle": detalle,
                }
            ],
            evidencia="bateria",
        )

    resultados = [(check, _EJECUTORES[check](repo)) for check in checks]
    resumen = {
        clave: sum(r["resumen"][clave] for _, r in resultados)
        for clave in ("verificados", "superados", "fallidos", "advertencias")
    }
    incidencias = [inc for _, r in resultados for inc in r["incidencias"]]
    if any(r["estado"] == "error" for _, r in resultados):
        estado = "error"
    elif any(r["estado"] == "incidencias" for _, r in resultados):
        estado = "incidencias"
    else:
        estado = "ok"

    if len(resultados) == 1:
        check, resultado = resultados[0]
        return build_result(
            tipo=_TIPO_UNICO[check],
            estado=estado,
            resumen=resumen,
            incidencias=incidencias,
            evidencia=resultado["evidencia"],
        )

    evidencia = json.dumps(
        {
            "bateria": nombre,
            "checks": [
                {"check": check, "tipo": r["tipo"], "estado": r["estado"]}
                for check, r in resultados
            ],
        },
        ensure_ascii=False,
    )
    return build_result(
        tipo="pruebas",
        estado=estado,
        resumen=resumen,
        incidencias=incidencias,
        evidencia=evidencia,
    )
