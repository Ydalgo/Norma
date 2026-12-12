# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Event logger append-only para trazabilidad de cambios en roadmap y otros dominios."""

from __future__ import annotations
import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional


_EVENT_LOG_PATH: Optional[Path] = None
_LOCK = threading.Lock()


def configure_event_log(path: Path) -> None:
    """Configura la ruta del fichero de eventos (append-only JSONL)."""
    global _EVENT_LOG_PATH
    with _LOCK:
        _EVENT_LOG_PATH = path
        path.parent.mkdir(parents=True, exist_ok=True)


def _get_event_log_path() -> Optional[Path]:
    return _EVENT_LOG_PATH


def log_event(event_type: str, payload: dict[str, Any], project_id: Optional[str] = None) -> None:
    """Registra un evento en el log append-only JSONL.

    Args:
        event_type: Tipo de evento (p.ej. "roadmap.task.changed", "roadmap.phase.changed", "release.created")
        payload: Datos del evento (serializables a JSON)
        project_id: ID del proyecto asociado (opcional)
    """
    path = _get_event_log_path()
    if path is None:
        return  # Silencioso si no configurado

    event = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "type": event_type,
        "project_id": project_id,
        "payload": payload,
    }

    with _LOCK:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")


def log_task_changed(
    task_id: str,
    old_state: Optional[str],
    new_state: str,
    project_id: Optional[str] = None,
    **extra: Any,
) -> None:
    """Evento de cambio de estado de tarea de roadmap."""
    log_event(
        "roadmap.task.changed",
        {
            "task_id": task_id,
            "old_state": old_state,
            "new_state": new_state,
            **extra,
        },
        project_id=project_id,
    )


def log_phase_changed(phase_id: str, name: str, project_id: Optional[str] = None) -> None:
    """Evento de creación/actualización de fase de roadmap."""
    log_event(
        "roadmap.phase.changed",
        {"phase_id": phase_id, "name": name},
        project_id=project_id,
    )


def log_release_created(version: str, project_id: Optional[str] = None) -> None:
    """Evento de creación de release."""
    log_event(
        "release.created",
        {"version": version},
        project_id=project_id,
    )


def iter_events(path: Optional[Path] = None) -> list[dict[str, Any]]:
    """Lee todos los eventos del log (para auditoría/debugging)."""
    target = path or _get_event_log_path()
    if target is None or not target.exists():
        return []

    events = []
    with target.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                events.append(json.loads(line))
    return events


def iter_events_by_type(event_type: str, path: Optional[Path] = None) -> list[dict[str, Any]]:
    """Filtra eventos por tipo."""
    return [e for e in iter_events(path) if e.get("type") == event_type]
