# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Formateadores de salida v1 para comandos de ciclo de vida e integracion."""

from .core.output import build_result

def _resultado_actualizacion(info: dict) -> dict:
    """Convierte la salida del actualizador al contrato comun norma/v1."""
    incidencias = []
    faltantes = list(info.get("pilares_faltantes") or [])
    pendientes = list(info.get("integraciones_pendientes") or [])
    errores = 0
    for nombre, datos in (info.get("pilares") or {}).items():
        if not datos.get("ok", True):
            errores += 1
            incidencias.append(
                {
                    "identificador": "ACT-001",
                    "tipo": "actualizacion",
                    "severidad": "error",
                    "referencia": nombre,
                    "detalle": str(datos.get("error") or datos.get("estado") or "fallo del pilar"),
                }
            )
        elif not datos.get("instalada"):
            incidencias.append(
                {
                    "identificador": "ACT-002",
                    "tipo": "actualizacion",
                    "severidad": "advertencia",
                    "referencia": nombre,
                    "detalle": f"pilar no instalado en PATH (estado: {datos.get('estado')})",
                }
            )
    for item in info.get("integraciones") or []:
        if item.get("accion") == "error":
            errores += 1
            incidencias.append(
                {
                    "identificador": "ACT-003",
                    "tipo": "actualizacion",
                    "severidad": "error",
                    "referencia": item.get("agente", "agente"),
                    "detalle": str(item.get("error") or "no se pudo integrar la regla de NORMA"),
                }
            )
        elif item.get("detectado") and not item.get("al_dia"):
            incidencias.append(
                {
                    "identificador": "ACT-004",
                    "tipo": "actualizacion",
                    "severidad": "advertencia",
                    "referencia": item.get("agente", "agente"),
                    "detalle": "regla de uso obligatorio de NORMA pendiente de instalar o actualizar",
                }
            )
    git_info = info.get("git") or {}
    if not git_info.get("ok", True) and not git_info.get("skipped"):
        errores += 1
        incidencias.append(
            {
                "identificador": "ACT-005",
                "tipo": "actualizacion",
                "severidad": "error",
                "referencia": "git",
                "detalle": str(git_info.get("error") or "no se pudo actualizar el repositorio"),
            }
        )
    reinst_info = info.get("reinstalacion") or {}
    if not reinst_info.get("ok", True) and not reinst_info.get("skipped"):
        errores += 1
        incidencias.append(
            {
                "identificador": "ACT-006",
                "tipo": "actualizacion",
                "severidad": "error",
                "referencia": "paquete",
                "detalle": str(
                    reinst_info.get("error") or "no se pudo reinstalar el paquete global"
                ),
            }
        )

    verificados = (
        (0 if git_info.get("skipped") else 1)
        + (0 if reinst_info.get("skipped") else 1)
        + len(info.get("pilares") or {})
        + len(info.get("integraciones") or [])
    )
    advertencias = len([i for i in incidencias if i["severidad"] == "advertencia"])
    estado = "error" if errores else ("incidencias" if advertencias else "ok")
    return build_result(
        tipo="actualizacion",
        estado=estado,
        resumen={
            "verificados": max(verificados, 1),
            "superados": max(verificados - errores - advertencias, 0),
            "fallidos": errores,
            "advertencias": advertencias,
        },
        incidencias=incidencias,
        evidencia=info,
    )


def _resultado_setup(info: dict) -> dict:
    """Convierte la salida de `norma setup` al contrato comun norma/v1."""
    incidencias = []
    errores = 0
    inst = info.get("instalacion") or {}
    if not inst.get("ok", True) and not inst.get("skipped"):
        errores += 1
        incidencias.append(
            {
                "identificador": "SET-001",
                "tipo": "configuracion",
                "severidad": "error",
                "referencia": "paquete",
                "detalle": str(inst.get("error") or "no se pudo instalar el paquete global"),
            }
        )
    for item in info.get("integraciones") or []:
        if item.get("accion") == "error":
            errores += 1
            incidencias.append(
                {
                    "identificador": "SET-002",
                    "tipo": "configuracion",
                    "severidad": "error",
                    "referencia": item.get("agente", "agente"),
                    "detalle": str(item.get("error") or "no se pudo integrar la regla"),
                }
            )
    verificados = (0 if inst.get("skipped") else 1) + len(info.get("integraciones") or [])
    estado = "error" if errores else "ok"
    return build_result(
        tipo="configuracion",
        estado=estado,
        resumen={
            "verificados": max(verificados, 1),
            "superados": max(verificados - errores, 0),
            "fallidos": errores,
            "advertencias": 0,
        },
        incidencias=incidencias,
        evidencia=info,
    )


def _resultado_desinstalacion(info: dict) -> dict:
    """Convierte la salida de `norma uninstall` al contrato comun norma/v1."""
    incidencias = []
    errores = 0
    for item in info.get("integraciones") or []:
        if item.get("accion") == "error":
            errores += 1
            incidencias.append(
                {
                    "identificador": "UNI-001",
                    "tipo": "desinstalacion",
                    "severidad": "error",
                    "referencia": item.get("agente", "agente"),
                    "detalle": str(item.get("error") or "no se pudo eliminar la integracion"),
                }
            )
    for clave, codigo in (("puntero", "UNI-002"), ("datos", "UNI-003"), ("paquete", "UNI-004")):
        bloque = info.get(clave) or {}
        if bloque.get("accion") == "error":
            errores += 1
            incidencias.append(
                {
                    "identificador": codigo,
                    "tipo": "desinstalacion",
                    "severidad": "error",
                    "referencia": clave,
                    "detalle": str(bloque.get("error") or f"error al limpiar {clave}"),
                }
            )
    verificados = (
        len(info.get("integraciones") or [])
        + 2
        + (0 if (info.get("paquete") or {}).get("skipped") else 1)
    )
    estado = "error" if errores else "ok"
    return build_result(
        tipo="desinstalacion",
        estado=estado,
        resumen={
            "verificados": max(verificados, 1),
            "superados": max(verificados - errores, 0),
            "fallidos": errores,
            "advertencias": 0,
        },
        incidencias=incidencias,
        evidencia=info,
    )


def _resultado_integracion(integraciones: list, check_only: bool) -> dict:
    """Convierte la sincronizacion de integraciones al contrato norma/v1."""
    incidencias = []
    fallidos = 0
    advertencias = 0
    superados = 0
    for item in integraciones:
        if item.get("accion") == "error":
            fallidos += 1
            incidencias.append(
                {
                    "identificador": "INT-001",
                    "tipo": "integracion",
                    "severidad": "error",
                    "referencia": item.get("agente", "agente"),
                    "detalle": str(item.get("error") or "no se pudo escribir la regla"),
                }
            )
            continue
        if item.get("detectado") and item.get("al_dia"):
            superados += 1
            continue
        if item.get("detectado"):
            advertencias += 1
            incidencias.append(
                {
                    "identificador": "INT-002",
                    "tipo": "integracion",
                    "severidad": "advertencia",
                    "referencia": item.get("agente", "agente"),
                    "detalle": (
                        "regla de uso obligatorio pendiente (check)"
                        if check_only
                        else "regla de uso obligatorio no instalada"
                    ),
                }
            )
    estado = "error" if fallidos else ("incidencias" if advertencias else "ok")
    return build_result(
        tipo="integracion",
        estado=estado,
        resumen={
            "verificados": max(len(integraciones), 1),
            "superados": superados,
            "fallidos": fallidos,
            "advertencias": advertencias,
        },
        incidencias=incidencias,
        evidencia={"check_only": check_only, "integraciones": integraciones},
    )
