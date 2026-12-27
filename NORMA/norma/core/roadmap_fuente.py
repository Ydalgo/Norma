# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Fuente declarativa JSON versionable para propagar fases y tareas del roadmap.

Resuelve la paradoja entre `.gitignore` (`**/.norma/*.db`) y la automatizacion
`ROADMAP.md`/`CHANGELOG.md` (`P0-7` / `P2-6`): `.norma/roadmap.json` se versiona
en Git (legible en diff, portable y offline), y Python sincroniza sus altas y
bajas hacia `.norma/project.db` sin triggers SQL fragiles.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

RUTA_ROADMAP_JSON = ".norma/roadmap.json"


def cargar_roadmap_json(root: Path, rel_path: str = RUTA_ROADMAP_JSON) -> dict | None:
    """Carga `.norma/roadmap.json` si existe y es un objeto JSON valido."""
    ruta = Path(root).resolve() / rel_path
    if not ruta.is_file():
        return None
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return datos if isinstance(datos, dict) else None


def sincronizar_fases_desde_json(
    conn: sqlite3.Connection,
    datos: dict,
) -> tuple[int, int]:
    """Propaga altas y bajas de `fases` desde el JSON declarativo a `roadmap_phases`.

    Devuelve `(fases_activas, fases_eliminadas)`.
    """
    fases_raw = datos.get("fases")
    if not isinstance(fases_raw, list):
        return 0, 0

    ids_activos: set[str] = set()
    for orden, item in enumerate(fases_raw):
        if not isinstance(item, dict) or not item.get("id") or not item.get("nombre"):
            continue
        fid = str(item["id"])
        ids_activos.add(fid)
        conn.execute(
            """
            INSERT OR REPLACE INTO roadmap_phases (id, name, display_order, description)
            VALUES (?, ?, ?, ?)
            """,
            (fid, str(item["nombre"]), int(item.get("orden", orden)), str(item.get("descripcion", ""))),
        )

    existentes = {
        str(fila[0])
        for fila in conn.execute("SELECT id FROM roadmap_phases").fetchall()
    }
    a_borrar = sorted(existentes - ids_activos)
    for fid in a_borrar:
        conn.execute("DELETE FROM roadmap_phases WHERE id = ?", (fid,))
    conn.commit()
    return len(ids_activos), len(a_borrar)


def _asegurar_anclas_tareas(conn: sqlite3.Connection) -> tuple[str, str]:
    """Garantiza registros mínimos de project/requirement/assessment/finding para FKs."""
    fila_prj = conn.execute("SELECT id FROM project LIMIT 1").fetchone()
    project_id = str(fila_prj[0]) if fila_prj and fila_prj[0] else "PRJ-1"
    conn.execute(
        """
        INSERT OR IGNORE INTO project (id, name, description, profile_json)
        VALUES (?, 'NORMA', 'Proyecto gestionado por roadmap.json', '{}')
        """,
        (project_id,),
    )
    req_id = "REQ-ROADMAP-JSON"
    asm_id = "ASM-ROADMAP-JSON"
    fnd_id = "FND-ROADMAP-JSON"
    conn.execute(
        """
        INSERT OR IGNORE INTO project_requirements (id, title, applicability_status, criticality)
        VALUES (?, 'Trazabilidad declarativa del roadmap', 'APPLICABLE', 'MEDIA')
        """,
        (req_id,),
    )
    conn.execute(
        """
        INSERT OR IGNORE INTO assessments (id, project_id, catalog_id, catalog_version, profile_json)
        VALUES (?, ?, 'roadmap_json', '1.0', '{}')
        """,
        (asm_id, project_id),
    )
    conn.execute(
        """
        INSERT OR IGNORE INTO findings (id, requirement_id, assessment_id, description)
        VALUES (?, ?, ?, 'Origen declarativo .norma/roadmap.json')
        """,
        (fnd_id, req_id, asm_id),
    )
    return req_id, fnd_id


_SQL_UPSERT_TAREA = """
    INSERT INTO roadmap_tasks (
        id, finding_id, requirement_id, title, description,
        intrinsic_criticality, effective_priority, state,
        phase_id, release_version, completed_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(id) DO UPDATE SET
        title = excluded.title, description = excluded.description,
        intrinsic_criticality = excluded.intrinsic_criticality,
        effective_priority = excluded.effective_priority, state = excluded.state,
        phase_id = excluded.phase_id, release_version = excluded.release_version,
        completed_at = excluded.completed_at
"""
_ESTADOS_TAREA_VALIDOS = ("PENDING", "IN_PROGRESS", "BLOCKED", "COMPLETED", "CANCELLED")


def sincronizar_tareas_desde_json(conn: sqlite3.Connection, datos: dict) -> tuple[int, int]:
    """Propaga altas, cambios y bajas de `tareas` desde JSON a `roadmap_tasks` (AUD-008)."""
    tareas_raw = datos.get("tareas")
    if not isinstance(tareas_raw, list):
        return 0, 0

    req_id, fnd_id = _asegurar_anclas_tareas(conn)
    ids_activos: set[str] = set()
    for item in tareas_raw:
        if not isinstance(item, dict) or not item.get("id") or not item.get("titulo"):
            continue
        tid = str(item["id"]).strip()
        if not tid:
            continue
        ids_activos.add(tid)
        estado = str(item.get("estado") or "PENDING").strip().upper()
        estado = estado if estado in _ESTADOS_TAREA_VALIDOS else "PENDING"
        conn.execute(_SQL_UPSERT_TAREA, (
            tid, fnd_id, req_id, str(item["titulo"]), str(item.get("descripcion") or ""),
            str(item.get("criticidad") or "MEDIA").upper(), int(item.get("prioridad") or 0),
            estado, item.get("fase_id"), item.get("release_version"), item.get("completada_en"),
        ))

    existentes = {str(fila[0]) for fila in conn.execute("SELECT id FROM roadmap_tasks").fetchall()}
    a_borrar = sorted(existentes - ids_activos)
    for tid in a_borrar:
        conn.execute("DELETE FROM roadmap_tasks WHERE id = ?", (tid,))
    conn.commit()
    return len(ids_activos), len(a_borrar)


def reconstruir_fases_si_existe_json(
    root: Path,
    conn: sqlite3.Connection,
    rel_path: str = RUTA_ROADMAP_JSON,
) -> tuple[int, int] | None:
    """Sincroniza `roadmap_phases` (y `roadmap_tasks` si existe `tareas`) desde JSON."""
    datos = cargar_roadmap_json(root, rel_path)
    if datos is None:
        return None
    res_fases = sincronizar_fases_desde_json(conn, datos)
    if isinstance(datos.get("tareas"), list):
        sincronizar_tareas_desde_json(conn, datos)
    return res_fases


def resultado_roadmap_sync(repo: str | Path, *, check_only: bool = False) -> dict:
    """Ejecuta `check_sync` o `sync_all` y devuelve el sobre `norma/v1` único (CLI y MCP)."""
    from ..reporting.roadmap_sync import check_sync, sync_all
    from .output import build_result

    raiz = Path(repo)
    if check_only:
        roadmap_ok, changelog_ok = check_sync(raiz)
        ok = roadmap_ok and changelog_ok
        inc = [] if ok else [{
            "identificador": "ROADMAP-SYNC-001", "tipo": "roadmap", "severidad": "error",
            "referencia": "ROADMAP.md/CHANGELOG.md",
            "detalle": f"Deriva detectada: ROADMAP={'OK' if roadmap_ok else 'FALLO'}, CHANGELOG={'OK' if changelog_ok else 'FALLO'}",
        }]
        return build_result(
            tipo="roadmap_sync", estado="ok" if ok else "incidencias",
            resumen={"verificados": 2 if ok else 1, "superados": 2 if ok else 1, "fallidos": 0 if ok else 1, "advertencias": 0},
            incidencias=inc,
            evidencia={"check_only": True, "roadmap_ok": roadmap_ok, "changelog_ok": changelog_ok},
        )
    r_changed, c_changed = sync_all(raiz)
    return build_result(
        tipo="roadmap_sync", estado="ok",
        resumen={"verificados": 2, "superados": 2, "fallidos": 0, "advertencias": 0},
        incidencias=[],
        evidencia={"roadmap_changed": r_changed, "changelog_changed": c_changed},
    )
