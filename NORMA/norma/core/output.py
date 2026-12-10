# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Contrato de salida determinista v1 para DevTools."""

import json

SCHEMA_VERSION = 1

ESTADOS = ("ok", "incidencias", "error")

TIPOS_CANONICOS = frozenset(
    {
        "cambios",
        "contexto",
        "verificacion",
        "documentacion",
        "seguridad",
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
