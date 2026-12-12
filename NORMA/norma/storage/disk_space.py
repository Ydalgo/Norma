# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Comprobación y gestión de espacio en disco para las operaciones de NORMA."""

from __future__ import annotations
import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Any, Optional, Tuple
from enum import Enum

from .paths import get_disk_space, ensure_directory, DatabaseConfig


class SpaceWarningLevel(str, Enum):
    """Niveles de aviso de espacio en disco."""
    OK = "OK"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"
    INSUFFICIENT = "INSUFFICIENT"


@dataclass
class DiskSpaceInfo:
    """Información de espacio en disco con nivel de aviso."""
    path: Path
    total_bytes: int
    free_bytes: int
    used_bytes: int
    warning_level: SpaceWarningLevel
    required_bytes: int = 0
    margin_bytes: int = 0
    message: str = ""

    @property
    def free_percent(self) -> float:
        if self.total_bytes == 0:
            return 0.0
        return (self.free_bytes / self.total_bytes) * 100

    @property
    def has_sufficient_space(self) -> bool:
        return self.warning_level in (SpaceWarningLevel.OK, SpaceWarningLevel.WARNING)

    def to_dict(self) -> dict:
        return {
            "path": str(self.path),
            "total_bytes": self.total_bytes,
            "free_bytes": self.free_bytes,
            "used_bytes": self.used_bytes,
            "free_percent": round(self.free_percent, 2),
            "warning_level": self.warning_level.value,
            "required_bytes": self.required_bytes,
            "margin_bytes": self.margin_bytes,
            "message": self.message,
        }


def check_disk_space(
    path: Path,
    required_bytes: int = 0,
    margin_percent: float = 10.0,
    margin_absolute: int = 100 * 1024 * 1024,  # Margen por defecto: 100 MB
    config: Optional[DatabaseConfig] = None,
) -> DiskSpaceInfo:
    """
    Comprueba el espacio en disco de una ruta con umbrales configurables.

    Argumentos:
        path: Ruta a comprobar
        required_bytes: Mínimo de bytes necesarios para la operación
        margin_percent: Aviso si el espacio libre queda por debajo de este porcentaje
        margin_absolute: Aviso si el espacio libre queda por debajo de este valor absoluto
        config: Configuración de bases de datos opcional para rutas por defecto

    Devuelve:
        DiskSpaceInfo con nivel de aviso y detalles
    """
    space = get_disk_space(path)

    total = space.get("total", 0)
    free = space.get("free", 0)
    used = space.get("used", 0)

    # Calcula los umbrales
    margin_bytes = max(
        int(total * margin_percent / 100) if total > 0 else 0,
        margin_absolute,
    )
    required_total = required_bytes + margin_bytes

    # Determina el nivel de aviso
    if free < required_bytes:
        level = SpaceWarningLevel.INSUFFICIENT
        message = f"Espacio insuficiente: {free:,} bytes disponibles, {required_bytes:,} requeridos"
    elif free < required_total:
        level = SpaceWarningLevel.CRITICAL
        message = f"Espacio crítico: {free:,} bytes libres, margen requerido: {margin_bytes:,} bytes"
    elif free < required_bytes * 2:
        level = SpaceWarningLevel.WARNING
        message = f"Espacio bajo: {free:,} bytes libres"
    else:
        level = SpaceWarningLevel.OK
        message = f"Espacio suficiente: {free:,} bytes libres"

    return DiskSpaceInfo(
        path=Path(path),
        total_bytes=total,
        free_bytes=free,
        used_bytes=used,
        warning_level=level,
        required_bytes=required_total,
        margin_bytes=margin_bytes,
        message=message,
    )


def estimate_operation_size(
    operation_type: str,
    item_count: int = 1,
    avg_item_size: Optional[int] = None,
) -> int:
    """
    Estima el espacio en disco necesario para una operación.

    Argumentos:
        operation_type: Tipo de operación (backup, migration, indexing, etc.)
        item_count: Número de elementos
        avg_item_size: Tamaño medio por elemento en bytes

    Devuelve:
        Bytes estimados necesarios
    """
    # Tamaños base por tipo de operación (bytes)
    base_sizes = {
        "backup": 50 * 1024 * 1024,  # 50 MB base
        "migration": 10 * 1024 * 1024,  # 10 MB base
        "indexing": 5 * 1024 * 1024,  # 5 MB base
        "evidence_collection": 1024 * 1024,  # 1 MB base
        "database_vacuum": 20 * 1024 * 1024,  # 20 MB base
    }

    base = base_sizes.get(operation_type, 10 * 1024 * 1024)

    if avg_item_size:
        return base + (avg_item_size * item_count)

    # Estimaciones por defecto por elemento
    per_item = {
        "backup": 1024 * 1024,  # 1 MB por elemento
        "migration": 512 * 1024,  # 512 KB por elemento
        "indexing": 256 * 1024,  # 256 KB por elemento
        "evidence_collection": 100 * 1024,  # 100 KB por elemento
        "database_vacuum": 0,  # Sin coste por elemento
    }.get(operation_type, 512 * 1024)

    return base + (per_item * item_count)


def require_disk_space(
    path: Path,
    required_bytes: int,
    operation_name: str = "operación",
    raise_on_insufficient: bool = True,
) -> DiskSpaceInfo:
    """
    Comprueba el espacio en disco y opcionalmente lanza excepción si es insuficiente.

    Argumentos:
        path: Ruta a comprobar
        required_bytes: Mínimo de bytes necesarios
        operation_name: Nombre de la operación para el mensaje de error
        raise_on_insufficient: Si se lanza excepción

    Devuelve:
        DiskSpaceInfo

    Lanza:
        RuntimeError: Si el espacio es insuficiente y raise_on_insufficient=True
    """
    info = check_disk_space(path, required_bytes)

    if not info.has_sufficient_space and raise_on_insufficient:
        raise RuntimeError(
            f"Espacio en disco insuficiente para {operation_name}: "
            f"{info.free_bytes:,} bytes disponibles, "
            f"{info.required_bytes:,} bytes requeridos. "
            f"{info.message}"
        )

    return info


def check_all_configured_paths(
    config: Optional[DatabaseConfig] = None,
    required_bytes: int = 100 * 1024 * 1024,  # 100 MB por defecto
) -> Dict[str, DiskSpaceInfo]:
    """
    Comprueba el espacio en disco de todas las rutas configuradas.

    Argumentos:
        config: Configuración de las bases de datos
        required_bytes: Mínimo de bytes necesarios por ruta

    Devuelve:
        Diccionario que asocia cada nombre de ruta con su DiskSpaceInfo
    """
    config = config or DatabaseConfig()
    results = {}

    paths_to_check = [
        ("global", config.global_dir),
        ("ephemeral", config.ephemeral_dir),
        ("backup_primary", config.backup_primary_dir),
    ]

    if config.backup_secondary_dir:
        paths_to_check.append(("backup_secondary", config.backup_secondary_dir))

    for name, path in paths_to_check:
        try:
            ensure_directory(path)
            results[name] = check_disk_space(path, required_bytes)
        except Exception as e:
            results[name] = DiskSpaceInfo(
                path=path,
                total_bytes=0,
                free_bytes=0,
                used_bytes=0,
                warning_level=SpaceWarningLevel.INSUFFICIENT,
                message=f"Error al comprobar la ruta: {e}",
            )

    return results


def format_bytes(bytes_value: int) -> str:
    """Formatea bytes como cadena legible para personas."""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if bytes_value < 1024:
            return f"{bytes_value:.1f} {unit}"
        bytes_value /= 1024
    return f"{bytes_value:.1f} PB"


def print_disk_space_report(info: DiskSpaceInfo) -> None:
    """Imprime un informe formateado del espacio en disco."""
    print(f"\n=== Espacio en disco: {info.path} ===")
    print(f"Total:    {format_bytes(info.total_bytes)}")
    print(f"Usado:    {format_bytes(info.used_bytes)} ({100 - info.free_percent:.1f}%)")
    print(f"Libre:    {format_bytes(info.free_bytes)} ({info.free_percent:.1f}%)")
    print(f"Estado:   {info.warning_level.value}")
    print(f"Margen:   {format_bytes(info.margin_bytes)}")
    print(f"Mensaje:  {info.message}")
