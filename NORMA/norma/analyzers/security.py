# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Auditoria de seguridad para DevTools.

Comprueba:
1. Secretos en ficheros de texto.
2. Criptografia clasica debil en codigo (md5/sha1, TLS 1.0/1.1).
3. HTTP plano (sin TLS) en ficheros de configuracion e infraestructura.
4. Declaracion de criptografia postcuantica (UNIVERSALES/criptografia.md o
   `.norma/config.json` con `criptografia.postcuantica: true`).
"""

import json
import re
from pathlib import Path

from ..core.output import build_result

TIPO = "seguridad"

_PATRONES_SECRETOS = [
    ("clave de acceso AWS", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("clave sk-", re.compile(r"sk-[A-Za-z0-9]{20,}")),
    ("token ghp_", re.compile(r"ghp_[A-Za-z0-9]{20,}")),
    ("mencion de api key", re.compile(r"api[_-]?key")),
    ("asignacion de credencial", re.compile(r"(password|passwd|secret|token)\s*[:=]\s*\S+")),
]

_PATRONES_CRYPTO_DEBIL = [
    re.compile(r"hashlib\s*\.\s*(md5|sha1)\s*\(", re.IGNORECASE),
    re.compile(r"ssl\.PROTOCOL_TLSv1(_2)?\b"),
]

_PATRON_HTTP_PLANO = re.compile(r"http://(?!localhost\b|127\.0\.0\.1\b)")

_EXT_TEXTO = (
    ".md", ".py", ".toml", ".json", ".yaml", ".yml",
    ".txt", ".sh", ".ps1", ".cfg", ".ini",
)
_EXT_CODIGO = (".py", ".sh", ".ps1", ".js", ".ts")
_EXT_CONFIG = (".yaml", ".yml", ".toml", ".json", ".cfg", ".ini", ".xml")


def _es_texto(path: Path) -> bool:
    return path.suffix.lower() in _EXT_TEXTO


def _declara_pqc(root: Path) -> bool:
    if (root / "UNIVERSALES" / "criptografia.md").exists():
        return True
    ruta = root / ".norma" / "config.json"
    if not ruta.exists():
        return False
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return False
    if not isinstance(datos, dict):
        return False
    cripto = datos.get("criptografia") or {}
    seguridad = datos.get("seguridad") or {}
    return bool(cripto.get("postcuantica")) or bool(seguridad.get("postcuantica"))


def auditar_seguridad(root: str = ".") -> dict:
    root = Path(root).resolve()
    incidencias = []
    checks_fallados = set()

    for ruta in sorted(root.rglob("*")):
        if ".git" in ruta.parts:
            continue
        if not ruta.is_file() or not _es_texto(ruta):
            continue
        contenido = ruta.read_text(encoding="utf-8", errors="ignore")
        sufijo = ruta.suffix.lower()

        for nombre_patron, patron in _PATRONES_SECRETOS:
            for coincidencia in patron.finditer(contenido):
                checks_fallados.add("secretos")
                linea = contenido.count("\n", 0, coincidencia.start()) + 1
                incidencias.append(
                    {
                        "identificador": f"SEC-{len(incidencias) + 1:03d}",
                        "tipo": TIPO,
                        "severidad": "error",
                        "referencia": str(ruta),
                        "detalle": f"se detecto un secreto ({nombre_patron}) en la linea {linea}; valor redactado",
                    }
                )

        if sufijo in _EXT_CODIGO:
            for patron in _PATRONES_CRYPTO_DEBIL:
                for coincidencia in patron.finditer(contenido):
                    checks_fallados.add("cripto_debil")
                    incidencias.append(
                        {
                            "identificador": f"SEC-{len(incidencias) + 1:03d}",
                            "tipo": TIPO,
                            "severidad": "advertencia",
                            "referencia": str(ruta),
                            "detalle": f"criptografia clasica debil (pre-postcuantica): {coincidencia.group(0)[:60]}",
                        }
                    )

        if sufijo in _EXT_CONFIG:
            for coincidencia in _PATRON_HTTP_PLANO.finditer(contenido):
                checks_fallados.add("http_plano")
                incidencias.append(
                    {
                        "identificador": f"SEC-{len(incidencias) + 1:03d}",
                        "tipo": TIPO,
                        "severidad": "advertencia",
                        "referencia": str(ruta),
                        "detalle": f"URL http:// sin TLS (transmision no cifrada): {coincidencia.group(0)[:60]}",
                    }
                )

    if not _declara_pqc(root):
        checks_fallados.add("pqc")
        incidencias.append(
            {
                "identificador": f"SEC-{len(incidencias) + 1:03d}",
                "tipo": TIPO,
                "severidad": "advertencia",
                "referencia": "criptografia postcuantica",
                "detalle": (
                    "sin declaracion PQC: falta UNIVERSALES/criptografia.md o "
                    "`.norma/config.json` con `criptografia.postcuantica: true`"
                ),
            }
        )

    checks = ("secretos", "cripto_debil", "http_plano", "pqc")
    verificados = len(checks)
    superados = verificados - len(checks_fallados)
    fallidos = 1 if "secretos" in checks_fallados else 0
    advertencias = len(checks_fallados & {"cripto_debil", "http_plano", "pqc"})

    total = len(incidencias)
    return build_result(
        tipo=TIPO,
        estado="ok" if total == 0 else "incidencias",
        resumen={
            "verificados": verificados,
            "superados": superados,
            "fallidos": fallidos,
            "advertencias": advertencias,
        },
        incidencias=incidencias,
        evidencia="informe: auditoria de seguridad (secretos, cripto debil, http plano, PQC)",
    )
