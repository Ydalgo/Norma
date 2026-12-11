# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Ejecutor de verificacion real para DevTools.

Sin configuración: analiza los cambios git (comportamiento histórico).
Con `verificar.comandos` en `.norma/config.json` ejecuta además esos
comandos (listas de argumentos, sin shell, con timeout) en el repo y los
incorpora al veredicto. Todo lo ejecutable lo ejecuta el código; el modelo
no interpreta salidas.

Configuración:
{
  "verificar": {
    "comandos": [["python", "-m", "unittest", "discover", "-s", "tests"]],
    "timeout": 120
  }
}
"""

import json
import subprocess
import time
from pathlib import Path

from .analyzers.changes import analyze
from .core.config import leer_config
from .core.output import build_result

TIPO = "verificacion"


def _incidencia(identificador: str, referencia: str, detalle: str) -> dict:
    return {
        "identificador": identificador,
        "tipo": TIPO,
        "severidad": "error",
        "referencia": referencia,
        "detalle": detalle,
    }


def _error(identificador: str, referencia: str, detalle: str) -> dict:
    return build_result(
        tipo=TIPO,
        estado="error",
        resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
        incidencias=[_incidencia(identificador, referencia, detalle)],
        evidencia="verificacion",
    )


def verificar(repo: str = ".") -> dict:
    """Verifica el repositorio: cambios git más los comandos configurados."""
    root = Path(repo).resolve()
    if not root.is_dir():
        return _error("VER-001", str(repo), "repositorio no encontrado")

    analisis = analyze(str(root))
    config = leer_config(root)
    cfg = config.get("verificar") or {}
    if not isinstance(cfg, dict):
        cfg = {}
    comandos_cfg = cfg.get("comandos")
    timeout_cfg = cfg.get("timeout")
    limite = (
        timeout_cfg
        if isinstance(timeout_cfg, int) and not isinstance(timeout_cfg, bool) and timeout_cfg > 0
        else 120
    )
    limite = min(limite, 600)

    incidencias = list(analisis["incidencias"])
    ejecutados: list = []
    fallos_extra = 0
    superados_extra = 0

    if isinstance(comandos_cfg, list):
        for cmd in comandos_cfg:
            if not (
                isinstance(cmd, list)
                and cmd
                and all(isinstance(p, str) and p for p in cmd)
            ):
                fallos_extra += 1
                incidencias.append(
                    _incidencia(
                        "VER-002",
                        "verificar.comandos",
                        "comando invalido en la configuracion (debe ser una lista de textos no vacios)",
                    )
                )
                ejecutados.append(
                    {"comando": cmd if isinstance(cmd, list) else str(cmd), "exit": None, "timeout": False, "duracion_ms": 0}
                )
                continue
            referencia = " ".join(cmd)[:120]
            t0 = time.monotonic()
            try:
                proc = subprocess.run(
                    cmd,
                    cwd=str(root),
                    capture_output=True,
                    text=True,
                    timeout=limite,
                    check=False,
                )
                duracion = int((time.monotonic() - t0) * 1000)
                ejecutados.append(
                    {
                        "comando": cmd,
                        "exit": proc.returncode,
                        "timeout": False,
                        "duracion_ms": duracion,
                        "stdout": (proc.stdout or "")[-500:],
                        "stderr": (proc.stderr or "")[-500:],
                    }
                )
                if proc.returncode == 0:
                    superados_extra += 1
                else:
                    fallos_extra += 1
                    incidencias.append(
                        _incidencia("VER-005", referencia, f"comando fallo con exit {proc.returncode}")
                    )
            except subprocess.TimeoutExpired:
                duracion = int((time.monotonic() - t0) * 1000)
                fallos_extra += 1
                incidencias.append(_incidencia("VER-003", referencia, f"timeout tras {limite}s"))
                ejecutados.append(
                    {"comando": cmd, "exit": None, "timeout": True, "duracion_ms": duracion}
                )
            except OSError as exc:
                duracion = int((time.monotonic() - t0) * 1000)
                fallos_extra += 1
                incidencias.append(
                    _incidencia("VER-004", referencia, f"ejecutable no encontrado o no ejecutable: {exc}")
                )
                ejecutados.append(
                    {"comando": cmd, "exit": None, "timeout": False, "duracion_ms": duracion, "error": str(exc)}
                )

    resumen_base = analisis["resumen"]
    resumen = {
        "verificados": resumen_base["verificados"] + len(ejecutados),
        "superados": resumen_base["superados"] + superados_extra,
        "fallidos": resumen_base["fallidos"] + fallos_extra,
        "advertencias": resumen_base["advertencias"],
    }
    if analisis["estado"] == "error" and not ejecutados:
        estado = "error"
    elif incidencias:
        estado = "incidencias"
    else:
        estado = "ok"

    try:
        cambios_ev = json.loads(analisis["evidencia"])
    except (json.JSONDecodeError, TypeError):
        cambios_ev = analisis["evidencia"]

    return build_result(
        tipo=TIPO,
        estado=estado,
        resumen=resumen,
        incidencias=incidencias,
        evidencia=json.dumps(
            {
                "cambios": cambios_ev,
                "comandos_configurados": isinstance(comandos_cfg, list),
                "comandos": ejecutados,
            },
            ensure_ascii=False,
        ),
    )
