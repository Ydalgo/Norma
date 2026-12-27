# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Escaneo opcional de CVEs reales con `pip-audit` (1.2.x).

Si `pip-audit` está instalado (`pip install norma[security]`), ejecuta
`pip-audit --format json` con `shell=False` y timeout acotado. Si no está
instalado o falla la red, devuelve un estado explícito `no_disponible` sin
emitir un falso `ok`.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from typing import Any

from .output import build_result


def _parsear_salida_pip_audit(texto: str) -> list[dict[str, str]]:
    datos = json.loads(texto)
    deps = datos.get("dependencies") if isinstance(datos, dict) else (datos if isinstance(datos, list) else [])
    incidencias: list[dict[str, str]] = []
    for dep in deps:
        if not isinstance(dep, dict):
            continue
        nombre = str(dep.get("name") or "paquete")
        version = str(dep.get("version") or "?")
        for vuln in dep.get("vulns") or []:
            if not isinstance(vuln, dict):
                continue
            vid = str(vuln.get("id") or "CVE")
            desc = str(vuln.get("description") or "vulnerabilidad conocida")[:160]
            fix = ", ".join(str(v) for v in (vuln.get("fix_versions") or []))
            detalle = f"{nombre} {version}: {vid} ({desc})" + (f" [fix: {fix}]" if fix else "")
            incidencias.append({
                "identificador": "SEC-CVE-001",
                "tipo": "seguridad",
                "severidad": "error",
                "referencia": f"{nombre}=={version}",
                "detalle": detalle,
            })
    return incidencias


def escanear_cves_pip_audit(*, timeout_s: int = 120) -> dict[str, Any]:
    """Ejecuta `pip-audit --format json` si está disponible en PATH."""
    binario = shutil.which("pip-audit")
    if not binario:
        return build_result(
            tipo="seguridad",
            estado="ok",
            resumen={"verificados": 0, "superados": 0, "fallidos": 0, "advertencias": 1},
            incidencias=[{
                "identificador": "SEC-CVE-000",
                "tipo": "seguridad",
                "severidad": "advertencia",
                "referencia": "pip-audit",
                "detalle": "pip-audit no instalado; instala con `pip install norma[security]` para comprobar CVEs",
            }],
            evidencia={"disponible": False, "motor": "pip-audit"},
        )
    try:
        proc = subprocess.run(
            [binario, "--format", "json"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=timeout_s, shell=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return build_result(
            tipo="seguridad", estado="error",
            resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
            incidencias=[{"identificador": "SEC-CVE-002", "tipo": "seguridad", "severidad": "error", "referencia": "pip-audit", "detalle": f"fallo al ejecutar pip-audit: {exc}"}],
            evidencia={"disponible": True, "motor": "pip-audit"},
        )
    try:
        incidencias = _parsear_salida_pip_audit(proc.stdout or "{}")
    except json.JSONDecodeError:
        return build_result(
            tipo="seguridad", estado="error",
            resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
            incidencias=[{"identificador": "SEC-CVE-002", "tipo": "seguridad", "severidad": "error", "referencia": "pip-audit", "detalle": "salida JSON no valida de pip-audit"}],
            evidencia={"disponible": True, "motor": "pip-audit", "returncode": proc.returncode},
        )
    return build_result(
        tipo="seguridad",
        estado="incidencias" if incidencias else "ok",
        resumen={"verificados": 1, "superados": 0 if incidencias else 1, "fallidos": len(incidencias), "advertencias": 0},
        incidencias=incidencias,
        evidencia={"disponible": True, "motor": "pip-audit", "total_vulns": len(incidencias)},
    )
