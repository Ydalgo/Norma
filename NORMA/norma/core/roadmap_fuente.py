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


def reconstruir_fases_si_existe_json(
    root: Path,
    conn: sqlite3.Connection,
    rel_path: str = RUTA_ROADMAP_JSON,
) -> tuple[int, int] | None:
    """Sincroniza `roadmap_phases` solo si existe `.norma/roadmap.json`."""
    datos = cargar_roadmap_json(root, rel_path)
    if datos is None:
        return None
    return sincronizar_fases_desde_json(conn, datos)
