# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Generación de identificadores estables para las entidades del dominio.

Usa un formato similar a UUIDv7: marca de tiempo (48 bits) + aleatorio (74 bits) + versión (4 bits) + variante (2 bits).
Como la biblioteca estándar de Python no dispone de UUIDv7, se codifica la marca de tiempo en los primeros 12 caracteres hexadecimales de un UUIDv4.
Formato: {prefix}-{timestamp_hex}-{random_hex}
"""

from __future__ import annotations

import uuid
import time
import threading
from typing import Final

# Prefijos por tipo de entidad (3-4 chars, legibles)
ID_PREFIX_REQUIREMENT: Final = "REQ"
ID_PREFIX_FINDING: Final = "FND"
ID_PREFIX_DECISION: Final = "DEC"
ID_PREFIX_EXCEPTION: Final = "EXC"
ID_PREFIX_TASK: Final = "TSK"
ID_PREFIX_EVIDENCE: Final = "EVD"
ID_PREFIX_PROJECT: Final = "PRJ"
ID_PREFIX_ASSESSMENT: Final = "ASM"

# Contador atómico para unicidad en mismo milisegundo
_counter_lock = threading.Lock()
_counter = 0
_last_timestamp = 0


def _timestamp_hex() -> str:
    """Genera componente temporal hex (12 chars = 48 bits ~ 8925 años)."""
    global _counter, _last_timestamp
    with _counter_lock:
        ms = int(time.time() * 1000)
        if ms == _last_timestamp:
            _counter += 1
        else:
            _counter = 0
            _last_timestamp = ms
        # 48 bits timestamp + 16 bits counter = 64 bits en 16 hex chars
        combined = (ms << 16) | (_counter & 0xFFFF)
        return f"{combined:016x}"


def _random_hex(length: int = 12) -> str:
    """Componente aleatorio hex."""
    return uuid.uuid4().hex[:length]


def generate_id(prefix: str) -> str:
    """Genera ID estable con prefijo: {PREFIX}-{timestamp16}-{random12}."""
    return f"{prefix}-{_timestamp_hex()}-{_random_hex()}"


def generate_requirement_id() -> str:
    return generate_id(ID_PREFIX_REQUIREMENT)


def generate_finding_id() -> str:
    return generate_id(ID_PREFIX_FINDING)


def generate_decision_id() -> str:
    return generate_id(ID_PREFIX_DECISION)


def generate_task_id() -> str:
    return generate_id(ID_PREFIX_TASK)


def generate_evidence_id() -> str:
    return generate_id(ID_PREFIX_EVIDENCE)


def generate_project_id() -> str:
    return generate_id(ID_PREFIX_PROJECT)


def generate_assessment_id() -> str:
    return generate_id(ID_PREFIX_ASSESSMENT)


def parse_id(entity_id: str) -> tuple[str, int, int] | None:
    """Parsea ID y devuelve (prefix, timestamp_ms, counter) o None si inválido."""
    try:
        parts = entity_id.split("-")
        if len(parts) != 3:
            return None
        prefix, ts_hex, _ = parts
        combined = int(ts_hex, 16)
        timestamp_ms = combined >> 16
        counter = combined & 0xFFFF
        return prefix, timestamp_ms, counter
    except (ValueError, IndexError):
        return None


def is_valid_id(entity_id: str, expected_prefix: str | None = None) -> bool:
    """Valida formato y opcionalmente prefijo."""
    parsed = parse_id(entity_id)
    if not parsed:
        return False
    prefix, _, _ = parsed
    if expected_prefix and prefix != expected_prefix:
        return False
    return True