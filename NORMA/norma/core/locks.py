# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Bloqueo cooperativo de ficheros entre procesos (Windows/Linux, stdlib).

Reutilizado por `core/jobs.py` (`inbox.jsonl`) y `core/runs.py` (`runs.jsonl`).
Recupera automáticamente bloqueos huérfanos (stale-lock por `mtime`) y lanza
`TimeoutError` si expira sin adquirir el bloqueo (nunca entra sin exclusión).
"""

from __future__ import annotations

import os
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


def _limpiar_si_huerfano(lock_path: Path, stale_s: float) -> bool:
    """Elimina `lock_path` si supera `stale_s` segundos de antigüedad."""
    try:
        edad = time.time() - lock_path.stat().st_mtime
    except OSError:
        return False
    if edad >= stale_s:
        try:
            lock_path.unlink()
            return True
        except OSError:
            return False
    return False


@contextmanager
def bloqueo_archivo(
    ruta: Path,
    *,
    timeout_s: float = 5.0,
    stale_s: float = 60.0,
) -> Iterator[None]:
    """Adquiere un `.lock` atómico (`O_CREAT | O_EXCL`) o lanza `TimeoutError`."""
    lock_path = Path(ruta).with_suffix(Path(ruta).suffix + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + max(0.01, float(timeout_s))
    fd: int | None = None

    while fd is None:
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_RDWR)
        except FileExistsError:
            if _limpiar_si_huerfano(lock_path, stale_s):
                continue
            if time.monotonic() >= deadline:
                raise TimeoutError(f"timeout esperando bloqueo: {lock_path}") from None
            time.sleep(0.02)

    try:
        yield
    finally:
        try:
            os.close(fd)
        except OSError:
            pass
        try:
            lock_path.unlink()
        except OSError:
            pass
