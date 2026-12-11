# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Ejecución de comandos configurados (listas sin shell) compartida.

Lo ejecutable lo ejecuta el código: aquí se lanzan los comandos declarados
en `.norma/config.json`, se aplican timeouts y se clasifican los resultados
en incidencias deterministas. El modelo no interpreta salidas.
"""

import subprocess
import time


def limite_timeout(valor) -> int:
    """Timeout válido (entero positivo, máx. 600s) o 120 por defecto."""
    if isinstance(valor, int) and not isinstance(valor, bool) and valor > 0:
        return min(valor, 600)
    return 120


def ejecutar_comandos(comandos, root, timeout, codigos, tipo_incidencia):
    """Ejecuta `comandos` en `root` sin shell.

    Devuelve (ejecutados, incidencias, fallos, superados). `codigos` mapea
    clase de fallo a identificador: invalido/timeout/noejecutable/fallo.
    """
    ejecutados = []
    incidencias = []
    fallos = 0
    superados = 0

    def _inc(identificador, referencia, detalle):
        incidencias.append(
            {
                "identificador": identificador,
                "tipo": tipo_incidencia,
                "severidad": "error",
                "referencia": referencia,
                "detalle": detalle,
            }
        )

    for cmd in comandos:
        if not (
            isinstance(cmd, list) and cmd and all(isinstance(p, str) and p for p in cmd)
        ):
            fallos += 1
            _inc(
                codigos["invalido"],
                "comandos",
                "comando invalido en la configuracion (debe ser una lista de textos no vacios)",
            )
            ejecutados.append(
                {
                    "comando": cmd if isinstance(cmd, list) else str(cmd),
                    "exit": None,
                    "timeout": False,
                    "duracion_ms": 0,
                }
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
                timeout=timeout,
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
                superados += 1
            else:
                fallos += 1
                _inc(codigos["fallo"], referencia, f"comando fallo con exit {proc.returncode}")
        except subprocess.TimeoutExpired:
            duracion = int((time.monotonic() - t0) * 1000)
            fallos += 1
            _inc(codigos["timeout"], referencia, f"timeout tras {timeout}s")
            ejecutados.append(
                {"comando": cmd, "exit": None, "timeout": True, "duracion_ms": duracion}
            )
        except OSError as exc:
            duracion = int((time.monotonic() - t0) * 1000)
            fallos += 1
            _inc(
                codigos["noejecutable"],
                referencia,
                f"ejecutable no encontrado o no ejecutable: {exc}",
            )
            ejecutados.append(
                {
                    "comando": cmd,
                    "exit": None,
                    "timeout": False,
                    "duracion_ms": duracion,
                    "error": str(exc),
                }
            )

    return ejecutados, incidencias, fallos, superados
