# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Ejecución de comandos configurados (listas sin shell) compartida.

Lo ejecutable lo ejecuta el código: aquí se lanzan los comandos declarados
en `.norma/config.json`, se aplican timeouts y se clasifican los resultados
en incidencias deterministas. El modelo no interpreta salidas.
"""

import subprocess
import threading
import time

MAX_SALIDA_BYTES = 64 * 1024  # 64 KiB por stream para acotar consumo de RAM


def _leer_stream_acotado(stream, destino: dict, max_bytes: int) -> None:
    """Lee un stream conservando solo los ultimos `max_bytes` bytes."""
    buffer = bytearray()
    truncado = False
    while True:
        trozo = stream.read(4096)
        if not trozo:
            break
        buffer.extend(trozo)
        if len(buffer) > max_bytes:
            exceso = len(buffer) - max_bytes
            del buffer[:exceso]
            truncado = True
    destino["texto"] = buffer.decode("utf-8", errors="replace")
    destino["truncado"] = truncado


def _ejecutar_acotado(
    cmd,
    root,
    timeout,
    max_bytes: int = MAX_SALIDA_BYTES,
    *,
    env=None,
):
    """Ejecuta `cmd` sin shell acotando stdout/stderr y cerrando pipes en finally."""
    out_info = {"texto": "", "truncado": False}
    err_info = {"texto": "", "truncado": False}
    with subprocess.Popen(
        cmd,
        cwd=str(root),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        shell=False,
        env=env,
    ) as proc:
        h_out = threading.Thread(
            target=_leer_stream_acotado, args=(proc.stdout, out_info, max_bytes), daemon=True
        )
        h_err = threading.Thread(
            target=_leer_stream_acotado, args=(proc.stderr, err_info, max_bytes), daemon=True
        )
        h_out.start()
        h_err.start()
        try:
            rc = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            h_out.join(timeout=1.0)
            h_err.join(timeout=1.0)
            raise
        finally:
            h_out.join(timeout=2.0)
            h_err.join(timeout=2.0)
            for stream in (proc.stdout, proc.stderr):
                if stream is not None:
                    try:
                        stream.close()
                    except OSError:
                        pass
    return rc, out_info, err_info


def limite_timeout(valor) -> int:
    """Timeout válido (entero positivo, máx. 600s) o 120 por defecto."""
    if isinstance(valor, int) and not isinstance(valor, bool) and valor > 0:
        return min(valor, 600)
    return 120


def ejecutar_comandos(comandos, root, timeout, codigos, tipo_incidencia):
    """Ejecuta `comandos` en `root` sin shell con captura acotada de salida.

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
            rc, out_info, err_info = _ejecutar_acotado(cmd, root, timeout)
            duracion = int((time.monotonic() - t0) * 1000)
            ejecutados.append(
                {
                    "comando": cmd,
                    "exit": rc,
                    "timeout": False,
                    "duracion_ms": duracion,
                    "stdout": out_info["texto"][-500:],
                    "stderr": err_info["texto"][-500:],
                    "stdout_truncado": out_info["truncado"],
                    "stderr_truncado": err_info["truncado"],
                }
            )
            if rc == 0:
                superados += 1
            else:
                fallos += 1
                _inc(codigos["fallo"], referencia, f"comando fallo con exit {rc}")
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
