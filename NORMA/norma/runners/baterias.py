# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Ejecutor de baterias para DevTools.

Cada batería resuelve a checks ejecutables por código (`verificar` real con
los comandos configurados, auditoria documental, auditoria de seguridad).
COMPLETAS y PUBLICACION fusionan las tres. Además, cualquier batería puede
declarar comandos propios en `.norma/config.json`
(`baterias.<NOMBRE>.comandos`, o la lista directamente) que el ejecutor
genérico corre sin shell y suma al resultado: así DATOS, DESPLIEGUE,
INTEGRACION, RENDIMIENTO y CUMPLIMIENTO son ejecutables por configuración
del proyecto sin código especial por batería. Sin checks ni comandos
configurados se reportan como registradas pero no implementadas.
"""

from pathlib import Path

from ..analyzers.arquitectura.auditor import auditar_arquitectura
from ..analyzers.changes import analyze as analizar_cambios
from ..analyzers.documentation import auditar_documentacion
from ..analyzers.duplicacion import auditar_codigo
from ..analyzers.security import auditar_seguridad
from ..core.comandos import ejecutar_comandos, limite_timeout
from ..core.config import leer_config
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

# P1-7: cada bateria tiene contrato diferenciado; REGRESION y FUNCIONALES exigen
# comandos propios en `.norma/config.json` en lugar de repetir `verificar` en falso.
_CHECKS = {
    "RAPIDAS": ["cambios"],
    "CAMBIOS": ["verificar"],
    "CODIGO": ["auditar_codigo", "auditar_arquitectura"],
    "REVISION": ["verificar"],
    "SEGURIDAD": ["auditar_seguridad"],
    "DOCUMENTACION": ["auditar_documentacion"],
    "COMPLETAS": ["verificar", "auditar_documentacion", "auditar_seguridad", "auditar_codigo"],
    "PUBLICACION": ["verificar", "auditar_documentacion", "auditar_seguridad", "auditar_codigo"],
}

_EJECUTORES = {
    "cambios": analizar_cambios,
    "verificar": verificar,
    "auditar_seguridad": auditar_seguridad,
    "auditar_documentacion": auditar_documentacion,
    "auditar_codigo": auditar_codigo,
    "auditar_arquitectura": auditar_arquitectura,
}

_TIPO_UNICO = {
    "cambios": "cambios",
    "verificar": "cambios",
    "auditar_seguridad": "seguridad",
    "auditar_documentacion": "documentacion",
    "auditar_codigo": "codigo",
    "auditar_arquitectura": "arquitectura",
}

_CODIGOS_BAT = {
    "invalido": "BAT-011",
    "timeout": "BAT-012",
    "noejecutable": "BAT-013",
    "fallo": "BAT-014",
}


def _comandos_de_bateria(root: Path, nombre: str):
    """Comandos y timeout declarados para la batería en `.norma/config.json`."""
    config = leer_config(root)
    baterias_cfg = config.get("baterias")
    if not isinstance(baterias_cfg, dict):
        return None, None
    entrada = baterias_cfg.get(nombre)
    if isinstance(entrada, list):
        return entrada, None
    if isinstance(entrada, dict):
        return entrada.get("comandos"), entrada.get("timeout")
    return None, None


def _timeout_bateria(root: Path, timeout_cfg) -> int:
    if timeout_cfg is not None:
        return limite_timeout(timeout_cfg)
    verificar_cfg = leer_config(root).get("verificar") or {}
    if isinstance(verificar_cfg, dict):
        return limite_timeout(verificar_cfg.get("timeout"))
    return limite_timeout(None)


def ejecutar_bateria(bateria: str, repo: str = ".") -> dict:
    nombre = bateria.strip().upper()
    checks = _CHECKS.get(nombre) or []
    root = Path(repo).resolve()
    comandos_cfg, timeout_cfg = _comandos_de_bateria(root, nombre)

    if comandos_cfg is not None and not isinstance(comandos_cfg, list):
        return build_result(
            tipo="pruebas",
            estado="error",
            resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
            incidencias=[
                {
                    "identificador": "BAT-011",
                    "tipo": "error",
                    "severidad": "error",
                    "referencia": bateria,
                    "detalle": "configuracion invalida: 'comandos' debe ser una lista",
                }
            ],
            evidencia="bateria",
        )

    if not checks and not comandos_cfg:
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

    ejecutados: list = []
    if isinstance(comandos_cfg, list):
        ejecutados, inc_cmd, fallos_cmd, superados_cmd = ejecutar_comandos(
            comandos_cfg,
            root,
            _timeout_bateria(root, timeout_cfg),
            codigos=_CODIGOS_BAT,
            tipo_incidencia="error",
        )
        resumen["verificados"] += len(ejecutados)
        resumen["superados"] += superados_cmd
        resumen["fallidos"] += fallos_cmd
        incidencias.extend(inc_cmd)

    if any(r["estado"] == "error" for _, r in resultados):
        estado = "error"
    elif incidencias:
        estado = "incidencias"
    else:
        estado = "ok"

    if len(resultados) == 1 and not ejecutados:
        check, resultado = resultados[0]
        return build_result(
            tipo=_TIPO_UNICO[check],
            estado=estado,
            resumen=resumen,
            incidencias=incidencias,
            evidencia=resultado["evidencia"],
        )

    evidencia = {
        "bateria": nombre,
        "checks": [
            {"check": check, "tipo": r["tipo"], "estado": r["estado"]}
            for check, r in resultados
        ],
        "comandos": ejecutados,
    }
    return build_result(
        tipo="pruebas",
        estado=estado,
        resumen=resumen,
        incidencias=incidencias,
        evidencia=evidencia,
    )
