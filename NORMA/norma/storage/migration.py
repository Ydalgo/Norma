# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Gestión de migraciones para la capa de almacenamiento de NORMA."""

from __future__ import annotations
import hashlib
import json
import shutil
import sqlite3
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable
from enum import Enum
import threading

from .paths import DatabaseConfig, ensure_directory, get_disk_space
from .disk_space import check_disk_space, require_disk_space
from norma.dependencias import (
    CONFIG_FILE_NAME,
    PROJECT_DB_FILE_NAME,
    RUNS_FILE_NAME,
    directorio_backups_defecto,
    directorio_efimero_defecto,
    directorio_global_defecto,
)


class MigrationStatus(str, Enum):
    """Estado de la migración."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"
    SKIPPED = "skipped"


class MigrationType(str, Enum):
    """Tipo de migración."""
    SCHEMA = "schema"           # Cambios de esquema de la base de datos
    DATA = "data"               # Transformación de datos
    PATH = "path"               # Reubicación de rutas
    CONFIG = "config"           # Cambios de configuración
    FULL = "full"               # Migración completa


@dataclass
class MigrationStep:
    """Paso de migración individual."""
    id: str
    name: str
    migration_type: MigrationType
    description: str
    up_sql: Optional[str] = None  # SQL a aplicar
    down_sql: Optional[str] = None  # SQL a deshacer
    up_func: Optional[Callable] = None  # Función Python a aplicar
    down_func: Optional[Callable] = None  # Función Python a deshacer
    dependencies: List[str] = field(default_factory=list)  # Identificadores de paso de los que depende
    estimated_duration_seconds: int = 0
    requires_downtime: bool = False


@dataclass
class MigrationPlan:
    """Plan de ejecución de la migración."""
    id: str
    name: str
    description: str
    steps: List[MigrationStep] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    estimated_total_duration: int = 0

    def add_step(self, step: MigrationStep) -> "MigrationPlan":
        self.steps.append(step)
        self.estimated_total_duration += step.estimated_duration_seconds
        return self

    def get_execution_order(self) -> List[MigrationStep]:
        """Obtiene los pasos en orden topológico según sus dependencias."""
        # Ordenación topológica simple
        visited = set()
        order = []

        def visit(step_id: str):
            if step_id in visited:
                return
            visited.add(step_id)
            step = next(s for s in self.steps if s.id == step_id)
            for dep in step.dependencies:
                visit(dep)
            order.append(step)

        for step in self.steps:
            visit(step.id)

        return order


@dataclass
class MigrationStepResult:
    """Resultado de un paso de migración individual."""
    step_id: str
    status: MigrationStatus
    started_at: str
    completed_at: Optional[str] = None
    duration_seconds: float = 0.0
    error_message: str = ""
    details: Dict = field(default_factory=dict)


@dataclass
class MigrationResult:
    """Resultado de una ejecución de migración."""
    plan_id: str
    status: MigrationStatus
    started_at: str
    completed_at: Optional[str] = None
    total_duration_seconds: float = 0.0
    steps_completed: int = 0
    steps_failed: int = 0
    steps_skipped: int = 0
    step_results: List[MigrationStepResult] = field(default_factory=list)
    error_message: str = ""

    @property
    def success(self) -> bool:
        return self.status == MigrationStatus.COMPLETED

    @property
    def failed_steps(self) -> List[MigrationStepResult]:
        return [r for r in self.step_results if r.status == MigrationStatus.FAILED]


class MigrationManager:
    """Gestiona las migraciones de bases de datos y almacenamiento."""

    def __init__(self, config: Optional[DatabaseConfig] = None):
        self.config = config or DatabaseConfig()
        self._lock = threading.Lock()
        self._migration_history: List[MigrationResult] = []

    def create_plan(self, name: str, description: str) -> MigrationPlan:
        """Crea un plan de migración nuevo."""
        plan_id = f"PLN-{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}-{hashlib.sha256(name.encode()).hexdigest()[:8]}"
        return MigrationPlan(
            id=plan_id,
            name=name,
            description=description,
        )

    def execute_plan(
        self,
        plan: MigrationPlan,
        db_connection: Optional[sqlite3.Connection] = None,
        dry_run: bool = False,
    ) -> MigrationResult:
        """
        Ejecuta un plan de migración.

        Argumentos:
            plan: Plan de migración a ejecutar
            db_connection: Conexión de base de datos opcional (para migraciones de esquema)
            dry_run: Si es True, solo simula

        Devuelve:
            MigrationResult con los detalles de ejecución
        """
        with self._lock:
            result = MigrationResult(
                plan_id=plan.id,
                status=MigrationStatus.IN_PROGRESS,
                started_at=datetime.now(timezone.utc).isoformat(),
            )

            execution_order = plan.get_execution_order()

            for step in execution_order:
                step_result = self._execute_step(step, db_connection, dry_run)
                result.step_results.append(step_result)

                if step_result.status == MigrationStatus.FAILED:
                    result.status = MigrationStatus.FAILED
                    result.error_message = step_result.error_message
                    # Deshace los pasos completados
                    if not dry_run:
                        self._rollback_steps(result, plan)
                    break

                result.steps_completed += 1

            if result.status != MigrationStatus.FAILED:
                result.status = MigrationStatus.COMPLETED

            result.completed_at = datetime.now(timezone.utc).isoformat()
            start = datetime.fromisoformat(result.started_at.replace('Z', '+00:00'))
            end = datetime.fromisoformat(result.completed_at.replace('Z', '+00:00'))
            result.total_duration_seconds = (end - start).total_seconds()

            self._migration_history.append(result)
            return result

    def _execute_step(
        self,
        step: MigrationStep,
        db_connection: Optional[sqlite3.Connection],
        dry_run: bool,
    ) -> MigrationStepResult:
        """Ejecuta un paso de migración individual."""
        start_time = datetime.now(timezone.utc)
        result = MigrationStepResult(
            step_id=step.id,
            status=MigrationStatus.IN_PROGRESS,
            started_at=start_time.isoformat(),
        )

        try:
            if dry_run:
                result.status = MigrationStatus.SKIPPED
                result.details = {"dry_run": True}
                return result

            # Ejecuta la función up o el SQL
            if step.up_func:
                step.up_func()
            elif step.up_sql and db_connection:
                db_connection.executescript(step.up_sql)
                db_connection.commit()
            else:
                raise ValueError(f"El paso {step.id} no tiene función up ni SQL")

            result.status = MigrationStatus.COMPLETED

        except Exception as e:
            result.status = MigrationStatus.FAILED
            result.error_message = str(e)

        result.completed_at = datetime.now(timezone.utc).isoformat()
        result.duration_seconds = (datetime.now(timezone.utc) - start_time).total_seconds()
        return result

    def _rollback_steps(self, result: MigrationResult, plan: MigrationPlan) -> None:
        """Deshace los pasos completados en orden inverso."""
        completed_steps = [r for r in result.step_results if r.status == MigrationStatus.COMPLETED]

        for step_result in reversed(completed_steps):
            step = next(s for s in plan.steps if s.id == step_result.step_id)
            try:
                if step.down_func:
                    step.down_func()
                elif step.down_sql:
                    # Requeriría conexión a la base de datos
                    pass
                step_result = MigrationStepResult(
                    step_id=step.id,
                    status=MigrationStatus.ROLLED_BACK,
                    started_at=datetime.now(timezone.utc).isoformat(),
                    completed_at=datetime.now(timezone.utc).isoformat(),
                )
                # Se podría añadir a los resultados
            except Exception:
                pass  # Registra pero continúa el deshacer

    def migrate_database(
        self,
        from_path: Path,
        to_path: Path,
        migrations: List[MigrationStep],
        db_type: str = "sqlite",
        db_connection: Optional[sqlite3.Connection] = None,
    ) -> MigrationResult:
        """
        Migra la base de datos de una ruta a otra con migraciones de esquema.

        Argumentos:
            from_path: Ruta de la base de datos de origen
            to_path: Ruta de la base de datos de destino
            migrations: Lista de pasos de migración
            db_type: Tipo de base de datos (sqlite, postgresql, etc.)
            db_connection: Conexión existente opcional

        Devuelve:
            MigrationResult
        """
        # Crea el plan
        plan = self.create_plan(
            f"db_migration_{datetime.now(timezone.utc).strftime('%Y%m%d')}",
            f"Migra la base de datos {db_type} de {from_path} a {to_path}",
        )

        for migration in migrations:
            plan.add_step(migration)

        # Copia el fichero de la base de datos
        if not db_connection:
            shutil.copy2(from_path, to_path)

        # Crea conexión al destino
        conn = sqlite3.connect(to_path)
        conn.row_factory = sqlite3.Row

        try:
            # Ejecuta las migraciones
            result = self.execute_plan(plan, conn)
            return result
        finally:
            conn.close()

    def migrate_project_data(
        self,
        project_root: Path,
        old_norma_dir: Path,
        new_norma_dir: Path,
    ) -> MigrationResult:
        """
        Migra los datos del proyecto desde la estructura .norma antigua a la nueva.

        Gestiona la migración desde la estructura antigua de ficheros planos a la
        nueva estructura basada en SQLite con separación adecuada de ámbitos.
        """
        plan = self.create_plan(
            f"project_migration_{datetime.now(timezone.utc).strftime('%Y%m%d')}",
            f"Migra los datos del proyecto de {old_norma_dir} a {new_norma_dir}",
        )

        # Define los pasos de migración
        steps = [
            MigrationStep(
                id="create_dirs",
                name="Crear la nueva estructura de directorios",
                migration_type=MigrationType.PATH,
                description="Crea la nueva estructura de directorios .norma",
                up_func=lambda: self._create_new_structure(new_norma_dir),
                down_func=lambda: shutil.rmtree(new_norma_dir, ignore_errors=True),
            ),
            MigrationStep(
                id="migrate_config",
                name="Migrar la configuración",
                migration_type=MigrationType.DATA,
                description="Migra .norma/config.json al nuevo formato",
                up_func=lambda: self._migrate_config(old_norma_dir, new_norma_dir),
                dependencies=["create_dirs"],
            ),
            MigrationStep(
                id="migrate_runs",
                name="Migrar el historial de runs",
                migration_type=MigrationType.DATA,
                description="Migra runs.jsonl a SQLite",
                up_func=lambda: self._migrate_runs(old_norma_dir, new_norma_dir),
                dependencies=["create_dirs"],
            ),
            MigrationStep(
                id="migrate_evidence",
                name="Migrar los ficheros de evidencias",
                migration_type=MigrationType.PATH,
                description="Mueve los ficheros de evidencias a la nueva estructura",
                up_func=lambda: self._migrate_evidence(old_norma_dir, new_norma_dir),
                dependencies=["create_dirs"],
            ),
            MigrationStep(
                id="migrate_git",
                name="Migrar la configuración de Git",
                migration_type=MigrationType.CONFIG,
                description="Actualiza .gitignore y la configuración de Git",
                up_func=lambda: self._migrate_git_config(project_root, new_norma_dir),
                dependencies=["create_dirs"],
            ),
        ]

        for step in steps:
            plan.add_step(step)

        # Ejecuta el plan
        return self.execute_plan(plan)

    def _create_new_structure(self, new_norma_dir: Path) -> None:
        """Crea la nueva estructura de directorios .norma."""
        dirs = [
            new_norma_dir,
            new_norma_dir / "evidence",
            new_norma_dir / "backups",
            new_norma_dir / "cache",
            new_norma_dir / "cache" / "embeddings",
            new_norma_dir / "cache" / "search",
        ]
        for d in dirs:
            d.mkdir(parents=True, exist_ok=True)

    def _migrate_config(self, old_dir: Path, new_dir: Path) -> None:
        """Migra el fichero de configuración."""
        old_config = old_dir / CONFIG_FILE_NAME
        new_config = new_dir / CONFIG_FILE_NAME

        if old_config.exists():
            with open(old_config, "r", encoding="utf-8") as f:
                config = json.load(f)

            # Transforma al nuevo formato si es necesario
            # Añade campos nuevos con valores por defecto
            config.setdefault("version", 2)
            config.setdefault("storage", {
                "global_dir": str(directorio_global_defecto()),
                "ephemeral_dir": str(directorio_efimero_defecto()),
                "backup_primary_dir": str(directorio_backups_defecto()),
            })
            config.setdefault("git", {
                "enabled": True,
                "auto_commit": False,
            })
            config.setdefault("backup", {
                "enabled": True,
                "primary_dir": str(directorio_backups_defecto()),
                "retention_days": 90,
            })

            with open(new_config, "w", encoding="utf-8") as f:
                json.dump(config, f, ensure_ascii=False, indent=2)

    def _migrate_runs(self, old_dir: Path, new_dir: Path) -> None:
        """Migra runs.jsonl a SQLite."""
        old_runs = old_dir / RUNS_FILE_NAME
        new_db = new_dir / PROJECT_DB_FILE_NAME

        if not old_runs.exists():
            return

        conn = sqlite3.connect(new_db)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS runs (
                run_id TEXT PRIMARY KEY,
                timestamp TEXT NOT NULL,
                project TEXT,
                branch TEXT,
                tipo TEXT,
                estado TEXT,
                resumen TEXT,
                exit_code INTEGER,
                bytes_salida INTEGER,
                tokens_est INTEGER,
                extra TEXT
            )
        """)

        with open(old_runs, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    run = json.loads(line)
                    conn.execute("""
                        INSERT OR REPLACE INTO runs
                        (run_id, timestamp, project, branch, tipo, estado, resumen, exit_code, bytes_salida, tokens_est, extra)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        run.get("run_id"),
                        run.get("timestamp"),
                        run.get("proyecto"),
                        run.get("rama"),
                        run.get("tipo"),
                        run.get("estado"),
                        json.dumps(run.get("resumen")),
                        run.get("exit"),
                        run.get("bytes_salida"),
                        run.get("tokens_est"),
                        json.dumps({k: v for k, v in run.items() if k not in [
                            "run_id", "timestamp", "proyecto", "rama", "tipo", "estado",
                            "resumen", "exit", "bytes_salida", "tokens_est"
                        ]}),
                    ))
                except json.JSONDecodeError:
                    continue

        conn.commit()
        conn.close()

    def _migrate_evidence(self, old_dir: Path, new_dir: Path) -> None:
        """Migra los ficheros de evidencias."""
        old_evidence = old_dir / "evidence"
        new_evidence = new_dir / "evidence"

        if old_evidence.exists():
            new_evidence.mkdir(parents=True, exist_ok=True)
            for item in old_evidence.iterdir():
                if item.is_file():
                    shutil.move(str(item), str(new_evidence / item.name))
                elif item.is_dir():
                    shutil.move(str(item), str(new_evidence / item.name))

    def _migrate_git_config(self, project_root: Path, new_norma_dir: Path) -> None:
        """Actualiza la configuración de Git para la nueva estructura."""
        git_dir = project_root / ".git"
        if not git_dir.exists():
            return

        # Actualiza el .gitignore
        gitignore = project_root / ".gitignore"
        if gitignore.exists():
            content = gitignore.read_text(encoding="utf-8")
            # Añade los patrones nuevos de la nueva estructura
            new_patterns = [
                "\n# Nueva estructura de NORMA",
                ".norma/ephemeral/",
                ".norma/backups/",
                ".norma/cache/",
            ]
            for pattern in new_patterns:
                if pattern not in content:
                    content += "\n" + pattern
            gitignore.write_text(content, encoding="utf-8")

    def get_migration_history(self) -> List[MigrationResult]:
        """Obtiene el historial de migraciones."""
        return self._migration_history


def migrate_database(
    from_path: Path,
    to_path: Path,
    migrations: List[MigrationStep],
    config: Optional[DatabaseConfig] = None,
) -> MigrationResult:
    """Función de conveniencia para migrar la base de datos."""
    manager = MigrationManager(config)
    return manager.migrate_database(from_path, to_path, migrations)


def migrate_project_data(
    project_root: Path,
    old_norma_dir: Path,
    new_norma_dir: Path,
    config: Optional[DatabaseConfig] = None,
) -> MigrationResult:
    """Función de conveniencia para migrar los datos del proyecto."""
    manager = MigrationManager(config)
    return manager.migrate_project_data(project_root, old_norma_dir, new_norma_dir)


def create_migration_plan(name: str, description: str) -> MigrationPlan:
    """Crea un plan de migración nuevo."""
    manager = MigrationManager()
    return manager.create_plan(name, description)
