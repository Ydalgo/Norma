# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Jobs asincronos no bloqueantes e inbox de resultados correlacionados.

Permite lanzar comandos largos de NORMA en segundo plano con `--async` y
`--correlacion <etiqueta>`, devolver inmediatamente el identificador del job
sin polling, y recoger el resultado cuando termine mediante `norma jobs`.

Almacenamiento bajo `directorio_datos_usuario() / "jobs"` (respeta
`NORMA_USER_DATA_DIR`). 100% biblioteca estandar de Python.
"""

from __future__ import annotations

from contextlib import contextmanager

import json
import os
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any, Optional

from ..dependencias import (
    ahora_utc_iso,
    directorio_datos_usuario,
    es_archivo_seguro,
    es_dir_seguro,
)
from .output import build_result

JOBS_DIR_NAME = "jobs"
INBOX_FILE_NAME = "inbox.jsonl"
MAX_INBOX_ITEMS = 500


def directorio_jobs() -> Path:
    return directorio_datos_usuario() / JOBS_DIR_NAME


def ruta_job(job_id: str) -> Path:
    limpio = "".join(c for c in str(job_id) if c.isalnum() or c in ("-", "_"))
    return directorio_jobs() / f"{limpio}.json"


def ruta_inbox() -> Path:
    return directorio_jobs() / INBOX_FILE_NAME


def _escribir_json_atomico(ruta: Path, datos: dict[str, Any]) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(ruta)


def crear_job(
    argv_comando: list[str],
    *,
    correlacion: Optional[str] = None,
    cwd: Optional[str] = None,
) -> dict[str, Any]:
    """Registra un nuevo job en estado `pendiente` y devuelve su metadato."""
    job_id = f"norma-{uuid.uuid4().hex[:12]}"
    ahora = ahora_utc_iso()
    datos: dict[str, Any] = {
        "job_id": job_id,
        "correlacion": (correlacion or "").strip() or None,
        "estado_job": "pendiente",
        "comando": list(argv_comando),
        "cwd": str(cwd or os.getcwd()),
        "creado_en": ahora,
        "actualizado_en": ahora,
        "exit_code": None,
        "resultado": None,
        "error": None,
    }
    _escribir_json_atomico(ruta_job(job_id), datos)
    return datos


def leer_job(job_id: str) -> Optional[dict[str, Any]]:
    ruta = ruta_job(job_id)
    if not es_archivo_seguro(ruta):
        return None
    try:
        obj = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
        return obj if isinstance(obj, dict) else None
    except (OSError, ValueError):
        return None


def actualizar_job(job_id: str, **campos: Any) -> Optional[dict[str, Any]]:
    actual = leer_job(job_id)
    if actual is None:
        return None
    actual.update(campos)
    actual["actualizado_en"] = ahora_utc_iso()
    _escribir_json_atomico(ruta_job(job_id), actual)
    return actual


@contextmanager
def _inbox_lock(inbox: Path, timeout_s: float = 5.0):
    """Bloqueo cooperativo entre procesos usando fichero atomico (Windows/Linux)."""
    import time

    lock_path = inbox.with_suffix(inbox.suffix + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + timeout_s
    fd = None
    while fd is None:
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_RDWR)
        except FileExistsError:
            if time.monotonic() >= deadline:
                break
            time.sleep(0.02)
    try:
        yield
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
            try:
                lock_path.unlink()
            except OSError:
                pass


def registrar_aviso_inbox(job: dict[str, Any]) -> None:
    """Añade una notificacion correlacionada al inbox append-only con bloqueo."""
    inbox = ruta_inbox()
    inbox.parent.mkdir(parents=True, exist_ok=True)
    aviso = {
        "job_id": job.get("job_id"),
        "correlacion": job.get("correlacion"),
        "estado_job": job.get("estado_job"),
        "exit_code": job.get("exit_code"),
        "timestamp": ahora_utc_iso(),
        "comando": job.get("comando"),
    }
    with _inbox_lock(inbox):
        with inbox.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(aviso, ensure_ascii=False) + "\n")
        try:
            lineas = inbox.read_text(encoding="utf-8", errors="ignore").splitlines()
            if len(lineas) > MAX_INBOX_ITEMS:
                inbox.write_text("\n".join(lineas[-MAX_INBOX_ITEMS:]) + "\n", encoding="utf-8")
        except OSError:
            pass


def listar_jobs(limite: int = 20) -> list[dict[str, Any]]:
    base = directorio_jobs()
    if not es_dir_seguro(base):
        return []
    jobs: list[dict[str, Any]] = []
    for arch in base.glob("norma-*.json"):
        try:
            obj = json.loads(arch.read_text(encoding="utf-8", errors="replace"))
            if isinstance(obj, dict):
                jobs.append(
                    {
                        "job_id": obj.get("job_id"),
                        "correlacion": obj.get("correlacion"),
                        "estado_job": obj.get("estado_job"),
                        "exit_code": obj.get("exit_code"),
                        "creado_en": obj.get("creado_en"),
                        "actualizado_en": obj.get("actualizado_en"),
                        "comando": obj.get("comando"),
                    }
                )
        except (OSError, ValueError):
            continue
    jobs.sort(key=lambda j: str(j.get("actualizado_en") or ""), reverse=True)
    return jobs[: max(1, int(limite))]


def leer_inbox(*, limpiar: bool = False) -> list[dict[str, Any]]:
    inbox = ruta_inbox()
    if not es_archivo_seguro(inbox):
        return []
    avisos: list[dict[str, Any]] = []
    with _inbox_lock(inbox):
        try:
            for linea in inbox.read_text(encoding="utf-8", errors="replace").splitlines():
                linea = linea.strip()
                if not linea:
                    continue
                try:
                    obj = json.loads(linea)
                except ValueError:
                    continue
                if isinstance(obj, dict):
                    avisos.append(obj)
            if limpiar:
                inbox.write_text("", encoding="utf-8")
        except OSError:
            return []
    return avisos


def lanzar_worker_desacoplado(job: dict[str, Any], *, python_bin: Optional[str] = None) -> dict[str, Any]:
    """Lanza un subproceso Python desacoplado que ejecuta el job."""
    py = python_bin or sys.executable
    job_id = str(job["job_id"])
    cmd = [py, "-m", "norma", "--job-worker", job_id, *list(job.get("comando") or [])]
    kwargs: dict[str, Any] = {
        "cwd": job.get("cwd") or None,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
    }
    if os.name == "nt":
        # Desacoplar del terminal actual en Windows.
        kwargs["creationflags"] = (
            getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
        )
    else:
        kwargs["start_new_session"] = True
    try:
        proc = subprocess.Popen(cmd, **kwargs)
        actualizar_job(job_id, estado_job="ejecutando", pid=proc.pid)
    except OSError as exc:
        actualizado = actualizar_job(job_id, estado_job="error", exit_code=1, error=str(exc))
        if actualizado:
            registrar_aviso_inbox(actualizado)
        return build_result(
            tipo="job",
            estado="error",
            resumen={"verificados": 1, "superados": 0, "fallidos": 1, "advertencias": 0},
            incidencias=[
                {
                    "identificador": "JOB-001",
                    "tipo": "job",
                    "severidad": "error",
                    "referencia": job_id,
                    "detalle": f"no se pudo lanzar el worker: {exc}",
                }
            ],
            evidencia={
                "job_id": job_id,
                "correlacion": job.get("correlacion"),
                "estado_job": "error",
                "error": str(exc),
            },
        )

    return build_result(
        tipo="job",
        estado="ok",
        resumen={"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0},
        incidencias=[],
        evidencia={
            "http_status": 202,
            "job_id": job_id,
            "correlacion": job.get("correlacion"),
            "estado_job": "pendiente",
            "accion_agente": "FINALIZAR_TURNO",
            "polling_permitido": False,
            "comando": list(job.get("comando") or []),
            "recoger_con": f"norma jobs ver {job_id}",
            "inbox_cmd": "norma jobs inbox --clean",
        },
    )


def ejecutar_worker_job(job_id: str, argv_comando: list[str]) -> int:
    """Ejecuta el comando objetivo en segundo plano, persiste resultado e inbox."""
    actualizar_job(job_id, estado_job="ejecutando")
    env = dict(os.environ)
    env["NORMA_NO_AUTO_UPDATE"] = "1"
    env["NORMA_NO_AUTO_INTEGRATIONS"] = "1"
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "norma", *argv_comando],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            timeout=1800,
        )
        salida = (proc.stdout or "").strip()
        resultado: Any = None
        if salida:
            try:
                resultado = json.loads(salida)
            except ValueError:
                resultado = salida
        estado_job = "completado" if proc.returncode == 0 else "error"
        actualizado = actualizar_job(
            job_id,
            estado_job=estado_job,
            exit_code=int(proc.returncode),
            resultado=resultado,
            error=(proc.stderr or "").strip() or None,
        )
        if actualizado:
            registrar_aviso_inbox(actualizado)
        return int(proc.returncode)
    except Exception as exc:
        actualizado = actualizar_job(
            job_id,
            estado_job="error",
            exit_code=1,
            error=str(exc),
        )
        if actualizado:
            registrar_aviso_inbox(actualizado)
        return 1


def resultado_jobs_listar(limite: int = 20) -> dict[str, Any]:
    jobs = listar_jobs(limite=limite)
    return build_result(
        tipo="job",
        estado="ok",
        resumen={"verificados": len(jobs), "superados": len(jobs), "fallidos": 0, "advertencias": 0},
        incidencias=[],
        evidencia={"jobs": jobs, "directorio": str(directorio_jobs())},
    )


def resultado_jobs_ver(job_id: str) -> dict[str, Any]:
    job = leer_job(job_id)
    if job is None:
        return build_result(
            tipo="job",
            estado="error",
            resumen={"verificados": 1, "superados": 0, "fallidos": 1, "advertencias": 0},
            incidencias=[
                {
                    "identificador": "JOB-002",
                    "tipo": "job",
                    "severidad": "error",
                    "referencia": job_id,
                    "detalle": "job no encontrado",
                }
            ],
            evidencia={"job_id": job_id},
        )
    return build_result(
        tipo="job",
        estado="ok" if job.get("estado_job") != "error" else "error",
        resumen={"verificados": 1, "superados": 1 if job.get("estado_job") != "error" else 0, "fallidos": 1 if job.get("estado_job") == "error" else 0, "advertencias": 0},
        incidencias=[],
        evidencia=job,
    )


def resultado_jobs_inbox(*, limpiar: bool = False) -> dict[str, Any]:
    avisos = leer_inbox(limpiar=limpiar)
    return build_result(
        tipo="job",
        estado="ok",
        resumen={"verificados": len(avisos), "superados": len(avisos), "fallidos": 0, "advertencias": 0},
        incidencias=[],
        evidencia={"avisos": avisos, "limpiado": limpiar},
    )
