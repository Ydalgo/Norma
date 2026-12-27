# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Validación de URLs, descarga acotada y normalización HTML para `normativa`."""

from __future__ import annotations

import html
import ipaddress
import re
import urllib.parse
import urllib.request

MAX_BYTES_NORMATIVA = 10 * 1024 * 1024  # 10 MiB maximo por fuente normativa

_RE_HTML_NOISE = re.compile(
    r"<!--.*?-->|<(script|style|noscript)\b[^>]*>.*?</\1>",
    re.IGNORECASE | re.DOTALL,
)
_RE_HTML_TAG = re.compile(r"<[^>]+>")
_RE_WS = re.compile(r"\s+")


def normalizar_contenido_normativo(payload: bytes) -> bytes:
    """Normaliza HTML/texto eliminando scripts, estilos, comentarios y espacios extra."""
    try:
        texto = payload.decode("utf-8")
    except UnicodeDecodeError:
        try:
            texto = payload.decode("latin-1")
        except UnicodeDecodeError:
            return payload
    bajo = texto[:2000].lower()
    if "<html" not in bajo and "<body" not in bajo and "<!doctype html" not in bajo:
        return payload
    limpio = _RE_HTML_NOISE.sub(" ", texto)
    limpio = _RE_HTML_TAG.sub(" ", limpio)
    limpio = html.unescape(limpio)
    limpio = _RE_WS.sub(" ", limpio).strip()
    return limpio.encode("utf-8")


def validar_url_normativa(url: str) -> tuple[bool, str]:
    """Valida que la URL use http/https y no apunte a direcciones loopback/privadas."""
    limpia = (url or "").strip()
    if not limpia:
        return False, "url vacia"
    parsed = urllib.parse.urlparse(limpia)
    if parsed.scheme.lower() not in ("https", "http"):
        return False, f"esquema no permitido: {parsed.scheme or 'vacio'} (solo https/http)"
    host = (parsed.hostname or "").strip().lower()
    if not host:
        return False, "host ausente en la url"
    if host in ("localhost", "localhost.localdomain"):
        return False, f"host loopback bloqueado: {host}"
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_loopback or ip.is_private or ip.is_link_local or ip.is_unspecified:
            return False, f"direccion IP local/privada bloqueada: {host}"
    except ValueError:
        pass
    return True, ""


def _fetcher_stdlib(url: str, timeout: int = 15, max_bytes: int = MAX_BYTES_NORMATIVA) -> bytes:
    ok, motivo = validar_url_normativa(url)
    if not ok:
        raise ValueError(f"URL normativa rechazada: {motivo}")
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "NORMA-ActualizadorNormativo/1.0"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - esquema validado arriba
        datos = resp.read(max_bytes + 1)
    if len(datos) > max_bytes:
        raise ValueError(f"respuesta normativa excede el limite de {max_bytes} bytes")
    return datos
