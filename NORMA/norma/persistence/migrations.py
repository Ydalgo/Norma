# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Sistema de migraciones versionadas para las bases de datos de NORMA."""

from __future__ import annotations
import sqlite3
from dataclasses import dataclass
from typing import Callable, Optional
from datetime import datetime, timezone

from norma.dependencias import PROJECT_VERSION_DEFECTO


PERSISTENCE_SCHEMA_VERSION = 2


@dataclass
class Migration:
    """Paso de migración individual."""
    version: int
    description: str
    up: Callable[[sqlite3.Connection], None]
    down: Optional[Callable[[sqlite3.Connection], None]] = None


class MigrationManager:
    """Gestiona las migraciones de esquema para un ámbito de base de datos."""

    def __init__(self, conn: sqlite3.Connection, scope: str):
        self.conn = conn
        self.scope = scope  # 'global', 'project', 'catalog'
        self._ensure_version_table()

    def _ensure_version_table(self) -> None:
        """Garantiza que exista la tabla schema_version."""
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS schema_version (
                scope TEXT PRIMARY KEY,
                version INTEGER NOT NULL,
                applied_at TEXT NOT NULL DEFAULT (datetime('now')),
                description TEXT
            )
        """)
        self.conn.commit()

    def current_version(self) -> int:
        """Obtiene la versión actual del esquema."""
        row = self.conn.execute(
            "SELECT version FROM schema_version WHERE scope = ?",
            (self.scope,)
        ).fetchone()
        return row["version"] if row else 0

    def set_version(self, version: int, description: str = "") -> None:
        """Establece la versión del esquema."""
        now = datetime.now(timezone.utc).isoformat()
        self.conn.execute("""
            INSERT OR REPLACE INTO schema_version (scope, version, applied_at, description)
            VALUES (?, ?, ?, ?)
        """, (self.scope, version, now, description))
        self.conn.commit()

    def migrate(self, migrations: list[Migration], target_version: Optional[int] = None) -> int:
        """Aplica migraciones hasta target_version (o la más reciente)."""
        current = self.current_version()
        target = target_version or max(m.version for m in migrations)

        if current >= target:
            return current

        # Ordena las migraciones por versión
        sorted_migrations = sorted(migrations, key=lambda m: m.version)
        applied = 0

        for migration in sorted_migrations:
            if migration.version <= current:
                continue
            if migration.version > target:
                break

            import sys
            print(f"  Aplicando migración {migration.version}: {migration.description}", file=sys.stderr)
            try:
                migration.up(self.conn)
                self.set_version(migration.version, migration.description)
                applied += 1
            except Exception as e:
                raise RuntimeError(f"La migración {migration.version} falló: {e}") from e

        return self.current_version()

    def rollback(self, migrations: list[Migration], target_version: int) -> int:
        """Deshace migraciones hasta target_version."""
        current = self.current_version()

        if current <= target_version:
            return current

        # Ordena las migraciones por versión descendente
        sorted_migrations = sorted(migrations, key=lambda m: m.version, reverse=True)
        rolled_back = 0

        for migration in sorted_migrations:
            if migration.version <= target_version:
                break
            if migration.version > current:
                continue

            if migration.down is None:
                raise RuntimeError(f"La migración {migration.version} no tiene función de deshacer (down)")

            import sys
            print(f"  Deshaciendo migración {migration.version}: {migration.description}", file=sys.stderr)
            try:
                migration.down(self.conn)
                self.set_version(migration.version - 1, f"Deshacha {migration.description}")
                rolled_back += 1
            except Exception as e:
                raise RuntimeError(f"El deshacer {migration.version} falló: {e}") from e

        return self.current_version()


# =============================================================================
# MIGRACIONES GLOBALES
# =============================================================================

GLOBAL_MIGRATIONS: list[Migration] = [
    Migration(
        version=1,
        description="Esquema global inicial: core_rules, learned_knowledge, tablas del catálogo",
        up=lambda conn: None,  # Esquema creado en GlobalDatabase._create_schema
    ),
]


# =============================================================================
# MIGRACIONES DE PROYECTO
# =============================================================================

PROJECT_MIGRATIONS: list[Migration] = [
    Migration(
        version=1,
        description="Esquema de proyecto inicial: project, requirements, assessments, findings, decisions, tasks, evidences, relationships, runs",
        up=lambda conn: None,  # Esquema creado en ProjectDatabase._create_schema
    ),
    Migration(
        version=2,
        description="Roadmap fases y releases: phase_id, milestone_id, release_version en roadmap_tasks; tabla roadmap_phases",
        up=lambda conn: (
            # Añade columnas a roadmap_tasks
            conn.execute("ALTER TABLE roadmap_tasks ADD COLUMN phase_id TEXT"),
            conn.execute("ALTER TABLE roadmap_tasks ADD COLUMN milestone_id TEXT"),
            conn.execute("ALTER TABLE roadmap_tasks ADD COLUMN release_version TEXT"),
            # Crea tabla roadmap_phases
            conn.execute("""
                CREATE TABLE IF NOT EXISTS roadmap_phases (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    display_order INTEGER NOT NULL,
                    description TEXT
                )
            """),
            # Índices para consultas frecuentes
            conn.execute("CREATE INDEX IF NOT EXISTS idx_tasks_phase ON roadmap_tasks(phase_id)"),
            conn.execute("CREATE INDEX IF NOT EXISTS idx_tasks_milestone ON roadmap_tasks(milestone_id)"),
            conn.execute("CREATE INDEX IF NOT EXISTS idx_tasks_release ON roadmap_tasks(release_version)"),
            conn.commit()
        ),
        down=lambda conn: (
            conn.execute("DROP INDEX IF EXISTS idx_tasks_release"),
            conn.execute("DROP INDEX IF EXISTS idx_tasks_milestone"),
            conn.execute("DROP INDEX IF EXISTS idx_tasks_phase"),
            conn.execute("DROP TABLE IF EXISTS roadmap_phases"),
            # SQLite no soporta DROP COLUMN directamente; se ignora en down
            conn.commit()
        ),
    ),
    Migration(
        version=3,
        description="Versión del proyecto (SemVer): columna version en tabla project",
        up=lambda conn: (
            cursor := conn.execute("PRAGMA table_info(project)"),
            columns := [row[1] for row in cursor.fetchall()],
            conn.execute(f"ALTER TABLE project ADD COLUMN version TEXT NOT NULL DEFAULT '{PROJECT_VERSION_DEFECTO}'") if 'version' not in columns else None,
            conn.commit()
        ),
        down=lambda conn: (
            # SQLite no soporta DROP COLUMN directamente; se ignora en down
            conn.commit()
        ),
    ),
]


# =============================================================================
# MIGRACIONES DEL CATÁLOGO (subconjunto del global)
# =============================================================================

CATALOG_MIGRATIONS: list[Migration] = [
    Migration(
        version=1,
        description="Tablas del catálogo: jurisdictions, instruments, requirements, applicability_rules, dependencies, update_log",
        up=lambda conn: None,
    ),
]


# =============================================================================
# FUNCIONES DE EJECUCIÓN
# =============================================================================

def run_migrations(conn: sqlite3.Connection, scope: str, target_version: Optional[int] = None) -> int:
    """Ejecuta las migraciones de un ámbito dado."""
    migrations_map = {
        "global": GLOBAL_MIGRATIONS,
        "project": PROJECT_MIGRATIONS,
        "catalog": CATALOG_MIGRATIONS,
    }

    migrations = migrations_map.get(scope)
    if not migrations:
        raise ValueError(f"Ámbito de migración desconocido: {scope}")

    manager = MigrationManager(conn, scope)
    return manager.migrate(migrations, target_version)


def rollback_migrations(conn: sqlite3.Connection, scope: str, target_version: int) -> int:
    """Deshace las migraciones de un ámbito dado."""
    migrations_map = {
        "global": GLOBAL_MIGRATIONS,
        "project": PROJECT_MIGRATIONS,
        "catalog": CATALOG_MIGRATIONS,
    }

    migrations = migrations_map.get(scope)
    if not migrations:
        raise ValueError(f"Ámbito de migración desconocido: {scope}")

    manager = MigrationManager(conn, scope)
    return manager.rollback(migrations, target_version)


def get_migration_status_readonly(db_path, scope: str = "project") -> dict:
    """Lee el estado de migraciones sin crear ni modificar la base de datos."""
    from pathlib import Path

    ruta = Path(db_path)
    migrations_map = {
        "global": GLOBAL_MIGRATIONS,
        "project": PROJECT_MIGRATIONS,
        "catalog": CATALOG_MIGRATIONS,
    }
    migrations = migrations_map.get(scope, [])
    latest = max((m.version for m in migrations), default=0)
    try:
        existe = ruta.is_file()
    except OSError:
        existe = False
    info = {
        "scope": scope,
        "db": str(ruta),
        "exists": existe,
        "current_version": 0,
        "latest_version": latest,
        "pending": latest,
        "up_to_date": False,
        "error": None,
    }
    if not existe:
        return info

    conexion = None
    try:
        # Con immutable=1 SQLite no crea ficheros -shm/-wal al solo inspeccionar.
        # Si hay un WAL con cambios pendientes, se usa mode=ro normal para no
        # ignorar transacciones confirmadas.
        wal = ruta.with_name(ruta.name + "-wal")
        try:
            hay_wal = wal.is_file() and wal.stat().st_size > 0
        except OSError:
            hay_wal = False
        base_uri = ruta.resolve().as_uri()
        uri = f"{base_uri}?mode=ro" if hay_wal else f"{base_uri}?mode=ro&immutable=1"
        try:
            conexion = sqlite3.connect(uri, uri=True, timeout=0.5)
            tabla = conexion.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='schema_version'"
            ).fetchone()
        except sqlite3.Error:
            if conexion is not None:
                conexion.close()
                conexion = None
            if not hay_wal:
                raise
            # En sandboxes WAL puede fallar al abrir -shm en modo ro normal.
            conexion = sqlite3.connect(
                f"{base_uri}?mode=ro&immutable=1", uri=True, timeout=0.5
            )
            tabla = conexion.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='schema_version'"
            ).fetchone()
        if tabla:
            fila = conexion.execute(
                "SELECT version FROM schema_version WHERE scope = ?", (scope,)
            ).fetchone()
            if fila:
                info["current_version"] = int(fila[0])
    except sqlite3.Error as exc:
        info["error"] = str(exc)
    finally:
        if conexion is not None:
            conexion.close()

    info["pending"] = max(0, latest - info["current_version"])
    info["up_to_date"] = info["error"] is None and info["pending"] == 0
    return info


def get_migration_status(conn: sqlite3.Connection, scope: str) -> dict:
    """Obtiene el estado actual de las migraciones."""
    manager = MigrationManager(conn, scope)
    current = manager.current_version()

    migrations_map = {
        "global": GLOBAL_MIGRATIONS,
        "project": PROJECT_MIGRATIONS,
        "catalog": CATALOG_MIGRATIONS,
    }

    migrations = migrations_map.get(scope, [])
    latest = max(m.version for m in migrations) if migrations else 0

    return {
        "scope": scope,
        "current_version": current,
        "latest_version": latest,
        "pending": latest - current,
        "migrations": [
            {
                "version": m.version,
                "description": m.description,
                "applied": m.version <= current,
            }
            for m in migrations
        ],
    }
