# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas de la capa de persistencia."""

import unittest
import tempfile
import shutil
from pathlib import Path

from norma.persistence.connection import (
    DatabaseConnection,
    GlobalDatabase,
    ProjectDatabase,
    EphemeralDatabase,
    DatabaseConfig,
    get_global_db,
    get_project_db,
    get_ephemeral_db,
    close_all_databases,
)
from norma.persistence.migrations import (
    MigrationManager,
    run_migrations,
    get_migration_status,
)
from norma.persistence.repositories import (
    SQLiteRequirementRepository,
    SQLiteProjectRepository,
    SQLiteFindingRepository,
    SQLiteDecisionRepository,
    SQLiteTaskRepository,
    SQLiteEvidenceRepository,
    SQLiteAssessmentRepository,
    SQLiteCatalogRepository,
    SQLiteKnowledgeRepository,
)
from norma.persistence.factories import (
    SQLiteRepositoryFactory,
    create_global_factory,
    create_project_factory,
    create_full_factory,
    global_context,
    project_context,
    full_context,
)
from norma.domain.entities import (
    Project,
    ProjectProfile,
    Requirement,
    Finding,
    Decision,
    Exception_,
    RoadmapTask,
    Evidence,
    Assessment,
    AssessmentItem,
)
from norma.domain.identifiers import (
    generate_requirement_id,
    generate_finding_id,
    generate_decision_id,
    generate_task_id,
    generate_evidence_id,
    generate_project_id,
    generate_assessment_id,
)
from norma.domain.states import (
    ComplianceState,
    RequirementState,
    FindingState,
    DecisionState,
    TaskState,
    EvidenceState,
)
from norma.domain.relationships import RelationshipType


class TestDatabaseConnection(unittest.TestCase):
    """Pruebas de las conexiones a bases de datos."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        close_all_databases()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_database_connection_basic(self):
        db_path = self.temp_dir / "test.db"
        conn = DatabaseConnection(db_path)
        conn.connect()

        # Crea la tabla
        conn.execute("CREATE TABLE test (id INTEGER PRIMARY KEY, value TEXT)")
        conn.execute("INSERT INTO test (value) VALUES (?)", ("hello",))

        # Consulta
        row = conn.execute("SELECT * FROM test WHERE value = ?", ("hello",)).fetchone()
        self.assertIsNotNone(row)
        self.assertEqual(row["value"], "hello")

        conn.close()

    def test_database_connection_context_manager(self):
        db_path = self.temp_dir / "test2.db"
        conn = DatabaseConnection(db_path)

        with conn.transaction() as c:
            c.execute("CREATE TABLE test (id INTEGER PRIMARY KEY, value TEXT)")
            c.execute("INSERT INTO test (value) VALUES (?)", ("world",))

        row = conn.execute("SELECT * FROM test WHERE value = ?", ("world",)).fetchone()
        self.assertEqual(row["value"], "world")

    def test_database_connection_rollback(self):
        db_path = self.temp_dir / "test3.db"
        conn = DatabaseConnection(db_path)

        conn.execute("CREATE TABLE test (id INTEGER PRIMARY KEY, value TEXT)")

        try:
            with conn.transaction() as c:
                c.execute("INSERT INTO test (value) VALUES (?)", ("should rollback",))
                raise ValueError("Provocar rollback")
        except ValueError:
            pass

        rows = conn.execute("SELECT * FROM test").fetchall()
        self.assertEqual(len(rows), 0)


class TestGlobalDatabase(unittest.TestCase):
    """Pruebas de la base de datos global."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        close_all_databases()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_global_database_initialization(self):
        db_path = self.temp_dir / "global.db"
        db = GlobalDatabase(db_path)
        db.initialize()

        # Comprueba que las tablas existen
        tables = db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        table_names = [t["name"] for t in tables]

        expected = [
            "schema_version", "core_rules", "learned_knowledge",
            "catalog_jurisdictions", "catalog_instruments",
            "catalog_requirements", "catalog_applicability_rules",
            "catalog_dependencies", "catalog_update_log", "audit_events"
        ]
        for t in expected:
            self.assertIn(t, table_names, f"Falta la tabla: {t}")

    def test_global_database_catalog_operations(self):
        db = GlobalDatabase(self.temp_dir / "global2.db")
        db.initialize()
        conn = db.connect()

        # Inserta una jurisdicción
        conn.execute("""
            INSERT INTO catalog_jurisdictions (id, name, level)
            VALUES (?, ?, ?)
        """, ("ES", "España", "national"))

        # Inserta un instrumento
        conn.execute("""
            INSERT INTO catalog_instruments (id, jurisdiction_id, type, title, version, status)
            VALUES (?, ?, ?, ?, ?, ?)
        """, ("RD-311-2022", "ES", "regulation", "ENS", "1.0", "IN_FORCE"))

        # Inserta un requisito
        conn.execute("""
            INSERT INTO catalog_requirements (id, instrument_id, instrument_version, article,
                operative_paraphrase, obligated_subject, subject_role, criticality)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, ("REQ-1", "RD-311-2022", "1.0", "Art. 32", "Cifrar datos", "Responsable", "CONTROLLER", "ALTA"))

        # Consulta
        req = conn.execute("SELECT * FROM catalog_requirements WHERE id = ?", ("REQ-1",)).fetchone()
        self.assertEqual(req["article"], "Art. 32")
        self.assertEqual(req["criticality"], "ALTA")


class TestProjectDatabase(unittest.TestCase):
    """Pruebas de la base de datos de proyecto."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.project_root = self.temp_dir / "myproject"
        self.project_root.mkdir()

    def tearDown(self):
        close_all_databases()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_project_database_initialization(self):
        db = ProjectDatabase(self.project_root)
        db.initialize()

        tables = db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        table_names = [t["name"] for t in tables]

        expected = [
            "schema_version", "project", "project_requirements",
            "assessments", "assessment_items", "findings",
            "decisions", "exceptions", "roadmap_tasks",
            "evidences", "relationships", "audit_events", "runs"
        ]
        for t in expected:
            self.assertIn(t, table_names, f"Falta la tabla: {t}")

    def test_project_crud(self):
        db = ProjectDatabase(self.project_root)
        db.initialize()
        conn = db.connect()

        # Crea el proyecto
        project_id = generate_project_id()
        profile_json = '{"pais_operacion": ["ES"], "sector": "tecnologia"}'

        conn.execute("""
            INSERT INTO project (id, name, description, profile_json)
            VALUES (?, ?, ?, ?)
        """, (project_id, "TestProj", "Test project", profile_json))

        # Lee el proyecto
        row = conn.execute("SELECT * FROM project WHERE id = ?", (project_id,)).fetchone()
        self.assertEqual(row["name"], "TestProj")

        # Actualiza
        conn.execute("UPDATE project SET description = ? WHERE id = ?", ("Updated", project_id))
        row = conn.execute("SELECT * FROM project WHERE id = ?", (project_id,)).fetchone()
        self.assertEqual(row["description"], "Updated")


class TestEphemeralDatabase(unittest.TestCase):
    """Pruebas de la base de datos efímera."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        close_all_databases()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_ephemeral_cache(self):
        db = EphemeralDatabase(self.temp_dir / "ephemeral.db", default_ttl_seconds=60)
        db.initialize()

        # Escribe en la caché
        db.set_cache("key1", {"data": "value1"}, ttl_seconds=120)
        db.set_cache("key2", "simple string", ttl_seconds=120)

        # Lee de la caché
        val1 = db.get_cache("key1")
        self.assertEqual(val1["data"], "value1")

        val2 = db.get_cache("key2")
        self.assertEqual(val2, "simple string")

        # Clave inexistente
        self.assertIsNone(db.get_cache("nonexistent"))

        # Elimina
        self.assertTrue(db.delete_cache("key1"))
        self.assertIsNone(db.get_cache("key1"))

    def test_ephemeral_embeddings(self):
        db = EphemeralDatabase(self.temp_dir / "ephemeral2.db", default_ttl_seconds=3600)
        db.initialize()

        emb_id = db.store_embedding(
            source_type="requirement",
            source_id="REQ-123",
            model_name="test-model",
            embedding=[0.1, 0.2, 0.3, 0.4],
            content_hash="sha256:abc123",
            ttl_seconds=3600
        )

        results = db.get_embeddings_for_source("requirement", "REQ-123")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["model_name"], "test-model")
        self.assertEqual(results[0]["embedding"], [0.1, 0.2, 0.3, 0.4])

    def test_cleanup_expired(self):
        db = EphemeralDatabase(self.temp_dir / "ephemeral3.db", default_ttl_seconds=1)
        db.initialize()

        db.set_cache("expired", "will expire", ttl_seconds=0)  # Caducidad inmediata
        db.set_cache("valid", "still valid", ttl_seconds=3600)

        import time
        time.sleep(1.1)  # Espera a que caduque

        deleted = db.cleanup_expired()
        self.assertGreaterEqual(deleted, 1)

        self.assertIsNone(db.get_cache("expired"))
        self.assertEqual(db.get_cache("valid"), "still valid")


class TestMigrations(unittest.TestCase):
    """Pruebas del sistema de migraciones."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        close_all_databases()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_migration_status(self):
        db = GlobalDatabase(self.temp_dir / "mig.db")
        db.initialize()
        conn = db.connect()

        status = get_migration_status(conn, "global")
        self.assertEqual(status["scope"], "global")
        self.assertEqual(status["current_version"], 1)
        self.assertEqual(status["latest_version"], 1)
        self.assertEqual(status["pending"], 0)

    def test_run_migrations(self):
        db = ProjectDatabase(self.temp_dir / "myproj")
        db.initialize()
        conn = db.connect()

        # Ejecuta las migraciones
        version = run_migrations(conn, "project")
        self.assertEqual(version, 3)

        # Comprueba la versión registrada
        status = get_migration_status(conn, "project")
        self.assertEqual(status["current_version"], 3)


class TestRepositories(unittest.TestCase):
    """Pruebas de las implementaciones de repositorios."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.project_root = self.temp_dir / "myproject"
        self.project_root.mkdir()

        # Inicializa ambas bases de datos
        self.global_db = GlobalDatabase(self.temp_dir / "global.db")
        self.global_db.initialize()

        self.project_db = ProjectDatabase(self.project_root)
        self.project_db.initialize()

        self.global_conn = self.global_db.connect()
        self.project_conn = self.project_db.connect()

        # Crea un proyecto de prueba para las claves ajenas
        self.test_project_id = self._create_test_project()

    def _create_test_project(self) -> str:
        """Crea un proyecto de prueba y devuelve su identificador."""
        project_id = generate_project_id()
        profile_json = '{"pais_operacion": ["ES"], "sector": "tecnologia"}'
        self.project_conn.execute("""
            INSERT INTO project (id, name, description, profile_json)
            VALUES (?, ?, ?, ?)
        """, (project_id, "TestProj", "Test project", profile_json))
        return project_id

    def _create_test_assessment(self, project_id: str) -> str:
        """Crea una evaluación de prueba y devuelve su identificador."""
        assessment_id = generate_assessment_id()
        profile_json = '{"pais_operacion": ["ES"]}'
        self.project_conn.execute("""
            INSERT INTO assessments (id, project_id, catalog_id, catalog_version, profile_json)
            VALUES (?, ?, ?, ?, ?)
        """, (assessment_id, project_id, "CAT-ES", "1.0", profile_json))
        return assessment_id

    def _create_test_project_requirement(self, project_id: str, requirement_id: str = "REQ-123") -> str:
        """Crea un requisito de proyecto de prueba (instantánea) y devuelve su identificador."""
        proj_req_id = requirement_id  # Usa el mismo identificador por simplicidad
        self.project_conn.execute("""
            INSERT INTO project_requirements (id, catalog_requirement_id, catalog_version, instrument_id, instrument_version, article, title, operative_paraphrase, obligated_subject, subject_role, applicability_condition, applicability_status, criticality, implementation_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (proj_req_id, requirement_id, "1.0", "TEST-INST", "1.0", "Art. 1", "Test Req", "Test paraphrase", "Subject", "ROLE", "{}", "APPLICABLE", "MEDIA", "SUPPORTED"))
        return proj_req_id

    def _create_test_finding(self, assessment_id: str, requirement_id: str = "REQ-123") -> str:
        """Crea un hallazgo de prueba y devuelve su identificador."""
        # Primero asegura que existe el requisito de proyecto
        self._create_test_project_requirement(self.test_project_id, requirement_id)
        
        finding_id = generate_finding_id()
        self.project_conn.execute("""
            INSERT INTO findings (id, requirement_id, assessment_id, compliance_state, intrinsic_criticality, description)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (finding_id, requirement_id, assessment_id, "PENDIENTE", "ALTA", "Test finding"))
        return finding_id

    def _create_test_requirement(self, instrument_id: str = "TEST-INST") -> str:
        """Crea un requisito de prueba en el catálogo global y devuelve su identificador."""
        req_id = generate_requirement_id()
        self.global_conn.execute("""
            INSERT INTO catalog_requirements (id, instrument_id, instrument_version, article, operative_paraphrase, obligated_subject, subject_role, criticality)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (req_id, instrument_id, "1.0", "Art. 1", "Test requirement", "Subject", "ROLE", "MEDIA"))
        return req_id

    def tearDown(self):
        close_all_databases()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_requirement_repository(self):
        # Crea primero la jurisdicción y el instrumento en el catálogo
        self.global_conn.execute("""
            INSERT INTO catalog_jurisdictions (id, name, level)
            VALUES (?, ?, ?)
        """, ("ES", "España", "national"))

        self.global_conn.execute("""
            INSERT INTO catalog_instruments (id, jurisdiction_id, type, title, version, status)
            VALUES (?, ?, ?, ?, ?, ?)
        """, ("TEST-INST", "ES", "regulation", "Test Instrument", "1.0", "IN_FORCE"))

        repo = SQLiteRequirementRepository(self.global_conn)

        req = Requirement(
            instrumento_id="TEST-INST",
            version_instrumento="1.0",
            articulo="Art. 1",
            sujeto_obligado="Test Subject",
            rol_sujeto="ROLE",
            texto_oficial="Official text",
            evidencia_requerida="Evidence",
        )

        saved = repo.save(req)
        self.assertIsNotNone(saved.id)
        self.assertTrue(saved.id.startswith("REQ-"))

        # Recupera
        loaded = repo.get_by_id(saved.id)
        self.assertEqual(loaded.instrumento_id, "TEST-INST")
        self.assertEqual(loaded.articulo, "Art. 1")

        # Actualiza el estado
        updated = repo.update_state(saved.id, RequirementState.SUPERSEDED, "admin", "New version")
        self.assertEqual(updated.estado, RequirementState.SUPERSEDED)

    def test_project_repository(self):
        repo = SQLiteProjectRepository(self.project_conn)

        profile = ProjectProfile(pais_operacion=["ES"], sector="tecnologia")
        project = Project(nombre="TestProj", descripcion="Test", perfil=profile)

        saved = repo.save(project)
        self.assertIsNotNone(saved.id)
        self.assertTrue(saved.id.startswith("PRJ-"))

        loaded = repo.get_by_id(saved.id)
        self.assertEqual(loaded.nombre, "TestProj")
        self.assertEqual(loaded.perfil.sector, "tecnologia")

        # Actualiza el perfil
        new_profile = ProjectProfile(pais_operacion=["ES", "FR"], sector="finanzas")
        updated = repo.update_profile(saved.id, new_profile)
        self.assertEqual(updated.perfil.pais_operacion, ["ES", "FR"])

    def test_finding_repository(self):
        assessment_id = self._create_test_assessment(self.test_project_id)
        # Crea el requisito de proyecto para el hallazgo
        self._create_test_project_requirement(self.test_project_id, "REQ-123")

        repo = SQLiteFindingRepository(self.project_conn)

        finding = Finding(
            requirement_id="REQ-123",
            assessment_id=assessment_id,
            descripcion="Test finding",
            criticidad_intrinseca="ALTA",
        )

        saved = repo.save(finding)
        self.assertIsNotNone(saved.id)
        self.assertTrue(saved.id.startswith("FND-"))

        loaded = repo.get_by_id(saved.id)
        self.assertEqual(loaded.descripcion, "Test finding")
        self.assertEqual(loaded.criticidad_intrinseca, "ALTA")

        # Actualiza el estado de cumplimiento
        updated = repo.update_compliance_state(
            saved.id, ComplianceState.NO_CONFORME, "agent", "Failed check"
        )
        self.assertEqual(updated.compliance_state, ComplianceState.NO_CONFORME)

    def test_decision_repository(self):
        assessment_id = self._create_test_assessment(self.test_project_id)
        finding_id = self._create_test_finding(assessment_id)

        repo = SQLiteDecisionRepository(self.project_conn)

        decision = Decision(
            finding_id=finding_id,
            requirement_id="REQ-123",
            descripcion="Fix the issue",
            justificacion="Required by law",
        )

        saved = repo.save(decision)
        self.assertIsNotNone(saved.id)
        self.assertTrue(saved.id.startswith("DEC-"))

        loaded = repo.get_by_id(saved.id)
        self.assertEqual(loaded.descripcion, "Fix the issue")

        # Aprueba
        approved = repo.approve(saved.id, "human-reviewer")
        self.assertEqual(approved.estado, DecisionState.APPROVED)
        self.assertEqual(approved.aprobado_por, "human-reviewer")

    def test_task_repository(self):
        assessment_id = self._create_test_assessment(self.test_project_id)
        finding_id = self._create_test_finding(assessment_id)

        repo = SQLiteTaskRepository(self.project_conn)

        task = RoadmapTask(
            finding_id=finding_id,
            requirement_id="REQ-123",
            titulo="Implement fix",
            descripcion="Add encryption",
            criticidad_intrinseca="ALTA",
        )

        saved = repo.save(task)
        self.assertIsNotNone(saved.id)
        self.assertTrue(saved.id.startswith("TSK-"))

        loaded = repo.get_by_id(saved.id)
        self.assertEqual(loaded.titulo, "Implement fix")

        # Añade dependencia
        self._create_test_project_requirement(self.test_project_id, "REQ-456")
        task2 = RoadmapTask(
            finding_id=finding_id,
            requirement_id="REQ-456",
            titulo="Dep task",
            descripcion="Dependency",
            criticidad_intrinseca="MEDIA",
        )
        task2_id = repo.save(task2).id

        updated = repo.add_dependency(saved.id, task2_id)
        self.assertIn(task2_id, updated.depende_de)

        # Grafo de dependencias
        graph = repo.get_dependency_graph(self.test_project_id)
        self.assertIn("nodes", graph)
        self.assertIn("edges", graph)

    def test_evidence_repository(self):
        assessment_id = self._create_test_assessment(self.test_project_id)
        finding_id = self._create_test_finding(assessment_id)

        repo = SQLiteEvidenceRepository(self.project_conn)

        evidence = Evidence(
            finding_id=finding_id,
            requirement_id="REQ-123",
            tipo="AUTOMATICA",
            descripcion="Test output",
            contenido_hash="sha256:abc123",
            contenido_ref="/tmp/test.txt",
            ejecutado_por="python test.py",
        )

        saved = repo.save(evidence)
        self.assertIsNotNone(saved.id)
        self.assertTrue(saved.id.startswith("EVD-"))

        loaded = repo.get_by_id(saved.id)
        self.assertEqual(loaded.contenido_hash, "sha256:abc123")

        # Valida
        validated = repo.validate(saved.id, "reviewer", True)
        self.assertEqual(validated.estado, EvidenceState.VALIDATED)

    def test_assessment_repository(self):
        repo = SQLiteAssessmentRepository(self.project_conn)

        profile = ProjectProfile(pais_operacion=["ES"])
        assessment = Assessment(
            project_id=self.test_project_id,
            catalogo_id="CAT-ES",
            version_catalogo="1.0",
            perfil_aplicado=profile,
        )

        saved = repo.save(assessment)
        self.assertIsNotNone(saved.id)
        self.assertTrue(saved.id.startswith("ASM-"))

        # Crea los requisitos de proyecto para los elementos
        self._create_test_project_requirement(self.test_project_id, "REQ-1")
        self._create_test_project_requirement(self.test_project_id, "REQ-2")

        # Guarda los elementos
        items = [
            AssessmentItem(requirement_id="REQ-1", estado=ComplianceState.CONFORME),
            AssessmentItem(requirement_id="REQ-2", estado=ComplianceState.NO_CONFORME),
        ]
        repo.save_items(saved.id, items)

        loaded = repo.get_by_id(saved.id)
        self.assertEqual(loaded.total_controles, 2)
        self.assertEqual(loaded.conformes, 1)
        self.assertEqual(loaded.no_conformes, 1)

    def test_catalog_repository(self):
        # Crea primero la jurisdicción
        self.global_conn.execute("""
            INSERT INTO catalog_jurisdictions (id, name, level)
            VALUES (?, ?, ?)
        """, ("ES", "España", "national"))

        repo = SQLiteCatalogRepository(self.global_conn)

        jurisdictions = repo.get_jurisdictions()
        self.assertIsInstance(jurisdictions, list)
        self.assertGreaterEqual(len(jurisdictions), 1)

    def test_knowledge_repository(self):
        repo = SQLiteKnowledgeRepository(self.global_conn)

        proposal_id = repo.propose({
            "source_project_id": self.test_project_id,
            "content_type": "pattern",
            "title": "Test Pattern",
            "content": {"code": "print('hello')"},
            "provenance": {"license": "MIT", "author": "test"},
            "restrictions": {},
        })
        self.assertTrue(proposal_id.startswith("LKP-"))

        pending = repo.get_pending()
        self.assertEqual(len(pending), 1)

        repo.evaluate(proposal_id, {"status": "APPROVED", "evaluator": "reviewer"})
        approved = repo.get_approved()
        self.assertEqual(len(approved), 1)


class TestFactories(unittest.TestCase):
    """Pruebas de las funciones de fábrica."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.project_root = self.temp_dir / "myproject"
        self.project_root.mkdir()
        self.config = DatabaseConfig(
            global_dir=self.temp_dir / "global",
            ephemeral_dir=self.temp_dir / "ephemeral",
        )

    def tearDown(self):
        close_all_databases()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_global_factory(self):
        factory = create_global_factory(self.config)

        # Puede crear repositorios globales
        req_repo = factory.requirement_repository()
        catalog = factory.catalog_service()
        learning = factory.learning_service()

        self.assertIsInstance(req_repo, SQLiteRequirementRepository)
        self.assertIsInstance(catalog, SQLiteCatalogRepository)
        self.assertIsInstance(learning, SQLiteKnowledgeRepository)

        factory.close_all()

    def test_project_factory(self):
        factory = create_project_factory(str(self.project_root), self.config)

        # Puede crear repositorios de proyecto
        proj_repo = factory.project_repository()
        finding_repo = factory.finding_repository()
        decision_repo = factory.decision_repository()
        task_repo = factory.task_repository()
        evidence_repo = factory.evidence_repository()
        assessment_repo = factory.assessment_repository()

        self.assertIsInstance(proj_repo, SQLiteProjectRepository)
        self.assertIsInstance(finding_repo, SQLiteFindingRepository)
        self.assertIsInstance(decision_repo, SQLiteDecisionRepository)
        self.assertIsInstance(task_repo, SQLiteTaskRepository)
        self.assertIsInstance(evidence_repo, SQLiteEvidenceRepository)
        self.assertIsInstance(assessment_repo, SQLiteAssessmentRepository)

        factory.close_all()

    def test_full_factory(self):
        factory = create_full_factory(str(self.project_root), self.config)

        # Dispone de global y de proyecto
        req_repo = factory.requirement_repository()
        proj_repo = factory.project_repository()
        evidence_svc = factory.evidence_service()

        self.assertIsInstance(req_repo, SQLiteRequirementRepository)
        self.assertIsInstance(proj_repo, SQLiteProjectRepository)
        self.assertIsInstance(evidence_svc, object)

        factory.close_all()

    def test_context_managers(self):
        with global_context(self.config) as factory:
            req_repo = factory.requirement_repository()
            self.assertIsInstance(req_repo, SQLiteRequirementRepository)

        with project_context(str(self.project_root), self.config) as factory:
            proj_repo = factory.project_repository()
            self.assertIsInstance(proj_repo, SQLiteProjectRepository)

        with full_context(str(self.project_root), self.config) as factory:
            req_repo = factory.requirement_repository()
            proj_repo = factory.project_repository()
            self.assertIsInstance(req_repo, SQLiteRequirementRepository)
            self.assertIsInstance(proj_repo, SQLiteProjectRepository)


class TestDatabaseConfig(unittest.TestCase):
    """Pruebas de la configuración de bases de datos."""

    def test_default_paths(self):
        config = DatabaseConfig()
        self.assertTrue(config.global_db_path().name == "norma_global.db")
        self.assertTrue(config.ephemeral_db_path().name == "ephemeral.db")

        project_path = Path("/tmp/testproject")
        self.assertTrue(config.project_db_path(project_path).name == "project.db")

    def test_custom_paths(self):
        custom_global = Path("/custom/global")
        config = DatabaseConfig(global_dir=custom_global)
        self.assertEqual(config.global_db_path(), custom_global / "norma_global.db")


if __name__ == "__main__":
    unittest.main()