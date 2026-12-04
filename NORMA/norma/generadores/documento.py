# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Generador de documentos para DevTools."""

from pathlib import Path

from ..core.output import build_result

TIPOS = (
    "arquitectura",
    "codigo",
    "seguridad",
    "datos",
    "documentacion",
    "pruebas",
    "trazabilidad",
    "gobernanza",
    "cumplimiento",
    "tecnologia",
    "procedimiento",
    "verificacion",
)


def _titulo(tipo: str) -> str:
    return tipo.replace("-", " ").capitalize()


def generar_documento(tipo: str, destino: str, contexto: str = "") -> dict:
    if tipo not in TIPOS:
        return build_result(
            tipo="generacion",
            estado="error",
            resumen={"verificados": 0, "superados": 0, "fallidos": 0, "advertencias": 0},
            incidencias=[
                {
                    "identificador": "GEN-001",
                    "tipo": "error",
                    "severidad": "error",
                    "referencia": tipo,
                    "detalle": "tipo no reconocido",
                }
            ],
            evidencia="generador",
        )

    contenido = f"# {_titulo(tipo)}\n\n## Proposito\n\n## Contenido\n\n## Documentos relacionados\n"

    ruta = Path(destino)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(contenido, encoding="utf-8")

    return build_result(
        tipo="generacion",
        estado="ok",
        resumen={"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0},
        incidencias=[],
        evidencia=str(ruta),
    )
