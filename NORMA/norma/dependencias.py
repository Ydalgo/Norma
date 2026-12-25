# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Registro canonico de dependencias internas y herramientas opcionales.

NORMA no tiene dependencias externas obligatorias de PyPI. Las operaciones
que pertenecen a otro pilar del ecosistema se declaran aqui para poder
delegarlas sin duplicar logica:
- `gt`: medicion/ahorro de tokens, auditoria de transcripts y reparacion JSON.
- `gtm`: autenticacion GitHub, tokens temporales y operaciones Git/GitHub.
- `git`: cliente local necesario para analizar el repositorio.
"""

from __future__ import annotations

import json
import platform
import shutil
import subprocess
import sys
from typing import Any, Optional

DEPENDENCIAS_EXTERNAS_OBLIGATORIAS: tuple[str, ...] = ()

MODULOS_INTERNOS: dict[str, dict[str, str]] = {
    "cli": {
        "capa": "transporte",
        "responsabilidad": "CLI oficial norma: flags globales, subcomandos y salida JSON.",
    },
    "actualizador": {
        "capa": "infraestructura",
        "responsabilidad": "Autoactualizacion, pilares del ecosistema e integracion obligatoria en agentes.",
    },
    "core.output": {
        "capa": "nucleo",
        "responsabilidad": "Contrato determinista norma/v1 (schema, ok, version, estado, evidencia).",
    },
    "core.git": {
        "capa": "infraestructura",
        "responsabilidad": "Ejecucion de git local y delegacion GitHub en gtm.",
    },
    "core.config": {
        "capa": "base",
        "responsabilidad": "Lectura y escritura de .norma/config.json.",
    },
    "core.runs": {
        "capa": "persistencia",
        "responsabilidad": "Memoria append-only de ejecuciones en .norma/runs.jsonl y SQLite.",
    },
    "dependencias": {
        "capa": "base",
        "responsabilidad": "Registro canonico de modulos internos y herramientas externas opcionales.",
    },
    "ecosistema": {
        "capa": "base",
        "responsabilidad": "Version, doctor y contrato comun norma/v1 del ecosistema.",
    },
    "tokens": {
        "capa": "dominio",
        "responsabilidad": "Medicion reproducible del ahorro de tokens con delegacion opcional a gt.",
    },
}

HERRAMIENTAS_EXTERNAS_OPCIONALES: dict[str, dict[str, str]] = {
    "gt": {
        "ejecutable": "gt",
        "delegacion": "Medicion y ahorro de tokens, auditoria de transcripts y reparacion JSON.",
    },
    "gtm": {
        "ejecutable": "gtm",
        "delegacion": "Autenticacion GitHub, tokens temporales y operaciones Git/GitHub.",
    },
    "git": {
        "ejecutable": "git",
        "delegacion": "Estado, diff y metadatos locales del repositorio.",
    },
}


def disponible(nombre: str) -> bool:
    """Indica si una herramienta declarada esta disponible en PATH."""
    info = HERRAMIENTAS_EXTERNAS_OPCIONALES.get(nombre)
    if not info:
        return shutil.which(nombre) is not None
    return shutil.which(info["ejecutable"]) is not None


def ruta_ejecutable(nombre: str) -> Optional[str]:
    """Devuelve la ruta en PATH de una herramienta declarada, o None."""
    info = HERRAMIENTAS_EXTERNAS_OPCIONALES.get(nombre)
    ejecutable = info["ejecutable"] if info else nombre
    return shutil.which(ejecutable)


def verificar_dependencias() -> dict[str, Any]:
    """Devuelve un informe JSON compacto del entorno y dependencias declaradas."""
    opcionales = {}
    for nombre, info in HERRAMIENTAS_EXTERNAS_OPCIONALES.items():
        ruta = shutil.which(info["ejecutable"])
        opcionales[nombre] = {
            "disponible": ruta is not None,
            "ruta": ruta,
            "delegacion": info["delegacion"],
        }
    python_ok = sys.version_info >= (3, 9)
    return {
        "ok": python_ok,
        "plataforma": platform.system(),
        "python": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "python_minimo": "3.9",
        "dependencias_obligatorias": list(DEPENDENCIAS_EXTERNAS_OBLIGATORIAS),
        "modulos_internos": len(MODULOS_INTERNOS),
        "opcionales": opcionales,
    }


def delegar_cli(
    nombre_bin: str,
    args: list[str],
    *,
    cwd: Optional[str] = None,
    timeout_s: int = 60,
) -> dict[str, Any]:
    """Ejecuta un CLI hermano del ecosistema y devuelve su salida estructurada."""
    ejecutable = shutil.which(nombre_bin)
    if not ejecutable:
        return {
            "ok": False,
            "delegado": False,
            "error": f"No se encontro '{nombre_bin}' en PATH.",
            "sugerencia": f"Instala/habilita `{nombre_bin}` para delegar esta operacion.",
        }
    try:
        proc = subprocess.run(
            [ejecutable, *args],
            cwd=cwd or None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=max(1, int(timeout_s)),
        )
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "delegado": True,
            "estado": "timeout",
            "error": f"{nombre_bin} excedio {timeout_s}s",
        }
    except OSError as exc:
        return {"ok": False, "delegado": True, "error": str(exc)}

    salida = (proc.stdout or "").strip()
    error = (proc.stderr or "").strip()
    resultado: dict[str, Any] = {
        "ok": proc.returncode == 0,
        "delegado": True,
        "herramienta": nombre_bin,
        "exit_code": proc.returncode,
        "salida": salida,
        "error": error if proc.returncode != 0 else "",
    }
    if salida.startswith("{") or salida.startswith("["):
        try:
            resultado["json_data"] = json.loads(salida)
        except json.JSONDecodeError:
            pass
    return resultado


def delegar_gt(args: list[str], *, cwd: Optional[str] = None, timeout_s: int = 60) -> dict[str, Any]:
    """Delega en `gt` (ahorro de tokens) cuando esta disponible."""
    return delegar_cli("gt", args, cwd=cwd, timeout_s=timeout_s)


def delegar_gtm(args: list[str], *, cwd: Optional[str] = None, timeout_s: int = 60) -> dict[str, Any]:
    """Delega en `gtm` (Git/GitHub seguro) cuando esta disponible."""
    return delegar_cli("gtm", args, cwd=cwd, timeout_s=timeout_s)
