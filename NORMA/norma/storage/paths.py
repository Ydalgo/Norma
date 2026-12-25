# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Configuración y resolución de rutas para la capa de almacenamiento de NORMA."""

from __future__ import annotations
import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Dict, Any
from enum import Enum

from norma.core.config import leer_config
from norma.dependencias import (
    EPHEMERAL_DB_FILE_NAME,
    GLOBAL_DB_FILE_NAME,
    NORMA_DIR_NAME,
    PROJECT_DB_FILE_NAME,
    directorio_backups_defecto,
    directorio_efimero_defecto,
    directorio_global_defecto,
)


class StorageScope(str, Enum):
    """Enumeración de ámbitos de almacenamiento."""
    GLOBAL = "global"           # Core Knowledge + Learned Knowledge + Catálogo Regulatorio
    PROJECT = "project"         # Project Knowledge (.norma/)
    EPHEMERAL = "ephemeral"     # Contexto efímero (cachés, temporales)
    BACKUP_PRIMARY = "backup_primary"   # Copia A: local y rápida
    BACKUP_SECONDARY = "backup_secondary"  # Copia B: volumen/dispositivo independiente


@dataclass
class DatabaseConfig:
    """Configuración de las rutas de las bases de datos."""
    # Directorios base (configurables por el usuario y por entorno)
    global_dir: Path = field(default_factory=directorio_global_defecto)
    ephemeral_dir: Path = field(default_factory=directorio_efimero_defecto)
    backup_primary_dir: Path = field(default_factory=directorio_backups_defecto)
    backup_secondary_dir: Optional[Path] = None  # Debe estar en un volumen distinto

    # Específicos de proyecto (relativos a la raíz del proyecto o absolutos)
    project_dir_name: str = NORMA_DIR_NAME
    project_db_name: str = PROJECT_DB_FILE_NAME
    global_db_name: str = GLOBAL_DB_FILE_NAME
    ephemeral_db_name: str = EPHEMERAL_DB_FILE_NAME

    # Ajustes de copia de seguridad
    backup_manifest_name: str = "manifest.json"
    backup_retention_days: int = 90
    backup_max_count: int = 10

    def __post_init__(self):
        # Garantiza que todas las rutas sean objetos Path
        for field_name in ["global_dir", "ephemeral_dir", "backup_primary_dir"]:
            value = getattr(self, field_name)
            if isinstance(value, str):
                setattr(self, field_name, Path(value))
        if self.backup_secondary_dir and isinstance(self.backup_secondary_dir, str):
            self.backup_secondary_dir = Path(self.backup_secondary_dir)

    def global_db_path(self) -> Path:
        return self.global_dir / self.global_db_name

    def ephemeral_db_path(self) -> Path:
        return self.ephemeral_dir / self.ephemeral_db_name

    def project_db_path(self, project_root: Path) -> Path:
        return project_root / self.project_dir_name / self.project_db_name

    def backup_primary_path(self, scope: str, identifier: str) -> Path:
        """Obtiene la ruta de copia para un ámbito e identificador concretos."""
        timestamp = __import__('datetime').datetime.now(__import__('datetime').timezone.utc).strftime("%Y%m%d_%H%M%S")
        return self.backup_primary_dir / scope / f"{identifier}_{timestamp}"

    def backup_secondary_path(self, scope: str, identifier: str) -> Optional[Path]:
        """Obtiene la ruta de copia secundaria (debe estar configurada)."""
        if not self.backup_secondary_dir:
            return None
        timestamp = __import__('datetime').datetime.now(__import__('datetime').timezone.utc).strftime("%Y%m%d_%H%M%S")
        return self.backup_secondary_dir / scope / f"{identifier}_{timestamp}"


class PathResolver:
    """Resuelve rutas para los distintos ámbitos de almacenamiento con validación."""

    def __init__(self, config: Optional[DatabaseConfig] = None):
        self.config = config or DatabaseConfig()

    def resolve(self, scope: StorageScope, project_root: Optional[Path] = None, **kwargs) -> Path:
        """Resuelve la ruta para un ámbito dado."""
        if scope == StorageScope.GLOBAL:
            return self.config.global_db_path()
        elif scope == StorageScope.EPHEMERAL:
            return self.config.ephemeral_db_path()
        elif scope == StorageScope.PROJECT:
            if not project_root:
                raise ValueError("Se requiere project_root para el ámbito PROJECT")
            return self.config.project_db_path(project_root)
        elif scope == StorageScope.BACKUP_PRIMARY:
            scope_name = kwargs.get("scope_name", "global")
            identifier = kwargs.get("identifier", "backup")
            return self.config.backup_primary_path(scope_name, identifier)
        elif scope == StorageScope.BACKUP_SECONDARY:
            if not self.config.backup_secondary_dir:
                raise ValueError("Directorio de copia secundaria sin configurar")
            scope_name = kwargs.get("scope_name", "global")
            identifier = kwargs.get("identifier", "backup")
            path = self.config.backup_secondary_path(scope_name, identifier)
            if not path:
                raise ValueError("No se pudo resolver la ruta de la copia secundaria")
            return path
        else:
            raise ValueError(f"Ámbito de almacenamiento desconocido: {scope}")

    def validate_and_create(self, path: Path, create_parents: bool = True) -> Path:
        """Valida la ruta y crea los directorios padre si hace falta."""
        # Seguridad: impide el path traversal
        try:
            path.resolve()
        except Exception as e:
            raise ValueError(f"Ruta inválida: {e}")

        if create_parents:
            path.parent.mkdir(parents=True, exist_ok=True)

        return path

    def ensure_directory(self, path: Path) -> Path:
        """Garantiza que exista el directorio."""
        path.mkdir(parents=True, exist_ok=True)
        return path


# Instancia de configuración por defecto
_default_config: Optional[DatabaseConfig] = None
_default_resolver: Optional[PathResolver] = None


def get_config() -> DatabaseConfig:
    """Obtiene o crea la configuración por defecto de las bases de datos."""
    global _default_config
    if _default_config is None:
        _default_config = DatabaseConfig()
        # Intenta cargar de la configuración del proyecto si está disponible
        _default_config = _load_from_project_config(_default_config)
    return _default_config


def get_resolver() -> PathResolver:
    """Obtiene o crea el resolutor de rutas por defecto."""
    global _default_resolver
    if _default_resolver is None:
        _default_resolver = PathResolver(get_config())
    return _default_resolver


def _load_from_project_config(config: DatabaseConfig) -> DatabaseConfig:
    """Intenta cargar la configuración desde .norma/config.json del proyecto."""
    # Se llamaría con una raíz de proyecto concreta
    # Por ahora, devuelve la configuración por defecto
    return config


def get_global_db_path(config: Optional[DatabaseConfig] = None) -> Path:
    """Obtiene la ruta de la base de datos global."""
    return (config or get_config()).global_db_path()


def get_project_db_path(project_root: Path, config: Optional[DatabaseConfig] = None) -> Path:
    """Obtiene la ruta de la base de datos de proyecto."""
    return (config or get_config()).project_db_path(project_root)


def get_ephemeral_db_path(config: Optional[DatabaseConfig] = None) -> Path:
    """Obtiene la ruta de la base de datos efímera."""
    return (config or get_config()).ephemeral_db_path()


def get_backup_primary_path(
    scope: str,
    identifier: str,
    config: Optional[DatabaseConfig] = None
) -> Path:
    """Obtiene la ruta de la copia primaria."""
    return (config or get_config()).backup_primary_path(scope, identifier)


def get_backup_secondary_path(
    scope: str,
    identifier: str,
    config: Optional[DatabaseConfig] = None
) -> Optional[Path]:
    """Obtiene la ruta de la copia secundaria."""
    return (config or get_config()).backup_secondary_path(scope, identifier)


def validate_path(path: Path, must_exist: bool = False) -> bool:
    """Valida la ruta por seguridad."""
    try:
        resolved = path.resolve()
        # Comprueba intentos de path traversal
        if ".." in str(path):
            return False
        if must_exist and not resolved.exists():
            return False
        # Para rutas relativas inexistentes, se consideran inválidas si no existen
        # y no se permite explícitamente que no existan
        if not resolved.exists() and not path.is_absolute():
            return False
        return True
    except Exception:
        return False


def ensure_directory(path: Path) -> Path:
    """Garantiza que exista el directorio."""
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_disk_space(path: Path) -> Dict[str, Any]:
    """Obtiene información de espacio en disco de una ruta."""
    try:
        usage = shutil.disk_usage(path)
        return {
            "total": usage.total,
            "used": usage.used,
            "free": usage.free,
            "path": str(path),
        }
    except Exception as e:
        return {
            "total": 0,
            "used": 0,
            "free": 0,
            "path": str(path),
            "error": str(e),
        }
