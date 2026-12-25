# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Contrato de salida determinista v1 para DevTools."""

import json
import re

from ..dependencias import SCHEMA, SCHEMA_VERSION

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
        "beneficios",
        "job",
        "licencia",
        "estructura",
        "adopcion",
        "roadmap_sync",
        "normativa",
        "error",
        "version",
        "doctor",
        "actualizacion",
        "configuracion",
        "desinstalacion",
        "integracion",
        "preferencias",
        "puerto",
        "sello",
    }
)

_CAMPOS_RESUMEN = {"verificados", "superados", "fallidos", "advertencias"}


def _normalizar_evidencia(evidencia):
    """Evita doble serializacion: un string JSON de objeto/lista pasa a dato real."""
    if isinstance(evidencia, str):
        try:
            decodificada = json.loads(evidencia)
        except (json.JSONDecodeError, TypeError):
            return evidencia
        if isinstance(decodificada, (dict, list)):
            return decodificada
    return evidencia


def _resultado_ok(estado: str, resumen: dict) -> bool:
    return estado != "error" and int(resumen.get("fallidos", 0) or 0) == 0


def build_result(tipo, estado, resumen, incidencias, evidencia):
    if tipo not in TIPOS_CANONICOS:
        raise ValueError(f"tipo no canonico: {tipo!r}")
    if estado not in ESTADOS:
        raise ValueError(f"estado no valido: {estado!r}")
    if not isinstance(resumen, dict) or set(resumen) != _CAMPOS_RESUMEN:
        raise ValueError(f"resumen debe tener exactamente {sorted(_CAMPOS_RESUMEN)}")
    return {
        "schema": SCHEMA,
        "ok": _resultado_ok(estado, resumen),
        "version": SCHEMA_VERSION,
        "tipo": tipo,
        "estado": estado,
        "resumen": resumen,
        "incidencias": incidencias,
        "evidencia": _normalizar_evidencia(evidencia),
    }


def emit(result, *, compact: bool = False, pretty: bool = False):
    """Serializa el resultado al JSON canonico de salida.

    Por defecto mantiene la representacion compacta de una linea con separadores
    estandar. `compact=True` elimina espacios; `pretty=True` indenta para humanos.
    """
    if pretty:
        return json.dumps(result, ensure_ascii=False, indent=2)
    if compact:
        return json.dumps(result, ensure_ascii=False, separators=(",", ":"))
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

    previa = _normalizar_evidencia(resultado.get("evidencia"))

    nuevo = dict(resultado)
    nuevo["incidencias"] = list(incidencias[:limite])
    nuevo["evidencia"] = {
        "resumen_compacto": {
            "total_incidencias": len(incidencias),
            "mostradas": limite,
            "grupos": [grupos[clave] for clave in orden],
        },
        "evidencia_original": previa,
    }
    return nuevo
