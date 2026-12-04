"""Contrato de salida determinista v1 para DevTools."""

import json

SCHEMA_VERSION = 1

ESTADOS = ("ok", "incidencias", "error")


def build_result(tipo, estado, resumen, incidencias, evidencia):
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
