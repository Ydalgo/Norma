# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Contrato de salida determinista v1 para DevTools."""

import json
import re

SCHEMA_VERSION = 1

ESTADOS = ("ok", "incidencias", "error")

TIPOS_CANONICOS = frozenset(
    {
        "cambios",
        "contexto",
        "verificacion",
        "documentacion",
        "seguridad",
        "codigo",
        "diagnostico",
        "pruebas",
        "generacion",
        "estado",
        "preparacion",
        "comparacion",
        "personalizacion",
        "renombrado",
        "tokens",
        "licencia",
        "estructura",
        "adopcion",
        "roadmap_sync",
        "error",
    }
)

_CAMPOS_RESUMEN = {"verificados", "superados", "fallidos", "advertencias"}


def build_result(tipo, estado, resumen, incidencias, evidencia):
    if tipo not in TIPOS_CANONICOS:
        raise ValueError(f"tipo no canonico: {tipo!r}")
    if estado not in ESTADOS:
        raise ValueError(f"estado no valido: {estado!r}")
    if not isinstance(resumen, dict) or set(resumen) != _CAMPOS_RESUMEN:
        raise ValueError(f"resumen debe tener exactamente {sorted(_CAMPOS_RESUMEN)}")
    return {
        "version": SCHEMA_VERSION,
        "tipo": tipo,
        "estado": estado,
        "resumen": resumen,
        "incidencias": incidencias,
        "evidencia": evidencia,
    }


def emit(result):
    """Serializa el resultado al JSON canonico de salida."""
    return json.dumps(result, ensure_ascii=False)


def compactar(resultado: dict, limite: int = 20) -> dict:
    """Resume las incidencias para el modo vibecoding (ahorro de tokens).

    Si hay más de `limite` incidencias, conserva las primeras y añade a la
    evidencia un resumen por grupos (detalle normalizado, severidad,
    cantidad y hasta 3 referencias de ejemplo). No altera tipo, estado ni
    resumen: los códigos de salida no cambian.
    """
    incidencias = resultado.get("incidencias") or []
    if len(incidencias) <= limite:
        return resultado

    grupos: dict = {}
    orden: list = []
    for inc in incidencias:
        detalle = re.sub(r"\d+", "#", str(inc.get("detalle", "")))[:80]
        clave = (inc.get("tipo", ""), inc.get("severidad", ""), detalle)
        if clave not in grupos:
            grupos[clave] = {
                "detalle": detalle,
                "severidad": inc.get("severidad", ""),
                "cantidad": 0,
                "ejemplos": [],
            }
            orden.append(clave)
        grupo = grupos[clave]
        grupo["cantidad"] += 1
        if len(grupo["ejemplos"]) < 3:
            grupo["ejemplos"].append(str(inc.get("referencia", "")))

    try:
        previa = json.loads(resultado.get("evidencia") or "")
    except (json.JSONDecodeError, TypeError):
        previa = resultado.get("evidencia")

    nuevo = dict(resultado)
    nuevo["incidencias"] = list(incidencias[:limite])
    nuevo["evidencia"] = json.dumps(
        {
            "resumen_compacto": {
                "total_incidencias": len(incidencias),
                "mostradas": limite,
                "grupos": [grupos[clave] for clave in orden],
            },
            "evidencia_original": previa,
        },
        ensure_ascii=False,
    )
    return nuevo
