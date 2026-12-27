# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Memoria de runs: registro append-only de ejecuciones en `.norma/runs.jsonl` y BD.

Formato v1 por línea (ver docs/IDEAS/NORMA_MEMORIA.md): run_id, timestamp
UTC, proyecto, rama, tipo/acción, estado, resumen, exit, bytes_salida y
tokens_est (bytes/4, estimación). Retención: `memoria.max_runs` en
`.norma/config.json` (defecto 1000; al superarlo se conservan las últimas).
El propio JSONL es la exportación. Registrar nunca rompe la acción.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from pathlib import Path
from typing import Optional

from ..dependencias import (
    MEMORIA_MAX_RUNS_DEFECTO,
    ahora_utc_iso,
    es_archivo_seguro,
    ruta_capa_norma,
    ruta_db_proyecto,
    ruta_runs,
)
from .cadena_runs import encadenar_entrada_run, verificar_cadena_runs  # noqa: F401
from .config import leer_config
from .git import run_git
from .locks import bloqueo_archivo
from .output import build_result, emit


def _rama(root: Path) -> str | None:
    proc = run_git(root, ["branch", "--show-current"])
    if proc.returncode != 0:
        return None
    rama = (proc.stdout or "").strip()
    return rama or None


def _get_project_id(root: Path) -> Optional[str]:
    """Obtiene el project_id de una BD de proyecto existente sin crearla ni migrarla."""
    db_path = ruta_db_proyecto(root)
    if not es_archivo_seguro(db_path):
        return None
    conn = None
    try:
        uri = f"{db_path.resolve().as_uri()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True)
        config = leer_config(root)
        proyecto_nombre = config.get("proyecto") or root.name
        fila = conn.execute(
            "SELECT id FROM project WHERE name = ?", (proyecto_nombre,)
        ).fetchone()
        return fila[0] if fila else None
    except Exception:
        return None
    finally:
        if conn is not None:
            conn.close()


def registrar_run(
    repo,
    resultado: dict,
    bytes_salida: int | None = None,
    exit_code: int | None = None,
    extra: dict | None = None,
) -> str | None:
    """Añade una línea a `.norma/runs.jsonl` y a la BD de proyecto; devuelve `run_id`."""
    try:
        root = Path(repo).resolve()
        if not root.is_dir():
            return None
        config = leer_config(root)
        memoria_cfg = config.get("memoria") or {}
        max_runs = memoria_cfg.get("max_runs") if isinstance(memoria_cfg, dict) else None
        if not isinstance(max_runs, int) or isinstance(max_runs, bool) or max_runs <= 0:
            max_runs = MEMORIA_MAX_RUNS_DEFECTO

        if bytes_salida is None:
            bytes_salida = len(emit(resultado).encode("utf-8"))
        if exit_code is None:
            exit_code = (
                1
                if resultado.get("estado") == "error"
                or resultado.get("resumen", {}).get("fallidos", 0) > 0
                else 0
            )

        run_id = uuid.uuid4().hex
        timestamp = ahora_utc_iso()

        incidencias_raw = resultado.get("incidencias") or []
        entrada = {
            "run_id": run_id,
            "timestamp": timestamp,
            "proyecto": config.get("proyecto") or root.name,
            "rama": _rama(root),
            "tipo": resultado.get("tipo"),
            "estado": resultado.get("estado"),
            "resumen": resultado.get("resumen", {}),
            "exit": exit_code,
            "bytes_salida": bytes_salida,
            "tokens_est": max(1, int(bytes_salida / 4)),
            "incidencias": list(incidencias_raw[:50]),
        }
        if isinstance(extra, dict):
            for clave, valor in extra.items():
                entrada.setdefault(str(clave), valor)

        # 1. Escribir a JSONL (compatibilidad, con bloqueo cooperativo)
        capa = ruta_capa_norma(root)
        capa.mkdir(parents=True, exist_ok=True)
        ruta = ruta_runs(root)
        with bloqueo_archivo(ruta):
            with ruta.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(encadenar_entrada_run(ruta, entrada), ensure_ascii=False) + "\n")

            if ruta.is_file():
                lineas = ruta.read_text(encoding="utf-8", errors="ignore").splitlines()
                if len(lineas) > max_runs:
                    ruta.write_text("\n".join(lineas[-max_runs:]) + "\n", encoding="utf-8")

        # 2. Escribir a BD de proyecto (memoria runs por proyecto)
        try:
            project_id = _get_project_id(root)
            if project_id:
                from norma.persistence.connection import ProjectDatabase
                from norma.persistence.repositories import SQLiteRunRepository
                from norma.domain.entities import Run

                db = ProjectDatabase(root)
                try:
                    db.initialize()
                    with db.transaction() as conn:
                        run_repo = SQLiteRunRepository(conn)

                        run = Run(
                            project_id=project_id,
                            run_id=run_id,
                            branch=entrada["rama"],
                            tipo=entrada["tipo"],
                            estado=entrada["estado"],
                            resumen=entrada["resumen"],
                            exit_code=exit_code,
                            bytes_output=bytes_salida,
                            tokens_est=entrada["tokens_est"],
                            extra_json=json.dumps(extra, ensure_ascii=False) if extra else "",
                            timestamp=timestamp,
                        )
                        run_repo.save(run)
                        run_repo.delete_old(project_id, max_runs)
                finally:
                    db.close()
        except Exception:
            pass  # Fallo silencioso en BD, pero JSONL ya se escribió

        return run_id
    except (OSError, TimeoutError, ValueError, TypeError, KeyError, AttributeError):
        return None


def _leer_runs_jsonl(root: Path) -> list[dict]:
    ruta = ruta_runs(root)
    if not es_archivo_seguro(ruta):
        return []
    entradas: list[dict] = []
    for linea in ruta.read_text(encoding="utf-8", errors="ignore").splitlines():
        linea = linea.strip()
        if not linea:
            continue
        try:
            obj = json.loads(linea)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and obj.get("run_id"):
            entradas.append(obj)
    return entradas


def listar_runs(repo: str | Path = ".", *, limit: int = 20) -> dict:
    """Lista los runs recientes almacenados en `.norma/runs.jsonl`."""
    root = Path(repo).resolve()
    entradas = _leer_runs_jsonl(root)
    tope = max(1, min(int(limit), 200))
    recientes = [
        {
            "run_id": e.get("run_id"),
            "timestamp": e.get("timestamp"),
            "tipo": e.get("tipo"),
            "estado": e.get("estado"),
            "resumen": e.get("resumen"),
            "exit": e.get("exit"),
            "tokens_est": e.get("tokens_est"),
        }
        for e in reversed(entradas[-tope:])
    ]
    return build_result(
        tipo="estado",
        estado="ok",
        resumen={"verificados": len(recientes), "superados": len(recientes), "fallidos": 0, "advertencias": 0},
        incidencias=[],
        evidencia={"total": len(entradas), "runs": recientes},
    )


def consultar_run(
    repo: str | Path = ".",
    run_id: str = "",
    *,
    incidencia_id: str | None = None,
) -> dict:
    """Recupera un run por ID (exacto o prefijo único) y filtra opcionalmente una incidencia."""
    root = Path(repo).resolve()
    buscado = (run_id or "").strip()
    if not buscado:
        return listar_runs(root)
    entradas = _leer_runs_jsonl(root)
    coincidencias = [e for e in entradas if e.get("run_id") == buscado]
    if not coincidencias:
        coincidencias = [e for e in entradas if str(e.get("run_id", "")).startswith(buscado)]
    if len(coincidencias) != 1:
        detalle = (
            f"run_id no encontrado: {buscado}"
            if not coincidencias
            else f"prefijo ambiguo ({len(coincidencias)} coincidencias): {buscado}"
        )
        return build_result(
            tipo="estado",
            estado="error",
            resumen={"verificados": 1, "superados": 0, "fallidos": 1, "advertencias": 0},
            incidencias=[
                {
                    "identificador": "RUN-001",
                    "tipo": "estado",
                    "severidad": "error",
                    "referencia": buscado,
                    "detalle": detalle,
                }
            ],
            evidencia={"run_id": buscado},
        )
    entrada = coincidencias[0]
    incidencias = list(entrada.get("incidencias") or [])
    if incidencia_id:
        objetivo = incidencia_id.strip()
        incidencias = [
            i for i in incidencias if str(i.get("identificador", "")) == objetivo
        ]
    return build_result(
        tipo="estado",
        estado=str(entrada.get("estado") or "ok"),
        resumen=entrada.get("resumen") or {"verificados": 0, "superados": 0, "fallidos": 0, "advertencias": 0},
        incidencias=incidencias,
        evidencia={
            "run_id": entrada.get("run_id"),
            "timestamp": entrada.get("timestamp"),
            "rama": entrada.get("rama"),
            "tipo_original": entrada.get("tipo"),
            "exit": entrada.get("exit"),
            "tokens_est": entrada.get("tokens_est"),
        },
    )
