# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Capa de almacenamiento de NORMA: rutas, espacio en disco, Git local, copias y migración."""

from .paths import (
    DatabaseConfig,
    PathResolver,
    get_global_db_path,
    get_project_db_path,
    get_ephemeral_db_path,
    get_backup_primary_path,
    get_backup_secondary_path,
    validate_path,
    ensure_directory,
)

from .disk_space import (
    DiskSpaceInfo,
    check_disk_space,
    estimate_operation_size,
    require_disk_space,
)

from .git_local import (
    GitLocalManager,
    GitLocalConfig,
    init_git_local,
    is_git_repo,
    git_status,
    git_add_commit,
)

from .backup import (
    BackupManager,
    BackupConfig,
    BackupManifest,
    BackupResult,
    create_backup,
    verify_backup,
    restore_backup,
    list_backups,
)

from .migration import (
    MigrationManager,
    MigrationPlan,
    MigrationResult,
    migrate_database,
    migrate_project_data,
)

__all__ = [
    # Rutas
    "DatabaseConfig",
    "PathResolver",
    "get_global_db_path",
    "get_project_db_path",
    "get_ephemeral_db_path",
    "get_backup_primary_path",
    "get_backup_secondary_path",
    "validate_path",
    "ensure_directory",
    # Espacio en disco
    "DiskSpaceInfo",
    "check_disk_space",
    "estimate_operation_size",
    "require_disk_space",
    # Git local
    "GitLocalManager",
    "GitLocalConfig",
    "init_git_local",
    "is_git_repo",
    "git_status",
    "git_add_commit",
    # Copias de seguridad
    "BackupManager",
    "BackupConfig",
    "BackupManifest",
    "BackupResult",
    "create_backup",
    "verify_backup",
    "restore_backup",
    "list_backups",
    # Migración
    "MigrationManager",
    "MigrationPlan",
    "MigrationResult",
    "migrate_database",
    "migrate_project_data",
]