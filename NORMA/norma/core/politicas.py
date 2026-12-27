# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Política determinista de autorización de acciones (ADR-0008).

Define en código qué operaciones son `solo_humano` y nunca pueden ser
ejecutadas ni auto-aprobadas por un agente conectado por MCP.
"""

from __future__ import annotations

from .output import build_result

ACCIONES_SOLO_HUMANO: frozenset[str] = frozenset({
    "aprobar_excepcion_critica",
    "promover_norma_global",
    "renombrar_destructivo",
    "desinstalar_global",
    "borrar_purga",
})


def es_accion_solo_humano(accion: str) -> bool:
    """Indica si `accion` exige intervención humana explícita."""
    return str(accion or "").strip().lower() in ACCIONES_SOLO_HUMANO


def validar_autorizacion_actor(accion: str, *, actor: str = "agente") -> dict | None:
    """Devuelve un error `norma/v1` (`POL-001`) si un agente intenta una acción solo humana."""
    if actor != "humano" and es_accion_solo_humano(accion):
        return build_result(
            tipo="error",
            estado="error",
            resumen={"verificados": 1, "superados": 0, "fallidos": 1, "advertencias": 0},
            incidencias=[
                {
                    "identificador": "POL-001",
                    "tipo": "error",
                    "severidad": "error",
                    "referencia": str(accion),
                    "detalle": (
                        f"accion '{accion}' reservada a aprobacion humana explicita; "
                        "bloqueada para agentes (ADR-0008)"
                    ),
                }
            ],
            evidencia={"accion": accion, "actor": actor, "solo_humano": True},
        )
    return None
