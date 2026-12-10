# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Ejecutor de baterias para DevTools."""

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
    "COMPLETAS",
    "PUBLICACION",
    "FUNCIONALES",
)


def _resolver_check(bateria: str):
    nombre = bateria.strip().upper()
    if nombre in ("CAMBIOS", "RAPIDAS", "CODIGO", "REVISION"):
        return ("verificar", "cambios")
    if nombre in ("SEGURIDAD",):
        return ("auditar_seguridad", "seguridad")
    if nombre in ("DOCUMENTACION",):
        return ("auditar_documentacion", "documentacion")
    if nombre in ("REGRESION", "FUNCIONALES"):
        return ("verificar", "cambios")
    if nombre in ("COMPLETAS", "PUBLICACION"):
        return ("verificar", "cambios")
    return (None, None)


def ejecutar_bateria(bateria: str, repo: str = ".") -> dict:
    check, subtipo = _resolver_check(bateria)
    if check is None:
        if bateria.strip().upper() in BATERIAS:
            detalle = "bateria registrada pero aun no implementada"
        else:
            detalle = "bateria no reconocida"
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

    if check == "verificar":
        resultado = verificar(repo)
    elif check == "auditar_seguridad":
        resultado = auditar_seguridad(repo)
    elif check == "auditar_documentacion":
        resultado = auditar_documentacion(repo)
    else:
        resultado = verificar(repo)

    if subtipo == "cambios":
        tipo = "cambios"
    elif subtipo == "seguridad":
        tipo = "seguridad"
    else:
        tipo = "documentacion"

    return build_result(
        tipo=tipo,
        estado=resultado["estado"],
        resumen=dict(resultado["resumen"]),
        incidencias=list(resultado["incidencias"]),
        evidencia=resultado["evidencia"],
    )
