# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Seleccion dinamica y segura de puertos locales libres.

Si el puerto preferido esta ocupado, busca automaticamente otro puerto libre
en el sistema operativo para evitar colisiones entre herramientas del
ecosistema (`gt`, `gtm`, `norma`).
"""

from __future__ import annotations

import socket
from typing import Any, Optional

from ..dependencias import HOST_LOCAL_DEFECTO
from .preferencias import cargar_preferencias


def puerto_esta_libre(puerto: int, host: str = HOST_LOCAL_DEFECTO) -> bool:
    """Indica si `host:puerto` puede enlazar un socket TCP ahora mismo."""
    if not (1 <= int(puerto) <= 65535):
        return False
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, int(puerto)))
        except OSError:
            return False
    return True


def seleccionar_puerto_libre(
    preferido: Optional[int] = None,
    host: str = HOST_LOCAL_DEFECTO,
    intentos: int = 25,
) -> int:
    """Devuelve `preferido` si esta libre; si no, otro puerto libre."""
    if preferido is not None:
        base = int(preferido)
        for offset in range(max(1, int(intentos)) + 1):
            candidato = base + offset
            if candidato > 65535:
                break
            if puerto_esta_libre(candidato, host=host):
                return candidato

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def resolver_puerto_servicio(
    root: Any = ".",
    preferido: Optional[int] = None,
    host: str = HOST_LOCAL_DEFECTO,
    intentos: int = 25,
) -> dict[str, Any]:
    """Resuelve el puerto efectivo respetando `preferencias.json`."""
    prefs = cargar_preferencias(root)
    puerto_base = preferido if preferido is not None else prefs.get("puerto_preferido")
    puerto_final = seleccionar_puerto_libre(puerto_base, host=host, intentos=intentos)
    return {
        "host": host,
        "puerto": puerto_final,
        "puerto_preferido": puerto_base,
        "reasignado": puerto_base is not None and puerto_final != int(puerto_base),
    }
