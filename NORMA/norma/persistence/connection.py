# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Gestión de conexiones de base de datos para la capa de persistencia de NORMA.

Tres tipos de base de datos:
- GlobalDatabase: Core Knowledge + Learned Knowledge + Catálogo Regulatorio
- ProjectDatabase: Project Knowledge (equivalente a .norma/)
- EphemeralDatabase: Contexto Efímero (cachés, datos temporales, TTL)
"""

from __future__ import annotations
import sqlite3
import threading
import json
import time
from pathlib import Path
from contextlib import contextmanager
from typing import Optional, Iterator, Any
from dataclasses import dataclass

from norma.dependencias import (
    EPHEMERAL_DB_FILE_NAME,
    GLOBAL_DB_FILE_NAME,
    PROJECT_VERSION_DEFECTO,
    directorio_efimero_defecto,
    directorio_global_defecto,
    ruta_db_proyecto,
    ruta_eventos,
)


# =============================================================================
# CONFIGURACIÓN
# =============================================================================

# Rutas por defecto (configurables por entorno o configuración)
DEFAULT_GLOBAL_DIR = directorio_global_defecto()
DEFAULT_EPHEMERAL_DIR = directorio_efimero_defecto()

# Almacenamiento thread-local para conexiones
_thread_local = threading.local()

# Instancias globales (singletons por proceso)
_global_db: Optional["GlobalDatabase"] = None
_project_dbs: dict[str, "ProjectDatabase"] = {}
_ephemeral_db: Optional["EphemeralDatabase"] = None


# =============================================================================
# CONEXIÓN BASE
# =============================================================================

class DatabaseConnection:
    """Conexión SQLite base con configuración común."""

    def __init__(self, db_path: Path, readonly: bool = False, wal: bool = True):
        self.db_path = db_path
        self.readonly = readonly
        self.wal = wal
        self._conn: Optional[sqlite3.Connection] = None
        self._lock = threading.RLock()

    def connect(self) -> sqlite3.Connection:
        """Obtiene o crea la conexión (segura para hilos)."""
        with self._lock:
            if self._conn is None:
                # Garantiza que exista el directorio
                self.db_path.parent.mkdir(parents=True, exist_ok=True)

                # Abre la conexión con timeout corto para no bloquear en sandboxes
                if self.readonly:
                    uri = f"{self.db_path.resolve().as_uri()}?mode=ro"
                    try:
                        self._conn = sqlite3.connect(
                            uri, uri=True, check_same_thread=False, timeout=0.5
                        )
                        self._conn.execute("SELECT 1").fetchone()
                    except sqlite3.Error:
                        if self._conn is not None:
                            self._conn.close()
                        uri_imm = f"{self.db_path.resolve().as_uri()}?mode=ro&immutable=1"
                        self._conn = sqlite3.connect(
                            uri_imm, uri=True, check_same_thread=False, timeout=0.5
                        )
                else:
                    uri = f"file:{self.db_path}?mode=rwc"
                    self._conn = sqlite3.connect(
                        uri, uri=True, check_same_thread=False, timeout=0.5
                    )
                self._conn.row_factory = sqlite3.Row

                # Configura SQLite
                self._configure_connection(self._conn)

            return self._conn

    def _configure_connection(self, conn: sqlite3.Connection) -> None:
        """Aplica la configuración estándar de SQLite."""
        # Habilita las claves ajenas
        conn.execute("PRAGMA foreign_keys = ON")

        # Modo WAL para mejor concurrencia
        if self.wal:
            conn.execute("PRAGMA journal_mode = WAL")

        # Valores por defecto razonables
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.execute("PRAGMA temp_store = MEMORY")
        conn.execute("PRAGMA mmap_size = 268435456")  # 256MB

        # Tiempo de espera corto si está ocupada o restringida (0.5 segundos)
        conn.execute("PRAGMA busy_timeout = 500")

        # Registra funciones personalizadas
        self._register_functions(conn)

    def _register_functions(self, conn: sqlite3.Connection) -> None:
        """Registra funciones SQL personalizadas."""

        def json_extract_scalar(json_text: str, path: str) -> Any:
            """Extrae un valor escalar de un JSON."""
            try:
                data = json.loads(json_text)
                keys = path.lstrip("$.").split(".")
                for key in keys:
                    if key.endswith("]"):
                        # Índice de matriz
                        key, idx = key[:-1].split("[")
                        data = data[key][int(idx)]
                    else:
                        data = data[key]
                return data if not isinstance(data, (dict, list)) else json.dumps(data)
            except (json.JSONDecodeError, KeyError, IndexError, TypeError):
                return None

        def json_contains(json_text: str, search: str) -> int:
            """Comprueba si el JSON contiene el término buscado (búsqueda de texto simple)."""
            try:
                return 1 if search.lower() in json_text.lower() else 0
            except Exception:
                return 0

        conn.create_function("json_extract_scalar", 2, json_extract_scalar)
        conn.create_function("json_contains", 2, json_contains)

    def close(self) -> None:
        """Cierra la conexión."""
        with self._lock:
            if self._conn:
                self._conn.close()
                self._conn = None

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Gestor de contexto para transacciones explícitas serializadas con RLock."""
        with self._lock:
            conn = self.connect()
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise

    def execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        """Ejecuta una sentencia individual serializada con RLock."""
        with self._lock:
            return self.connect().execute(sql, params)

    def executemany(self, sql: str, params_list: list[tuple]) -> sqlite3.Cursor:
        """Ejecuta varias sentencias serializadas con RLock."""
        with self._lock:
            return self.connect().executemany(sql, params_list)

    def executescript(self, script: str) -> sqlite3.Cursor:
        """Ejecuta un script serializado con RLock."""
        with self._lock:
            return self.connect().executescript(script)


# =============================================================================
# BASE DE DATOS GLOBAL (Core + Learned + Catálogo)
# =============================================================================

class GlobalDatabase(DatabaseConnection):
    """Base de datos global de NORMA: Core Knowledge, Learned Knowledge y Catálogo Regulatorio."""

    def __init__(self, db_path: Optional[Path] = None):
        if db_path is None:
            db_path = DEFAULT_GLOBAL_DIR / GLOBAL_DB_FILE_NAME
        super().__init__(db_path)
        self._initialized = False

    def initialize(self, run_migrations: bool = True) -> None:
        """Inicializa el esquema de la base de datos."""
        if self._initialized:
            return

        conn = self.connect()
        self._create_schema(conn)
        if run_migrations:
            from .migrations import run_migrations as _run_migrations
            _run_migrations(conn, "global")
        self._initialized = True

    def _create_schema(self, conn: sqlite3.Connection) -> None:
        """Crea el esquema global."""
        # Seguimiento de versión del esquema
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS schema_version (
                scope TEXT PRIMARY KEY,  -- 'global', 'catalog', 'learned'
                version INTEGER NOT NULL,
                applied_at TEXT NOT NULL DEFAULT (datetime('now')),
                description TEXT
            );

            -- ================================================================
            -- CORE KNOWLEDGE (mantenido por NORMA)
            -- ================================================================

            CREATE TABLE IF NOT EXISTS core_rules (
                id TEXT PRIMARY KEY,           -- p. ej., 'RULE-SEC-001'
                type TEXT NOT NULL,            -- 'universal', 'technology', 'procedure'
                category TEXT NOT NULL,        -- 'security', 'architecture', 'data', etc.
                title TEXT NOT NULL,
                description TEXT,
                content TEXT,                  -- Contenido completo de la regla (markdown)
                version TEXT NOT NULL DEFAULT '1.0',
                source_file TEXT,              -- Fichero de origen en UNIVERSALES/
                hash TEXT,                     -- Hash del contenido para detectar cambios
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                is_active INTEGER NOT NULL DEFAULT 1
            );

            CREATE INDEX IF NOT EXISTS idx_core_rules_type_cat ON core_rules(type, category);
            CREATE INDEX IF NOT EXISTS idx_core_rules_active ON core_rules(is_active);

            -- ================================================================
            -- LEARNED KNOWLEDGE (promovido de proyectos con validación)
            -- ================================================================

            CREATE TABLE IF NOT EXISTS learned_knowledge (
                id TEXT PRIMARY KEY,           -- LK-<timestamp>-<random>
                source_project_id TEXT NOT NULL,
                content_type TEXT NOT NULL,    -- 'pattern', 'template', 'rule', 'decision'
                title TEXT NOT NULL,
                content TEXT NOT NULL,         -- Contenido JSON
                provenance TEXT NOT NULL,      -- JSON: origen, licencia, privacidad, autor
                restrictions TEXT NOT NULL,    -- JSON: allowed_uses, forbidden_uses
                validation_status TEXT NOT NULL DEFAULT 'PENDING',  -- PENDING, APPROVED, REJECTED
                validated_by TEXT,
                validated_at TEXT,
                promotion_date TEXT,
                hash TEXT NOT NULL,            -- Hash del contenido
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE INDEX IF NOT EXISTS idx_learned_status ON learned_knowledge(validation_status);
            CREATE INDEX IF NOT EXISTS idx_learned_type ON learned_knowledge(content_type);
            CREATE INDEX IF NOT EXISTS idx_learned_project ON learned_knowledge(source_project_id);

            -- ================================================================
            -- CATÁLOGO REGULATORIO (independiente, versionado)
            -- ================================================================

            CREATE TABLE IF NOT EXISTS catalog_jurisdictions (
                id TEXT PRIMARY KEY,           -- p. ej., 'EU', 'ES', 'ES-CT', 'ES-MD'
                parent_id TEXT,                -- Jerárquico
                name TEXT NOT NULL,
                level TEXT NOT NULL,           -- 'supranational', 'national', 'regional', 'local'
                code TEXT,                     -- Código ISO
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (parent_id) REFERENCES catalog_jurisdictions(id)
            );

            CREATE TABLE IF NOT EXISTS catalog_instruments (
                id TEXT PRIMARY KEY,           -- p. ej., 'RD-311-2022', 'REG-2024-1689'
                jurisdiction_id TEXT NOT NULL,
                type TEXT NOT NULL,            -- 'law', 'regulation', 'directive', 'standard', 'guide'
                title TEXT NOT NULL,
                official_id TEXT,              -- Número BOE, CELEX, ISBN, etc.
                official_url TEXT,
                language TEXT DEFAULT 'es',
                version TEXT NOT NULL,
                previous_version_id TEXT,
                publication_date TEXT,
                entry_into_force_date TEXT,
                application_date TEXT,
                repeal_date TEXT,
                status TEXT NOT NULL DEFAULT 'IN_FORCE',  -- IN_FORCE, REPEALED, SUPERSEDED, DRAFT
                authority_level TEXT,          -- 'binding', 'harmonized', 'voluntary', 'contractual'
                source_verification TEXT,      -- 'official', 'verified', 'unverified'
                reproduction_license TEXT,     -- Licencia para reproducir el contenido
                content_hash TEXT,             -- Hash del documento descargado
                downloaded_at TEXT,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (jurisdiction_id) REFERENCES catalog_jurisdictions(id),
                FOREIGN KEY (previous_version_id) REFERENCES catalog_instruments(id)
            );

            CREATE INDEX IF NOT EXISTS idx_instruments_jurisdiction ON catalog_instruments(jurisdiction_id);
            CREATE INDEX IF NOT EXISTS idx_instruments_status ON catalog_instruments(status);
            CREATE INDEX IF NOT EXISTS idx_instruments_type ON catalog_instruments(type);

            CREATE TABLE IF NOT EXISTS catalog_requirements (
                id TEXT PRIMARY KEY,           -- ID estable: REQ-<timestamp>-<random>
                instrument_id TEXT NOT NULL,
                instrument_version TEXT NOT NULL,
                article TEXT NOT NULL,
                annex TEXT,
                section TEXT,
                official_text TEXT,            -- Texto original (si la licencia lo permite)
                operative_paraphrase TEXT,     -- Paráfrasis operativa de NORMA
                obligated_subject TEXT NOT NULL,
                subject_role TEXT,             -- 'provider', 'deployer', 'controller', etc.
                applicability_condition TEXT,  -- JSON: condiciones de aplicabilidad
                criticality TEXT NOT NULL DEFAULT 'MEDIA',  -- CRITICA, ALTA, MEDIA, BAJA
                known_consequences TEXT,
                required_evidence TEXT,        -- Qué evidencia se necesita
                associated_controls TEXT,      -- Matriz JSON de identificadores de control
                automatic_verifier TEXT,       -- Nombre del módulo/función verificador
                requires_human_review INTEGER DEFAULT 0,
                requires_specialist INTEGER DEFAULT 0,
                implementation_status TEXT DEFAULT 'SUPPORTED',  -- SUPPORTED, PARTIAL, NOT_SUPPORTED, PENDING_ANALYSIS
                last_reviewed TEXT,
                validated_by TEXT,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (instrument_id) REFERENCES catalog_instruments(id)
            );

            CREATE INDEX IF NOT EXISTS idx_requirements_instrument ON catalog_requirements(instrument_id);
            CREATE INDEX IF NOT EXISTS idx_requirements_criticality ON catalog_requirements(criticality);
            CREATE INDEX IF NOT EXISTS idx_requirements_status ON catalog_requirements(implementation_status);

            CREATE TABLE IF NOT EXISTS catalog_applicability_rules (
                id TEXT PRIMARY KEY,
                requirement_id TEXT NOT NULL,
                rule_type TEXT NOT NULL,       -- 'include', 'exclude', 'conditional'
                condition_json TEXT NOT NULL,  -- Condición estructurada
                description TEXT,
                confidence REAL DEFAULT 1.0,   -- 0.0-1.0
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (requirement_id) REFERENCES catalog_requirements(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS catalog_dependencies (
                id TEXT PRIMARY KEY,
                source_requirement_id TEXT NOT NULL,
                target_requirement_id TEXT NOT NULL,
                dependency_type TEXT NOT NULL,  -- 'requires', 'conflicts', 'equivalent', 'supersedes'
                description TEXT,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (source_requirement_id) REFERENCES catalog_requirements(id) ON DELETE CASCADE,
                FOREIGN KEY (target_requirement_id) REFERENCES catalog_requirements(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_deps_source ON catalog_dependencies(source_requirement_id);
            CREATE INDEX IF NOT EXISTS idx_deps_target ON catalog_dependencies(target_requirement_id);

            -- ================================================================
            -- SEGUIMIENTO DE ACTUALIZACIONES DEL CATÁLOGO
            -- ================================================================

            CREATE TABLE IF NOT EXISTS catalog_update_log (
                id TEXT PRIMARY KEY,
                instrument_id TEXT NOT NULL,
                previous_version TEXT,
                new_version TEXT,
                change_type TEXT NOT NULL,     -- 'new', 'modified', 'repealed', 'correction'
                change_summary TEXT,
                detected_at TEXT NOT NULL DEFAULT (datetime('now')),
                reviewed_at TEXT,
                reviewed_by TEXT,
                promoted_at TEXT,
                promoted_by TEXT,
                impact_assessment TEXT,        -- JSON: perfiles y proyectos afectados
                FOREIGN KEY (instrument_id) REFERENCES catalog_instruments(id)
            );

            CREATE INDEX IF NOT EXISTS idx_updates_instrument ON catalog_update_log(instrument_id);
            CREATE INDEX IF NOT EXISTS idx_updates_status ON catalog_update_log(reviewed_at);

            -- ================================================================
            -- EVENTOS DE AUDITORÍA (global)
            -- ================================================================

            CREATE TABLE IF NOT EXISTS audit_events (
                id TEXT PRIMARY KEY,
                event_type TEXT NOT NULL,
                aggregate_id TEXT NOT NULL,
                aggregate_type TEXT NOT NULL,
                payload TEXT NOT NULL,         -- JSON
                actor TEXT NOT NULL,
                correlation_id TEXT,
                timestamp TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE INDEX IF NOT EXISTS idx_audit_aggregate ON audit_events(aggregate_type, aggregate_id);
            CREATE INDEX IF NOT EXISTS idx_audit_time ON audit_events(timestamp);
            CREATE INDEX IF NOT EXISTS idx_audit_correlation ON audit_events(correlation_id);
        """)
        conn.commit()


# =============================================================================
# BASE DE DATOS DE PROYECTO (Project Knowledge)
# =============================================================================

class ProjectDatabase(DatabaseConnection):
    """Base de datos específica de proyecto: Project Knowledge (equivalente a .norma/)."""

    def __init__(self, project_root: Path, db_path: Optional[Path] = None):
        if db_path is None:
            # Por defecto: .norma/project.db dentro del proyecto
            db_path = ruta_db_proyecto(project_root)
        super().__init__(db_path)
        self.project_root = project_root
        self._initialized = False

    def initialize(self, run_migrations: bool = True) -> None:
        """Inicializa el esquema de la base de datos de proyecto."""
        if self._initialized:
            return

        # Configura el log de eventos (append-only JSONL en .norma/events.jsonl)
        from .events import configure_event_log
        configure_event_log(ruta_eventos(self.project_root))

        conn = self.connect()
        self._create_schema(conn)
        if run_migrations:
            from .migrations import run_migrations as _run_migrations
            _run_migrations(conn, "project")
        self._initialized = True

    def _create_schema(self, conn: sqlite3.Connection) -> None:
        """Crea el esquema de proyecto."""
        conn.executescript(f"""
            CREATE TABLE IF NOT EXISTS schema_version (
                scope TEXT PRIMARY KEY,
                version INTEGER NOT NULL,
                applied_at TEXT NOT NULL DEFAULT (datetime('now')),
                description TEXT
            );

            -- ================================================================
            -- METADATOS DEL PROYECTO
            -- ================================================================

            CREATE TABLE IF NOT EXISTS project (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT,
                version TEXT NOT NULL DEFAULT '{PROJECT_VERSION_DEFECTO}',  -- Versión proyecto (SemVer)
                profile_json TEXT NOT NULL,    -- JSON: ProjectProfile
                config_json TEXT,              -- JSON: .norma/config.json
                schema_version INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            -- ================================================================
            -- REQUISITOS (instantánea por proyecto de los requisitos aplicables)
            -- ================================================================

            CREATE TABLE IF NOT EXISTS project_requirements (
                id TEXT PRIMARY KEY,           -- Copia del catálogo o específico del proyecto
                catalog_requirement_id TEXT,   -- Enlace al catálogo si aplica
                catalog_version TEXT,          -- Versión del catálogo en la instantánea
                instrument_id TEXT,
                instrument_version TEXT,
                article TEXT,
                title TEXT,
                operative_paraphrase TEXT,
                obligated_subject TEXT,
                subject_role TEXT,
                applicability_condition TEXT,
                applicability_status TEXT NOT NULL DEFAULT 'PENDING',  -- APPLICABLE, NOT_APPLICABLE, PENDING, UNKNOWN
                applicability_reason TEXT,
                applicability_evaluated_at TEXT,
                criticality TEXT NOT NULL DEFAULT 'MEDIA',
                implementation_status TEXT DEFAULT 'SUPPORTED',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE INDEX IF NOT EXISTS idx_proj_req_catalog ON project_requirements(catalog_requirement_id);
            CREATE INDEX IF NOT EXISTS idx_proj_req_applicability ON project_requirements(applicability_status);

            -- ================================================================
            -- EVALUACIONES
            -- ================================================================

            CREATE TABLE IF NOT EXISTS assessments (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                catalog_id TEXT NOT NULL,
                catalog_version TEXT NOT NULL,
                profile_json TEXT NOT NULL,    -- ProjectProfile en el momento de la evaluación
                global_state TEXT NOT NULL DEFAULT 'PENDIENTE',  -- CONFORME, NO_CONFORME, PENDIENTE, NO_VERIFICABLE
                total_controls INTEGER DEFAULT 0,
                conformes INTEGER DEFAULT 0,
                no_conformes INTEGER DEFAULT 0,
                pendientes INTEGER DEFAULT 0,
                no_aplica INTEGER DEFAULT 0,
                no_verificable INTEGER DEFAULT 0,
                excepciones INTEGER DEFAULT 0,
                started_at TEXT NOT NULL DEFAULT (datetime('now')),
                completed_at TEXT,
                evaluated_by TEXT DEFAULT 'agent',
                reviewed_by TEXT,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (project_id) REFERENCES project(id)
            );

            CREATE INDEX IF NOT EXISTS idx_assessments_project ON assessments(project_id);
            CREATE INDEX IF NOT EXISTS idx_assessments_catalog ON assessments(catalog_id, catalog_version);

            CREATE TABLE IF NOT EXISTS assessment_items (
                id TEXT PRIMARY KEY,
                assessment_id TEXT NOT NULL,
                requirement_id TEXT NOT NULL,
                state TEXT NOT NULL DEFAULT 'PENDIENTE',  -- ComplianceState
                finding_id TEXT,
                evidence_ids TEXT,           -- Matriz JSON
                notes TEXT,
                evaluated_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (assessment_id) REFERENCES assessments(id) ON DELETE CASCADE,
                FOREIGN KEY (requirement_id) REFERENCES project_requirements(id)
            );

            CREATE INDEX IF NOT EXISTS idx_items_assessment ON assessment_items(assessment_id);
            CREATE INDEX IF NOT EXISTS idx_items_requirement ON assessment_items(requirement_id);
            CREATE INDEX IF NOT EXISTS idx_items_state ON assessment_items(state);

            -- ================================================================
            -- HALLAZGOS
            -- ================================================================

            CREATE TABLE IF NOT EXISTS findings (
                id TEXT PRIMARY KEY,
                requirement_id TEXT NOT NULL,
                assessment_id TEXT NOT NULL,
                compliance_state TEXT NOT NULL DEFAULT 'PENDIENTE',
                intrinsic_criticality TEXT NOT NULL DEFAULT 'MEDIA',
                description TEXT NOT NULL,
                evidence_ids TEXT,           -- Matriz JSON
                finding_state TEXT NOT NULL DEFAULT 'OPEN',  -- OPEN, IN_TREATMENT, RESOLVED, FALSE_POSITIVE, ACCEPTED_RISK
                detected_at TEXT NOT NULL DEFAULT (datetime('now')),
                resolved_at TEXT,
                detected_by TEXT DEFAULT 'agent',
                decision_id TEXT,
                FOREIGN KEY (requirement_id) REFERENCES project_requirements(id),
                FOREIGN KEY (assessment_id) REFERENCES assessments(id)
            );

            CREATE INDEX IF NOT EXISTS idx_findings_req ON findings(requirement_id);
            CREATE INDEX IF NOT EXISTS idx_findings_assessment ON findings(assessment_id);
            CREATE INDEX IF NOT EXISTS idx_findings_compliance ON findings(compliance_state);
            CREATE INDEX IF NOT EXISTS idx_findings_state ON findings(finding_state);

            -- ================================================================
            -- DECISIONES
            -- ================================================================

            CREATE TABLE IF NOT EXISTS decisions (
                id TEXT PRIMARY KEY,
                finding_id TEXT NOT NULL,
                requirement_id TEXT NOT NULL,
                type TEXT NOT NULL,          -- TRATAMIENTO, EXCEPCION, ACEPTACION_RIESGO, NO_ACCION
                description TEXT NOT NULL,
                justification TEXT NOT NULL,
                state TEXT NOT NULL DEFAULT 'PROPOSED',  -- PROPOSED, APPROVED, REJECTED, EXPIRED, SUPERSEDED
                proposed_by TEXT DEFAULT 'agent',
                approved_by TEXT,
                proposed_at TEXT NOT NULL DEFAULT (datetime('now')),
                approved_at TEXT,
                expires_at TEXT,
                superseded_by_id TEXT,
                FOREIGN KEY (finding_id) REFERENCES findings(id),
                FOREIGN KEY (requirement_id) REFERENCES project_requirements(id)
            );

            CREATE INDEX IF NOT EXISTS idx_decisions_finding ON decisions(finding_id);
            CREATE INDEX IF NOT EXISTS idx_decisions_state ON decisions(state);
            CREATE INDEX IF NOT EXISTS idx_decisions_approved ON decisions(approved_by);

            -- ================================================================
            -- EXCEPCIONES
            -- ================================================================

            CREATE TABLE IF NOT EXISTS exceptions (
                id TEXT PRIMARY KEY,
                requirement_id TEXT NOT NULL,
                finding_id TEXT NOT NULL,
                decision_id TEXT NOT NULL,
                scope TEXT NOT NULL,
                review_condition TEXT NOT NULL,
                expires_at TEXT,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                created_by TEXT,
                FOREIGN KEY (requirement_id) REFERENCES project_requirements(id),
                FOREIGN KEY (finding_id) REFERENCES findings(id),
                FOREIGN KEY (decision_id) REFERENCES decisions(id)
            );

            CREATE INDEX IF NOT EXISTS idx_exceptions_active ON exceptions(is_active);
            CREATE INDEX IF NOT EXISTS idx_exceptions_expires ON exceptions(expires_at);

            -- ================================================================
            -- TAREAS DE ROADMAP
            -- ================================================================

            CREATE TABLE IF NOT EXISTS roadmap_tasks (
                id TEXT PRIMARY KEY,
                finding_id TEXT NOT NULL,
                requirement_id TEXT NOT NULL,
                decision_id TEXT,
                title TEXT NOT NULL,
                description TEXT,
                intrinsic_criticality TEXT NOT NULL DEFAULT 'MEDIA',
                effective_priority INTEGER DEFAULT 0,
                priority_explanation TEXT,
                depends_on TEXT,             -- Matriz JSON de IDs de tarea
                blocks TEXT,                 -- Matriz JSON de IDs de tarea
                acceptance_criteria TEXT,    -- Matriz JSON
                verification_commands TEXT,  -- Matriz JSON
                affected_files TEXT,         -- Matriz JSON
                required_evidence TEXT,      -- Matriz JSON
                state TEXT NOT NULL DEFAULT 'PENDING',  -- PENDING, IN_PROGRESS, BLOCKED, COMPLETED, CANCELLED
                assigned_to TEXT,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                started_at TEXT,
                completed_at TEXT,
                due_date TEXT,
                FOREIGN KEY (finding_id) REFERENCES findings(id),
                FOREIGN KEY (requirement_id) REFERENCES project_requirements(id),
                FOREIGN KEY (decision_id) REFERENCES decisions(id)
            );

            CREATE INDEX IF NOT EXISTS idx_tasks_finding ON roadmap_tasks(finding_id);
            CREATE INDEX IF NOT EXISTS idx_tasks_state ON roadmap_tasks(state);
            CREATE INDEX IF NOT EXISTS idx_tasks_priority ON roadmap_tasks(effective_priority DESC);

            -- ================================================================
            -- EVIDENCIAS
            -- ================================================================

            CREATE TABLE IF NOT EXISTS evidences (
                id TEXT PRIMARY KEY,
                finding_id TEXT NOT NULL,
                requirement_id TEXT NOT NULL,
                task_id TEXT,
                type TEXT NOT NULL DEFAULT 'DOCUMENTAL',  -- DOCUMENTAL, TECNICA, TESTIGO, PERICIAL, AUTOMATICA
                description TEXT,
                content_hash TEXT NOT NULL,
                content_ref TEXT NOT NULL,   -- Ruta, URL o referencia
                executed_by TEXT,            -- Comando, script, herramienta, persona
                parameters TEXT,             -- JSON
                environment TEXT,            -- JSON
                output TEXT,                 -- Salida de comando/prueba
                state TEXT NOT NULL DEFAULT 'COLLECTED',  -- COLLECTED, VALIDATED, REJECTED, EXPIRED
                validated_by TEXT,
                validated_at TEXT,
                collected_at TEXT NOT NULL DEFAULT (datetime('now')),
                expires_at TEXT,
                FOREIGN KEY (finding_id) REFERENCES findings(id),
                FOREIGN KEY (requirement_id) REFERENCES project_requirements(id),
                FOREIGN KEY (task_id) REFERENCES roadmap_tasks(id)
            );

            CREATE INDEX IF NOT EXISTS idx_evidences_finding ON evidences(finding_id);
            CREATE INDEX IF NOT EXISTS idx_evidences_task ON evidences(task_id);
            CREATE INDEX IF NOT EXISTS idx_evidences_state ON evidences(state);
            CREATE INDEX IF NOT EXISTS idx_evidences_hash ON evidences(content_hash);

            -- ================================================================
            -- RELACIONES (grafo de dependencias, trazabilidad)
            -- ================================================================

            CREATE TABLE IF NOT EXISTS relationships (
                id TEXT PRIMARY KEY,
                rel_type TEXT NOT NULL,
                source_id TEXT NOT NULL,
                target_id TEXT NOT NULL,
                weight REAL DEFAULT 1.0,
                metadata TEXT,               -- JSON
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE INDEX IF NOT EXISTS idx_rels_source ON relationships(source_id);
            CREATE INDEX IF NOT EXISTS idx_rels_target ON relationships(target_id);
            CREATE INDEX IF NOT EXISTS idx_rels_type ON relationships(rel_type);

            -- ================================================================
            -- EVENTOS DE AUDITORÍA (por proyecto)
            -- ================================================================

            CREATE TABLE IF NOT EXISTS audit_events (
                id TEXT PRIMARY KEY,
                event_type TEXT NOT NULL,
                aggregate_id TEXT NOT NULL,
                aggregate_type TEXT NOT NULL,
                payload TEXT NOT NULL,
                actor TEXT NOT NULL,
                correlation_id TEXT,
                timestamp TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE INDEX IF NOT EXISTS idx_audit_agg ON audit_events(aggregate_type, aggregate_id);
            CREATE INDEX IF NOT EXISTS idx_audit_time ON audit_events(timestamp);

            -- ================================================================
            -- MEMORIA DE RUNS (sustituye a .norma/runs.jsonl)
            -- ================================================================

            CREATE TABLE IF NOT EXISTS runs (
                id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL UNIQUE,
                project_id TEXT,
                branch TEXT,
                tipo TEXT NOT NULL,
                estado TEXT NOT NULL,
                resumen TEXT NOT NULL,       -- JSON
                exit_code INTEGER,
                bytes_output INTEGER,
                tokens_est INTEGER,
                extra_json TEXT,             -- Campos adicionales del experimento
                timestamp TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_runs_project ON runs(project_id);
            CREATE INDEX IF NOT EXISTS idx_runs_time ON runs(timestamp);
            CREATE INDEX IF NOT EXISTS idx_runs_tipo ON runs(tipo);
        """)
        conn.commit()


# =============================================================================
# BASE DE DATOS EFÍMERA (Contexto Efímero)
# =============================================================================

class EphemeralDatabase(DatabaseConnection):
    """Base de datos de contexto efímero: cachés, datos temporales y limpieza por TTL."""

    def __init__(self, db_path: Optional[Path] = None, default_ttl_seconds: int = 86400):
        if db_path is None:
            db_path = DEFAULT_EPHEMERAL_DIR / EPHEMERAL_DB_FILE_NAME
        super().__init__(db_path)
        self.default_ttl = default_ttl_seconds
        self._initialized = False

    def initialize(self) -> None:
        """Inicializa el esquema efímero."""
        if self._initialized:
            return

        conn = self.connect()
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS ephemeral_cache (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,         -- JSON
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                expires_at TEXT NOT NULL,    -- ISO8601
                access_count INTEGER DEFAULT 0,
                last_accessed TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_cache_expires ON ephemeral_cache(expires_at);

            CREATE TABLE IF NOT EXISTS ephemeral_embeddings (
                id TEXT PRIMARY KEY,
                source_type TEXT NOT NULL,   -- 'requirement', 'finding', 'document', 'code'
                source_id TEXT NOT NULL,
                model_name TEXT NOT NULL,
                embedding BLOB NOT NULL,     -- Vector serializado
                dimensions INTEGER NOT NULL,
                content_hash TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                expires_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_emb_source ON ephemeral_embeddings(source_type, source_id);
            CREATE INDEX IF NOT EXISTS idx_emb_expires ON ephemeral_embeddings(expires_at);

            CREATE TABLE IF NOT EXISTS ephemeral_search_results (
                id TEXT PRIMARY KEY,
                query_hash TEXT NOT NULL,
                query_text TEXT NOT NULL,
                results_json TEXT NOT NULL,  -- Matriz JSON de IDs de resultado con puntuaciones
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                expires_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_search_expires ON ephemeral_search_results(expires_at);
        """)
        conn.commit()
        self._initialized = True

    def set_cache(self, key: str, value: Any, ttl_seconds: Optional[int] = None) -> None:
        """Guarda una entrada de caché con TTL."""
        if not self._initialized:
            self.initialize()

        ttl = ttl_seconds or self.default_ttl
        expires_at = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() + ttl))
        now = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())

        self.execute("""
            INSERT OR REPLACE INTO ephemeral_cache (key, value, created_at, expires_at, access_count, last_accessed)
            VALUES (?, ?, ?, ?, 0, ?)
        """, (key, json.dumps(value), now, expires_at, now))

    def get_cache(self, key: str) -> Any:
        """Obtiene la entrada de caché si no ha expirado."""
        if not self._initialized:
            self.initialize()

        row = self.execute("""
            SELECT value, expires_at FROM ephemeral_cache WHERE key = ?
        """, (key,)).fetchone()

        if row:
            expires_at = row["expires_at"]
            if expires_at > time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()):
                # Actualiza estadísticas de acceso
                self.execute("""
                    UPDATE ephemeral_cache SET access_count = access_count + 1, last_accessed = ?
                    WHERE key = ?
                """, (time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()), key))
                return json.loads(row["value"])

        return None

    def delete_cache(self, key: str) -> bool:
        """Elimina una entrada de caché."""
        if not self._initialized:
            self.initialize()
        cursor = self.execute("DELETE FROM ephemeral_cache WHERE key = ?", (key,))
        return cursor.rowcount > 0

    def cleanup_expired(self) -> int:
        """Elimina las entradas expiradas. Devuelve el número eliminado."""
        if not self._initialized:
            self.initialize()
        now = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())
        total = 0
        for table in ["ephemeral_cache", "ephemeral_embeddings", "ephemeral_search_results"]:
            cursor = self.execute(f"DELETE FROM {table} WHERE expires_at <= ?", (now,))
            total += cursor.rowcount
        return total

    def store_embedding(self, source_type: str, source_id: str, model_name: str,
                        embedding: list[float], content_hash: str, ttl_seconds: Optional[int] = None) -> str:
        """Almacena un embedding vectorial."""
        if not self._initialized:
            self.initialize()

        import uuid
        emb_id = f"EMB-{uuid.uuid4().hex[:16]}"
        ttl = ttl_seconds or self.default_ttl
        expires_at = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() + ttl))
        now = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())

        # Serializa el embedding (JSON simple por ahora; se podría usar struct.pack en binario)
        emb_blob = json.dumps(embedding).encode()

        self.execute("""
            INSERT INTO ephemeral_embeddings (id, source_type, source_id, model_name, embedding, dimensions, content_hash, created_at, expires_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (emb_id, source_type, source_id, model_name, emb_blob, len(embedding), content_hash, now, expires_at))

        return emb_id

    def get_embeddings_for_source(self, source_type: str, source_id: str) -> list[dict]:
        """Obtiene los embeddings de una fuente."""
        if not self._initialized:
            self.initialize()

        rows = self.execute("""
            SELECT id, model_name, embedding, dimensions, content_hash, created_at
            FROM ephemeral_embeddings
            WHERE source_type = ? AND source_id = ? AND expires_at > ?
        """, (source_type, source_id, time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()))).fetchall()

        results = []
        for row in rows:
            results.append({
                "id": row["id"],
                "model_name": row["model_name"],
                "embedding": json.loads(row["embedding"].decode()),
                "dimensions": row["dimensions"],
                "content_hash": row["content_hash"],
                "created_at": row["created_at"],
            })
        return results


# =============================================================================
# FUNCIONES DE FABRICACIÓN
# =============================================================================

def get_global_db(custom_path: Optional[Path] = None) -> GlobalDatabase:
    """Obtiene o crea el singleton de la base de datos global."""
    global _global_db
    if _global_db is None:
        _global_db = GlobalDatabase(custom_path)
        _global_db.initialize()
    return _global_db


def get_project_db(project_root: Path, custom_path: Optional[Path] = None) -> ProjectDatabase:
    """Obtiene o crea la base de datos de proyecto."""
    key = str(project_root.resolve())
    if key not in _project_dbs:
        _project_dbs[key] = ProjectDatabase(project_root, custom_path)
        _project_dbs[key].initialize()
    return _project_dbs[key]


def get_ephemeral_db(custom_path: Optional[Path] = None, default_ttl: int = 86400) -> EphemeralDatabase:
    """Obtiene o crea el singleton de la base de datos efímera."""
    global _ephemeral_db
    if _ephemeral_db is None:
        _ephemeral_db = EphemeralDatabase(custom_path, default_ttl)
        _ephemeral_db.initialize()
    return _ephemeral_db


def close_all_databases() -> None:
    """Cierra todas las conexiones de base de datos."""
    global _global_db, _project_dbs, _ephemeral_db
    if _global_db:
        _global_db.close()
        _global_db = None
    for db in _project_dbs.values():
        db.close()
    _project_dbs.clear()
    if _ephemeral_db:
        _ephemeral_db.close()
        _ephemeral_db = None


@dataclass
class DatabaseConfig:
    """Configuración de las rutas de las bases de datos."""
    global_dir: Path = DEFAULT_GLOBAL_DIR
    ephemeral_dir: Path = DEFAULT_EPHEMERAL_DIR

    def global_db_path(self) -> Path:
        return self.global_dir / GLOBAL_DB_FILE_NAME

    def ephemeral_db_path(self) -> Path:
        return self.ephemeral_dir / EPHEMERAL_DB_FILE_NAME

    def project_db_path(self, project_root: Path) -> Path:
        return ruta_db_proyecto(project_root)
