# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Gestión de copias de seguridad para NORMA: doble copia, manifiestos, cifrado y verificación."""

from __future__ import annotations
import hashlib
import json
import shutil
import sqlite3
import tarfile
import tempfile
import os
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable
from enum import Enum
import threading

from .paths import DatabaseConfig, ensure_directory, get_disk_space
from .disk_space import check_disk_space, require_disk_space, DiskSpaceInfo, SpaceWarningLevel
from norma.dependencias import directorio_backups_defecto


class BackupType(str, Enum):
    """Tipo de copia de seguridad."""
    FULL = "full"
    INCREMENTAL = "incremental"
    DIFFERENTIAL = "differential"


class BackupStatus(str, Enum):
    """Estado de la copia de seguridad."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    VERIFIED = "verified"
    CORRUPTED = "corrupted"
    EXPIRED = "expired"


@dataclass
class BackupManifest:
    """Manifiesto de copia de seguridad con metadatos."""
    id: str
    backup_type: BackupType
    scope: str  # global, project, ephemeral
    identifier: str  # project_id, "global" o "ephemeral"
    source_paths: List[str]
    destination_path: str
    created_at: str
    completed_at: Optional[str] = None
    status: BackupStatus = BackupStatus.PENDING
    size_bytes: int = 0
    file_count: int = 0
    checksum: str = ""  # SHA-256 del archivo
    manifest_checksum: str = ""  # SHA-256 de este manifiesto
    encryption: bool = False
    encryption_algorithm: str = ""
    encryption_key_id: str = ""
    compression: str = "gzip"
    compression_level: int = 6
    source_disk_space: Optional[Dict] = None
    destination_disk_space: Optional[Dict] = None
    error_message: str = ""
    verified_at: Optional[str] = None
    verified_by: str = ""
    parent_backup_id: Optional[str] = None  # Para incremental/diferencial

    def to_dict(self) -> Dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict) -> "BackupManifest":
        return cls(**data)

    def calculate_checksum(self) -> str:
        """Calcula el checksum SHA-256 del manifiesto (excluyendo los campos de checksum)."""
        data = self.to_dict()
        data.pop("checksum", None)
        data.pop("manifest_checksum", None)
        content = json.dumps(data, sort_keys=True, ensure_ascii=False).encode()
        return hashlib.sha256(content).hexdigest()

    def verify_integrity(self) -> bool:
        """Verifica la integridad del manifiesto."""
        return self.manifest_checksum == self.calculate_checksum()


@dataclass
class BackupConfig:
    """Configuración de las copias de seguridad."""
    # Rutas
    primary_dir: Path
    secondary_dir: Optional[Path] = None

    # Retención
    max_backups: int = 10
    retention_days: int = 90
    max_total_size_gb: float = 10.0  # Tamaño total máximo de las copias

    # Compresión
    compression: str = "gzip"  # gzip, bz2, xz, none
    compression_level: int = 6

    # Cifrado (opcional)
    encryption_enabled: bool = False
    encryption_algorithm: str = "AES-256-GCM"
    encryption_key_id: str = ""  # Identificador de la clave

    # Verificación
    verify_after_create: bool = True
    verify_on_restore: bool = True

    # Planificación (para integración futura con el planificador)
    schedule_enabled: bool = False
    schedule_cron: str = "0 3 * * *"  # Diaria a las 3 de la mañana

    # Procesamiento en paralelo
    max_parallel_jobs: int = 1

    def __post_init__(self):
        if isinstance(self.primary_dir, str):
            self.primary_dir = Path(self.primary_dir)
        if self.secondary_dir and isinstance(self.secondary_dir, str):
            self.secondary_dir = Path(self.secondary_dir)


class BackupResult:
    """Resultado de una operación de copia de seguridad."""
    def __init__(
        self,
        success: bool,
        manifest: Optional[Any] = None,
        error: str = "",
        duration_seconds: float = 0.0,
    ):
        self.success = success
        self.manifest = manifest
        self.error = error
        self.duration_seconds = duration_seconds

    @property
    def backup_id(self) -> str:
        return self.manifest.id if self.manifest else ""


class BackupManager:
    """Gestiona las operaciones de copia: crear, verificar, restaurar y listar."""

    def __init__(self, config: BackupConfig):
        self.config = config
        self._lock = threading.Lock()
        self._active_backups: Dict[str, threading.Thread] = {}

        # Garantiza que existan los directorios
        ensure_directory(config.primary_dir)
        if config.secondary_dir:
            ensure_directory(config.secondary_dir)

    def create_backup(
        self,
        scope: str,
        identifier: str,
        source_paths: List[Path],
        backup_type: BackupType = BackupType.FULL,
        parent_backup_id: Optional[str] = None,
    ) -> BackupResult:
        """
        Crea una copia de seguridad de las rutas de origen.

        Argumentos:
            scope: Ámbito de la copia (global, project, ephemeral)
            identifier: Identificador único (project_id, "global", "ephemeral")
            source_paths: Lista de rutas de las que hacer copia
            backup_type: Tipo de copia
            parent_backup_id: Identificador de la copia padre para incremental/diferencial

        Devuelve:
            BackupResult con el manifiesto
        """
        start_time = datetime.now(timezone.utc)
        backup_id = f"BKP-{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}-{hashlib.sha256(f'{scope}{identifier}{start_time}'.encode()).hexdigest()[:8]}"

        with self._lock:
            # Comprueba el espacio en disco
            self._check_space_for_backup(source_paths)

            # Crea el manifiesto
            manifest = BackupManifest(
                id=backup_id,
                backup_type=backup_type,
                scope=scope,
                identifier=identifier,
                source_paths=[str(p) for p in source_paths],
                destination_path="",  # Se fija tras la creación
                created_at=datetime.now(timezone.utc).isoformat(),
                status=BackupStatus.IN_PROGRESS,
                parent_backup_id=parent_backup_id,
            )

            # Determina las rutas de destino
            timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            archive_name = f"{scope}_{identifier}_{backup_type.value}_{timestamp}.tar.gz"
            primary_dest = self.config.primary_dir / scope / identifier / archive_name
            ensure_directory(primary_dest.parent)

            secondary_dest = None
            if self.config.secondary_dir:
                secondary_dest = self.config.secondary_dir / scope / identifier / archive_name
                ensure_directory(secondary_dest.parent)

            manifest.destination_path = str(primary_dest)

            try:
                # Crea el archivo
                self._create_archive(source_paths, primary_dest)

                # Copia a la secundaria si está configurada
                if secondary_dest:
                    shutil.copy2(primary_dest, secondary_dest)

                # Calcula los checksums
                manifest.size_bytes = primary_dest.stat().st_size
                manifest.checksum = self._calculate_file_checksum(primary_dest)
                manifest.completed_at = datetime.now(timezone.utc).isoformat()
                manifest.status = BackupStatus.COMPLETED

                # Cuenta los ficheros
                manifest.file_count = self._count_files_in_archive(primary_dest)

                # Guarda el manifiesto
                manifest_path = primary_dest.with_suffix(".manifest.json")
                manifest.manifest_checksum = manifest.calculate_checksum()
                self._save_manifest(manifest, manifest_path)

                # Copia el manifiesto a la secundaria
                if secondary_dest:
                    shutil.copy2(manifest_path, secondary_dest.with_suffix(".manifest.json"))

                # Verifica si está habilitado (carga desde disco para verificar)
                if self.config.verify_after_create:
                    loaded_manifest = self._load_manifest(manifest_path)
                    verification = self.verify_backup(loaded_manifest)
                    if not verification:
                        manifest.status = BackupStatus.CORRUPTED
                        manifest.error_message = "La verificación falló tras la creación"
                        return BackupResult(False, manifest, "La verificación falló")
                    manifest.status = BackupStatus.VERIFIED
                    manifest.verified_at = datetime.now(timezone.utc).isoformat()

                # Limpia las copias antiguas
                self._cleanup_old_backups(scope, identifier)

                duration = (datetime.now(timezone.utc) - datetime.fromisoformat(manifest.created_at.replace('Z', '+00:00'))).total_seconds()
                return BackupResult(True, manifest, "", duration)

            except Exception as e:
                manifest.status = BackupStatus.FAILED
                manifest.error_message = str(e)
                manifest.completed_at = datetime.now(timezone.utc).isoformat()
                return BackupResult(False, manifest, str(e))

    def _create_archive(self, source_paths: List[Path], dest_path: Path) -> None:
        """Crea un archivo tar comprimido."""
        with tarfile.open(dest_path, f"w:gz", compresslevel=6) as tar:
            for src in source_paths:
                src = Path(src)
                if src.is_file():
                    tar.add(src, arcname=src.name)
                elif src.is_dir():
                    # Añade el contenido del directorio en la raíz del archivo (arcname=".")
                    tar.add(src, arcname=".", recursive=True)

    def _calculate_file_checksum(self, file_path: Path) -> str:
        """Calcula el checksum SHA-256 de un fichero."""
        sha256 = hashlib.sha256()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                sha256.update(chunk)
        return sha256.hexdigest()

    def _count_files_in_archive(self, archive_path: Path) -> int:
        """Cuenta los ficheros de un archivo tar."""
        count = 0
        with tarfile.open(archive_path, "r:gz") as tar:
            for member in tar.getmembers():
                if member.isfile():
                    count += 1
        return count

    def _save_manifest(self, manifest: BackupManifest, path: Path) -> None:
        """Guarda el manifiesto en un fichero."""
        with open(path, "w", encoding="utf-8") as f:
            json.dump(manifest.to_dict(), f, ensure_ascii=False, indent=2)

    def _load_manifest(self, path: Path) -> BackupManifest:
        """Carga el manifiesto desde un fichero."""
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return BackupManifest.from_dict(data)

    def verify_backup(self, manifest: BackupManifest) -> bool:
        """
        Verifica la integridad de una copia de seguridad.

        Argumentos:
            manifest: Manifiesto de la copia a verificar

        Devuelve:
            True si la verificación supera
        """
        try:
            # Intenta cargar primero el manifiesto desde disco (gestiona manifiestos en memoria)
            manifest_path = Path(manifest.destination_path).with_suffix(".manifest.json")
            if manifest_path.exists():
                loaded_manifest = self._load_manifest(manifest_path)
                # Verifica la integridad del manifiesto cargado
                if not loaded_manifest.verify_integrity():
                    return False
                manifest = loaded_manifest
            elif not manifest.verify_integrity():
                # Manifiesto en memoria sin copia en disco: verifica directamente
                return False

            # Comprueba que el archivo exista
            archive_path = Path(manifest.destination_path)
            if not archive_path.exists():
                return False

            # Verifica el checksum
            actual_checksum = self._calculate_file_checksum(archive_path)
            if actual_checksum != manifest.checksum:
                return False

            # Verifica la integridad del archivo
            with tarfile.open(manifest.destination_path, "r:gz") as tar:
                # Prueba a leer todos los miembros
                for member in tar.getmembers():
                    if member.isfile():
                        tar.extractfile(member).read()

            return True
        except Exception:
            return False

    def restore_backup(
        self,
        manifest: BackupManifest,
        destination: Path,
        overwrite: bool = False,
    ) -> bool:
        """
        Restaura una copia de seguridad en el destino.

        Argumentos:
            manifest: Manifiesto de la copia
            destination: Directorio de destino
            overwrite: Si se sobrescriben los ficheros existentes

        Devuelve:
            True si tiene éxito
        """
        if not self.config.verify_on_restore:
            pass  # Omite la verificación si está deshabilitada

        # Verifica antes de restaurar
        if not self.verify_backup(manifest):
            raise RuntimeError("La verificación de la copia falló antes de restaurar")

        dest = Path(destination)
        if dest.exists() and not overwrite:
            raise FileExistsError(f"El destino ya existe: {dest}")

        ensure_directory(dest)

        try:
            with tarfile.open(manifest.destination_path, "r:gz") as tar:
                if hasattr(tarfile, "data_filter"):
                    tar.extractall(dest, filter="data")
                else:
                    tar.extractall(dest)
            return True
        except Exception as e:
            raise RuntimeError(f"La restauración falló: {e}")

    def list_backups(
        self,
        scope: Optional[str] = None,
        identifier: Optional[str] = None,
        status: Optional[BackupStatus] = None,
    ) -> List[BackupManifest]:
        """
        Lista las copias de seguridad disponibles.

        Argumentos:
            scope: Filtra por ámbito
            identifier: Filtra por identificador
            status: Filtra por estado

        Devuelve:
            Lista de manifiestos de copias de seguridad
        """
        manifests = []

        search_dirs = [self.config.primary_dir]
        if self.config.secondary_dir:
            search_dirs.append(self.config.secondary_dir)

        for base_dir in search_dirs:
            if not base_dir.exists():
                continue

            for manifest_path in base_dir.rglob("*.manifest.json"):
                try:
                    manifest = self._load_manifest(manifest_path)

                    # Aplica los filtros
                    if scope and manifest.scope != scope:
                        continue
                    if identifier and manifest.identifier != identifier:
                        continue
                    if status and manifest.status != status:
                        continue

                    manifests.append(manifest)
                except Exception:
                    continue  # Omite los manifiestos corruptos

        # Ordena por fecha de creación (las más nuevas primero)
        manifests.sort(key=lambda m: m.created_at, reverse=True)
        return manifests

    def _cleanup_old_backups(self, scope: str, identifier: str) -> None:
        """Elimina las copias antiguas según la política de retención."""
        manifests = self.list_backups(scope=scope, identifier=identifier)

        # Ordena por fecha de creación (las más antiguas primero)
        manifests.sort(key=lambda m: m.created_at)

        # Elimina por número
        if len(manifests) > self.config.max_backups:
            to_remove = manifests[:-self.config.max_backups]
            for m in to_remove:
                self._delete_backup(m)

        # Elimina por antigüedad
        cutoff = datetime.now(timezone.utc) - timedelta(days=self.config.retention_days)
        for manifest in manifests:
            created = datetime.fromisoformat(manifest.created_at.replace('Z', '+00:00'))
            if created < cutoff:
                self._delete_backup(manifest)

        # Elimina por tamaño total
        total_size = sum(m.size_bytes for m in manifests)
        max_size = self.config.max_total_size_gb * 1024 * 1024 * 1024
        if total_size > max_size:
            # Elimina las más antiguas hasta quedar por debajo del límite
            for manifest in manifests:
                if total_size <= max_size:
                    break
                self._delete_backup(manifest)
                total_size -= manifest.size_bytes

    def _delete_backup(self, manifest: BackupManifest) -> None:
        """Elimina los ficheros de una copia de seguridad."""
        archive_path = Path(manifest.destination_path)
        manifest_path = archive_path.with_suffix(".manifest.json")

        try:
            if archive_path.exists():
                archive_path.unlink()
            if manifest_path.exists():
                manifest_path.unlink()
        except Exception:
            pass  # Mejor esfuerzo

    def _check_space_for_backup(self, source_paths: List[Path]) -> None:
        """Comprueba si hay espacio en disco suficiente para la copia."""
        total_source_size = 0
        for src in source_paths:
            if src.is_file():
                total_source_size += src.stat().st_size
            elif src.is_dir():
                for f in src.rglob("*"):
                    if f.is_file():
                        total_source_size += f.stat().st_size

        # Se necesita espacio para el origen + el archivo comprimido + el manifiesto + margen
        required = total_source_size * 2 + 100 * 1024 * 1024  # 2x + 100MB de margen

        # Comprueba la primaria
        primary_space = get_disk_space(self.config.primary_dir)
        if primary_space.get("free", 0) < required:
            raise RuntimeError(
                f"Espacio insuficiente en el directorio de copias primario: "
                f"{primary_space.get('free', 0):,} bytes libres, "
                f"{required:,} bytes necesarios"
            )

        # Comprueba la secundaria si está configurada
        if self.config.secondary_dir:
            secondary_space = get_disk_space(self.config.secondary_dir)
            if secondary_space.get("free", 0) < required:
                raise RuntimeError(
                    f"Espacio insuficiente en el directorio de copias secundario"
                )


def create_backup(
    scope: str,
    identifier: str,
    source_paths: List[Path],
    config: Optional[BackupConfig] = None,
    backup_type: BackupType = BackupType.FULL,
) -> BackupResult:
    """Función de conveniencia para crear una copia de seguridad."""
    config = config or BackupConfig(primary_dir=directorio_backups_defecto())
    manager = BackupManager(config)
    return manager.create_backup(scope, identifier, source_paths, backup_type)


def verify_backup(manifest: BackupManifest, config: Optional[BackupConfig] = None) -> bool:
    """Verifica un manifiesto de copia de seguridad."""
    config = config or BackupConfig(primary_dir=directorio_backups_defecto())
    manager = BackupManager(config)
    return manager.verify_backup(manifest)


def restore_backup(
    manifest: BackupManifest,
    destination: Path,
    config: Optional[BackupConfig] = None,
    overwrite: bool = False,
) -> bool:
    """Restaura una copia de seguridad en el destino."""
    config = config or BackupConfig(primary_dir=directorio_backups_defecto())
    manager = BackupManager(config)
    return manager.restore_backup(manifest, destination, overwrite)


def list_backups(
    scope: Optional[str] = None,
    identifier: Optional[str] = None,
    config: Optional[BackupConfig] = None,
) -> List[BackupManifest]:
    """Lista las copias de seguridad disponibles."""
    config = config or BackupConfig(primary_dir=directorio_backups_defecto())
    manager = BackupManager(config)
    return manager.list_backups(scope, identifier)
