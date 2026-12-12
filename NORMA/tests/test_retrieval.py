# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Pruebas del módulo de recuperación."""

import unittest
import tempfile
import shutil
from pathlib import Path
from datetime import datetime, timezone

from norma.persistence.connection import GlobalDatabase, ProjectDatabase, close_all_databases
from norma.catalog.service import CatalogService
from norma.catalog.loader import load_initial_catalog
from norma.retrieval.sql_retrieval import SQLRetriever, SQLRetrieverConfig, QueryType
from norma.retrieval.fts_retrieval import FTSRetriever, FTSRetrieverConfig
from norma.retrieval.graph_retrieval import GraphRetriever, GraphRetrieverConfig
from norma.retrieval.ast_retrieval import ASTRetriever, ASTRetrieverConfig
from norma.retrieval.hybrid import HybridRetriever, HybridRetrieverConfig, RetrievalMode
from norma.catalog.loader import load_initial_catalog
from norma.domain.entities import Project, ProjectProfile, Finding, Requirement, Evidence, Decision
from norma.domain.identifiers import (
    generate_finding_id,
    generate_decision_id,
    generate_task_id,
    generate_evidence_id,
    generate_project_id,
    generate_assessment_id,
    generate_requirement_id,
)
from norma.domain.states import ComplianceState, DecisionState, TaskState


class TestSQLRetrieval(unittest.TestCase):
    """Pruebas del recuperador SQL."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.global_db = GlobalDatabase(self.temp_dir / "global.db")
        self.global_db.initialize()
        
        self.project_root = self.temp_dir / "test_project"
        self.project_root.mkdir()
        
        self.project_db = ProjectDatabase(self.project_root)
        self.project_db.initialize()
        
        # Crea el proyecto de prueba
        project_id = generate_project_id()
        self.project = Project(
            id=project_id,
            nombre="Test Project",
            descripcion="Test",
            perfil=ProjectProfile(pais_operacion=["ES"]),
        )
        self.project_db.connect().execute(
            "INSERT INTO project (id, name, description, profile_json) VALUES (?, ?, ?, ?)",
            (self.project.id, self.project.nombre, self.project.descripcion, 
             '{"pais_operacion": ["ES"]}')
        )
        
        # Crea una evaluación para las referencias de clave ajena
        assessment_id = "ASSESS-1"
        conn = self.project_db.connect()
        conn.execute("""
            INSERT INTO assessments 
            (id, project_id, catalog_id, catalog_version, profile_json)
            VALUES (?, ?, ?, ?, ?)
        """, (assessment_id, project_id, "CAT-1", "1.0", '{"pais_operacion": ["ES"]}'))
        conn.commit()
        
        # Añade requisitos de prueba
        req1_id = generate_requirement_id()
        req2_id = generate_requirement_id()
        conn = self.project_db.connect()
        conn.execute("""
            INSERT INTO project_requirements 
            (id, catalog_requirement_id, instrument_id, instrument_version, article, 
             title, operative_paraphrase, obligated_subject, subject_role, 
             applicability_condition, criticality, applicability_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (req1_id, "CAT-REQ-1", "RD-311-2022", "1.0", "Art. 16", 
              "Cifrado", "Cifrar comunicaciones", "Responsable", "OWNER", 
              "{}", "ALTA", "APPLICABLE"))
        conn.execute("""
            INSERT INTO project_requirements 
            (id, catalog_requirement_id, instrument_id, instrument_version, article, 
             title, operative_paraphrase, obligated_subject, subject_role, 
             applicability_condition, criticality, applicability_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (req2_id, "CAT-REQ-2", "REG-2016-679", "1.0", "Art. 6", 
              "Base juridica", "Identificar base juridica", "Responsable", "CONTROLLER", 
              '{"categorias_datos": ["personal"]}', "CRITICA", "APPLICABLE"))
        conn.commit()
        
        # Almacena para las aserciones de las pruebas
        self.req1_id = req1_id
        self.req2_id = req2_id

    def tearDown(self):
        close_all_databases()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_retrieve_by_id(self):
        retriever = SQLRetriever(SQLRetrieverConfig(
            project_db=self.project_db,
            global_db=None,
        ))
        
        result = retriever.retrieve_by_id("requirement", self.req1_id, "project")
        self.assertIsNotNone(result)
        self.assertEqual(result["id"], self.req1_id)
        self.assertEqual(result["article"], "Art. 16")

    def test_retrieve_by_pattern(self):
        retriever = SQLRetriever(SQLRetrieverConfig(
            project_db=self.project_db,
            global_db=None,
        ))
        
        results = retriever.retrieve_by_pattern("cifrado", "project")
        self.assertGreater(len(results), 0)
        # Comprueba el campo 'article' o 'operative_paraphrase'
        if results:
            article = results[0].get("article") or results[0].get("operative_paraphrase", "")
            self.assertIn("16", str(article))

    def test_retrieve_by_exact_symbol(self):
        retriever = SQLRetriever(SQLRetrieverConfig(
            project_db=self.project_db,
            global_db=None,
        ))
        
        results = retriever.retrieve_by_exact_symbol("Art. 6", "project")
        self.assertGreater(len(results), 0)

    def test_count_entities(self):
        retriever = SQLRetriever(SQLRetrieverConfig(
            project_db=self.project_db,
            global_db=None,
        ))
        
        count = retriever.count_entities("project", entity_type="requirement")
        self.assertEqual(count, 2)

    def test_retrieve_relational(self):
        # Añade tareas con dependencias
        task1_id = generate_task_id()
        task2_id = generate_task_id()
        finding1_id = generate_finding_id()
        finding2_id = generate_finding_id()
        
        conn = self.project_db.connect()
        # Crea primero los hallazgos (exigencia de clave ajena)
        conn.execute("""
            INSERT INTO findings 
            (id, requirement_id, assessment_id, compliance_state, intrinsic_criticality, description, finding_state)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (finding1_id, self.req1_id, "ASSESS-1", "NON_COMPLIANT", "ALTA", "Finding 1", "OPEN"))
        conn.execute("""
            INSERT INTO findings 
            (id, requirement_id, assessment_id, compliance_state, intrinsic_criticality, description, finding_state)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (finding2_id, self.req2_id, "ASSESS-1", "NON_COMPLIANT", "ALTA", "Finding 2", "OPEN"))
        
        conn.execute("""
            INSERT INTO roadmap_tasks 
            (id, finding_id, requirement_id, title, description, intrinsic_criticality, 
             effective_priority, depends_on, blocks, state)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (task1_id, finding1_id, self.req1_id, "Task 1", "First task", "ALTA", 100, '["TASK-2"]', '[]', "PENDING"))
        conn.execute("""
            INSERT INTO roadmap_tasks 
            (id, finding_id, requirement_id, title, description, intrinsic_criticality, 
             effective_priority, depends_on, blocks, state)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (task2_id, finding2_id, self.req2_id, "Task 2", "Second task", "ALTA", 200, '[]', '[]', "PENDING"))
        conn.commit()

        retriever = SQLRetriever(SQLRetrieverConfig(project_db=self.project_db))
        results = retriever.retrieve_relational(task1_id, "task", max_depth=2)
        self.assertGreater(len(results), 0)


class TestFTSRetrieval(unittest.TestCase):
    """Pruebas del recuperador FTS5."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.global_db = GlobalDatabase(self.temp_dir / "global.db")
        self.global_db.initialize()
        
        self.project_root = self.temp_dir / "test_project"
        self.project_root.mkdir()
        
        self.project_db = ProjectDatabase(self.project_root)
        self.project_db.initialize()

    def tearDown(self):
        close_all_databases()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_fts_availability(self):
        retriever = FTSRetriever(FTSRetrieverConfig(
            project_db=self.project_db,
            global_db=None,
        ))
        # La disponibilidad de FTS5 depende de la compilación de SQLite
        self.assertIsInstance(retriever._fts_available, bool)

    def test_index_and_search(self):
        # Esta prueba exige FTS5: se salta si no está disponible
        retriever = FTSRetriever(FTSRetrieverConfig(
            project_db=self.project_db,
            global_db=None,
        ))
        
        if not retriever._fts_available:
            self.skipTest("FTS5 no disponible")
        
        # Añade datos de prueba
        req_id = generate_requirement_id()
        conn = retriever._get_connection("project")
        conn.execute("""
            INSERT INTO project_requirements 
            (id, instrument_id, instrument_version, article, title, operative_paraphrase, 
             obligated_subject, subject_role, criticality)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (req_id, "TEST-INST", "1.0", "Art. 1", "Cifrado", "Cifrado de datos sensibles", "Owner", "ROLE", "ALTA"))
        conn.commit()
        
        # Reconstruye el índice
        counts = retriever.rebuild_index()
        self.assertIn("requirements_fts", counts)
        
        # Busca
        result = retriever.search("cifrado", limit=10)
        self.assertFalse(result.get("fallback", True))
        self.assertGreater(result["total_count"], 0)


class TestGraphRetrieval(unittest.TestCase):
    """Pruebas del recuperador de grafos."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.global_db = GlobalDatabase(self.temp_dir / "global.db")
        self.global_db.initialize()
        
        self.project_root = self.temp_dir / "test_project"
        self.project_root.mkdir()
        
        self.project_db = ProjectDatabase(self.project_root)
        self.project_db.initialize()
        
        # Crea el proyecto y la evaluación para las referencias de clave ajena
        project_id = generate_project_id()
        conn = self.project_db.connect()
        conn.execute(
            "INSERT INTO project (id, name, description, profile_json) VALUES (?, ?, ?, ?)",
            (project_id, "Test Project", "Test", '{"pais_operacion": ["ES"]}')
        )
        conn.execute("""
            INSERT INTO assessments 
            (id, project_id, catalog_id, catalog_version, profile_json)
            VALUES (?, ?, ?, ?, ?)
        """, ("ASSESS-1", project_id, "CAT-1", "1.0", '{"pais_operacion": ["ES"]}'))
        conn.commit()

    def tearDown(self):
        close_all_databases()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_build_dependency_graph(self):
        # Crea tareas con dependencias
        task1_id = generate_task_id()
        task2_id = generate_task_id()
        task3_id = generate_task_id()
        finding1_id = generate_finding_id()
        finding2_id = generate_finding_id()
        finding3_id = generate_finding_id()
        req1_id = generate_requirement_id()
        req2_id = generate_requirement_id()
        req3_id = generate_requirement_id()
        
        conn = self.project_db.connect()
        # Crea primero los requisitos
        conn.execute("""
            INSERT INTO project_requirements 
            (id, instrument_id, instrument_version, article, title, operative_paraphrase, 
             obligated_subject, subject_role, criticality)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (req1_id, "TEST", "1.0", "Art. 1", "Req 1", "Req 1", "Owner", "ROLE", "ALTA"))
        conn.execute("""
            INSERT INTO project_requirements 
            (id, instrument_id, instrument_version, article, title, operative_paraphrase, 
             obligated_subject, subject_role, criticality)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (req2_id, "TEST", "1.0", "Art. 2", "Req 2", "Req 2", "Owner", "ROLE", "ALTA"))
        conn.execute("""
            INSERT INTO project_requirements 
            (id, instrument_id, instrument_version, article, title, operative_paraphrase, 
             obligated_subject, subject_role, criticality)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (req3_id, "TEST", "1.0", "Art. 3", "Req 3", "Req 3", "Owner", "ROLE", "CRITICA"))
        
        # Crea los hallazgos (exigencia de clave ajena)
        conn.execute("""
            INSERT INTO findings 
            (id, requirement_id, assessment_id, compliance_state, intrinsic_criticality, description, finding_state)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (finding1_id, req1_id, "ASSESS-1", "NON_COMPLIANT", "ALTA", "Finding 1", "OPEN"))
        conn.execute("""
            INSERT INTO findings 
            (id, requirement_id, assessment_id, compliance_state, intrinsic_criticality, description, finding_state)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (finding2_id, req2_id, "ASSESS-1", "NON_COMPLIANT", "ALTA", "Finding 2", "OPEN"))
        conn.execute("""
            INSERT INTO findings 
            (id, requirement_id, assessment_id, compliance_state, intrinsic_criticality, description, finding_state)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (finding3_id, req3_id, "ASSESS-1", "NON_COMPLIANT", "CRITICA", "Finding 3", "OPEN"))
        
        conn.execute("""
            INSERT INTO roadmap_tasks 
            (id, finding_id, requirement_id, title, description, intrinsic_criticality, 
             effective_priority, depends_on, blocks, state)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (task1_id, finding1_id, req1_id, "Task 1", "First", "ALTA", 100, '[]', f'["{task2_id}"]', "PENDING"))
        conn.execute("""
            INSERT INTO roadmap_tasks 
            (id, finding_id, requirement_id, title, description, intrinsic_criticality, 
             effective_priority, depends_on, blocks, state)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (task2_id, finding2_id, req2_id, "Task 2", "Second", "ALTA", 200, '[]', f'["{task3_id}"]', "PENDING"))
        conn.execute("""
            INSERT INTO roadmap_tasks 
            (id, finding_id, requirement_id, title, description, intrinsic_criticality, 
             effective_priority, depends_on, blocks, state)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (task3_id, finding3_id, req3_id, "Task 3", "Third", "CRITICA", 500, '[]', '[]', "PENDING"))
        conn.commit()

        retriever = GraphRetriever(GraphRetrieverConfig(
            project_db=self.project_db,
            global_db=None,
        ))
        
        graph = retriever.build_dependency_graph("", "project")
        self.assertEqual(len(graph._node_data), 3)
        self.assertEqual(len(graph._edges.get(task2_id, [])), 1)  # task2 -> task3
        self.assertEqual(len(graph._edges.get(task1_id, [])), 1)  # task1 -> task2
        self.assertEqual(len(graph._reverse_edges.get(task3_id, [])), 1)  # task3 recibe la arista de task2

    def test_shortest_path(self):
        # Crea la cadena lineal: A -> B -> C
        task_a_id = generate_task_id()
        task_b_id = generate_task_id()
        task_c_id = generate_task_id()
        finding_a_id = generate_finding_id()
        finding_b_id = generate_finding_id()
        finding_c_id = generate_finding_id()
        req_a_id = generate_requirement_id()
        req_b_id = generate_requirement_id()
        req_c_id = generate_requirement_id()
        
        conn = self.project_db.connect()
        # Crea primero los requisitos
        conn.execute("""
            INSERT INTO project_requirements 
            (id, instrument_id, instrument_version, article, title, operative_paraphrase, 
             obligated_subject, subject_role, criticality)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (req_a_id, "TEST", "1.0", "Art. A", "Req A", "Req A", "Owner", "ROLE", "ALTA"))
        conn.execute("""
            INSERT INTO project_requirements 
            (id, instrument_id, instrument_version, article, title, operative_paraphrase, 
             obligated_subject, subject_role, criticality)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (req_b_id, "TEST", "1.0", "Art. B", "Req B", "Req B", "Owner", "ROLE", "ALTA"))
        conn.execute("""
            INSERT INTO project_requirements 
            (id, instrument_id, instrument_version, article, title, operative_paraphrase, 
             obligated_subject, subject_role, criticality)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (req_c_id, "TEST", "1.0", "Art. C", "Req C", "Req C", "Owner", "ROLE", "ALTA"))
        
        # Crea los hallazgos (exigencia de clave ajena)
        conn.execute("""
            INSERT INTO findings 
            (id, requirement_id, assessment_id, compliance_state, intrinsic_criticality, description, finding_state)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (finding_a_id, req_a_id, "ASSESS-1", "NON_COMPLIANT", "ALTA", "Finding A", "OPEN"))
        conn.execute("""
            INSERT INTO findings 
            (id, requirement_id, assessment_id, compliance_state, intrinsic_criticality, description, finding_state)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (finding_b_id, req_b_id, "ASSESS-1", "NON_COMPLIANT", "ALTA", "Finding B", "OPEN"))
        conn.execute("""
            INSERT INTO findings 
            (id, requirement_id, assessment_id, compliance_state, intrinsic_criticality, description, finding_state)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (finding_c_id, req_c_id, "ASSESS-1", "NON_COMPLIANT", "ALTA", "Finding C", "OPEN"))
        
        conn.execute("""
            INSERT INTO roadmap_tasks 
            (id, finding_id, requirement_id, title, description, intrinsic_criticality, 
             effective_priority, depends_on, blocks, state)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (task_a_id, finding_a_id, req_a_id, "A", "A", "ALTA", 100, '[]', f'["{task_b_id}"]', "PENDING"))
        conn.execute("""
            INSERT INTO roadmap_tasks 
            (id, finding_id, requirement_id, title, description, intrinsic_criticality, 
             effective_priority, depends_on, blocks, state)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (task_b_id, finding_b_id, req_b_id, "B", "B", "ALTA", 200, f'["{task_a_id}"]', f'["{task_c_id}"]', "PENDING"))
        conn.execute("""
            INSERT INTO roadmap_tasks 
            (id, finding_id, requirement_id, title, description, intrinsic_criticality, 
             effective_priority, depends_on, blocks, state)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (task_c_id, finding_c_id, req_c_id, "C", "C", "ALTA", 300, f'["{task_b_id}"]', '[]', "PENDING"))
        conn.commit()

        retriever = GraphRetriever(GraphRetrieverConfig(
            project_db=self.project_db,
            global_db=None,
        ))
        
        path = retriever.shortest_path(task_a_id, task_c_id)
        self.assertEqual(path, [task_a_id, task_b_id, task_c_id])

    def test_cycle_detection(self):
        # Crea el ciclo: A -> B -> C -> A
        task_a_id = generate_task_id()
        task_b_id = generate_task_id()
        task_c_id = generate_task_id()
        finding_a_id = generate_finding_id()
        finding_b_id = generate_finding_id()
        finding_c_id = generate_finding_id()
        req_a_id = generate_requirement_id()
        req_b_id = generate_requirement_id()
        req_c_id = generate_requirement_id()
        
        conn = self.project_db.connect()
        # Crea primero los requisitos
        conn.execute("""
            INSERT INTO project_requirements 
            (id, instrument_id, instrument_version, article, title, operative_paraphrase, 
             obligated_subject, subject_role, criticality)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (req_a_id, "TEST", "1.0", "Art. A", "Req A", "Req A", "Owner", "ROLE", "ALTA"))
        conn.execute("""
            INSERT INTO project_requirements 
            (id, instrument_id, instrument_version, article, title, operative_paraphrase, 
             obligated_subject, subject_role, criticality)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (req_b_id, "TEST", "1.0", "Art. B", "Req B", "Req B", "Owner", "ROLE", "ALTA"))
        conn.execute("""
            INSERT INTO project_requirements 
            (id, instrument_id, instrument_version, article, title, operative_paraphrase, 
             obligated_subject, subject_role, criticality)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (req_c_id, "TEST", "1.0", "Art. C", "Req C", "Req C", "Owner", "ROLE", "ALTA"))
        
        # Crea los hallazgos (exigencia de clave ajena)
        conn.execute("""
            INSERT INTO findings 
            (id, requirement_id, assessment_id, compliance_state, intrinsic_criticality, description, finding_state)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (finding_a_id, req_a_id, "ASSESS-1", "NON_COMPLIANT", "ALTA", "Finding A", "OPEN"))
        conn.execute("""
            INSERT INTO findings 
            (id, requirement_id, assessment_id, compliance_state, intrinsic_criticality, description, finding_state)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (finding_b_id, req_b_id, "ASSESS-1", "NON_COMPLIANT", "ALTA", "Finding B", "OPEN"))
        conn.execute("""
            INSERT INTO findings 
            (id, requirement_id, assessment_id, compliance_state, intrinsic_criticality, description, finding_state)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (finding_c_id, req_c_id, "ASSESS-1", "NON_COMPLIANT", "ALTA", "Finding C", "OPEN"))
        
        conn.execute("""
            INSERT INTO roadmap_tasks 
            (id, finding_id, requirement_id, title, description, intrinsic_criticality, 
             effective_priority, depends_on, blocks, state)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (task_a_id, finding_a_id, req_a_id, "A", "A", "ALTA", 100, f'["{task_c_id}"]', f'["{task_b_id}"]', "PENDING"))
        conn.execute("""
            INSERT INTO roadmap_tasks 
            (id, finding_id, requirement_id, title, description, intrinsic_criticality, 
             effective_priority, depends_on, blocks, state)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (task_b_id, finding_b_id, req_b_id, "B", "B", "ALTA", 200, f'["{task_a_id}"]', f'["{task_c_id}"]', "PENDING"))
        conn.execute("""
            INSERT INTO roadmap_tasks 
            (id, finding_id, requirement_id, title, description, intrinsic_criticality, 
             effective_priority, depends_on, blocks, state)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (task_c_id, finding_c_id, req_c_id, "C", "C", "ALTA", 300, f'["{task_b_id}"]', f'["{task_a_id}"]', "PENDING"))
        conn.commit()

        retriever = GraphRetriever(GraphRetrieverConfig(
            project_db=self.project_db,
            global_db=None,
        ))
        
        cycles = retriever.find_cycles()
        self.assertGreater(len(cycles), 0)
        # Debe detectar el ciclo A->B->C->A
        found_cycle = False
        for cycle in cycles:
            if set(cycle) == {task_a_id, task_b_id, task_c_id}:
                found_cycle = True
                break
        self.assertTrue(found_cycle)

    def test_critical_path(self):
        # Crea la cadena con pesos distintos
        task1_id = generate_task_id()
        task2_id = generate_task_id()
        task3_id = generate_task_id()
        finding1_id = generate_finding_id()
        finding2_id = generate_finding_id()
        finding3_id = generate_finding_id()
        req1_id = generate_requirement_id()
        req2_id = generate_requirement_id()
        req3_id = generate_requirement_id()
        
        conn = self.project_db.connect()
        # Crea primero los requisitos
        conn.execute("""
            INSERT INTO project_requirements 
            (id, instrument_id, instrument_version, article, title, operative_paraphrase, 
             obligated_subject, subject_role, criticality)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (req1_id, "TEST", "1.0", "Art. 1", "Req 1", "Req 1", "Owner", "ROLE", "ALTA"))
        conn.execute("""
            INSERT INTO project_requirements 
            (id, instrument_id, instrument_version, article, title, operative_paraphrase, 
             obligated_subject, subject_role, criticality)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (req2_id, "TEST", "1.0", "Art. 2", "Req 2", "Req 2", "Owner", "ROLE", "ALTA"))
        conn.execute("""
            INSERT INTO project_requirements 
            (id, instrument_id, instrument_version, article, title, operative_paraphrase, 
             obligated_subject, subject_role, criticality)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (req3_id, "TEST", "1.0", "Art. 3", "Req 3", "Req 3", "Owner", "ROLE", "CRITICA"))
        
        # Crea los hallazgos (exigencia de clave ajena)
        conn.execute("""
            INSERT INTO findings 
            (id, requirement_id, assessment_id, compliance_state, intrinsic_criticality, description, finding_state)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (finding1_id, req1_id, "ASSESS-1", "NON_COMPLIANT", "ALTA", "Finding 1", "OPEN"))
        conn.execute("""
            INSERT INTO findings 
            (id, requirement_id, assessment_id, compliance_state, intrinsic_criticality, description, finding_state)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (finding2_id, req2_id, "ASSESS-1", "NON_COMPLIANT", "ALTA", "Finding 2", "OPEN"))
        conn.execute("""
            INSERT INTO findings 
            (id, requirement_id, assessment_id, compliance_state, intrinsic_criticality, description, finding_state)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (finding3_id, req3_id, "ASSESS-1", "NON_COMPLIANT", "CRITICA", "Finding 3", "OPEN"))
        
        conn.execute("""
            INSERT INTO roadmap_tasks 
            (id, finding_id, requirement_id, title, description, intrinsic_criticality, 
             effective_priority, depends_on, blocks, state)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (task1_id, finding1_id, req1_id, "Start", "S", "ALTA", 100, '[]', f'["{task2_id}"]', "PENDING"))
        conn.execute("""
            INSERT INTO roadmap_tasks 
            (id, finding_id, requirement_id, title, description, intrinsic_criticality, 
             effective_priority, depends_on, blocks, state)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (task2_id, finding2_id, req2_id, "Middle", "M", "ALTA", 500, f'["{task1_id}"]', f'["{task3_id}"]', "PENDING"))
        conn.execute("""
            INSERT INTO roadmap_tasks 
            (id, finding_id, requirement_id, title, description, intrinsic_criticality, 
             effective_priority, depends_on, blocks, state)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (task3_id, finding3_id, req3_id, "End", "E", "CRITICA", 1000, f'["{task2_id}"]', '[]', "PENDING"))
        conn.commit()

        retriever = GraphRetriever(GraphRetrieverConfig(
            project_db=self.project_db,
            global_db=None,
        ))
        
        critical_path = retriever.get_critical_path()
        self.assertIsNotNone(critical_path)
        self.assertEqual(critical_path, [task1_id, task2_id, task3_id])


class TestASTRetrieval(unittest.TestCase):
    """Pruebas del recuperador AST."""

    def _create_test_files(self):
        """Crea ficheros Python de prueba en la raíz del proyecto."""
        module1_path = self.project_root / "module1.py"
        module1_content = '''
import os
import sys

class MyClass:
    """A test class."""
    
    def method1(self):
        """Method 1."""
        x = 1
        if x > 0:
            return True
        return False
    
    async def async_method(self):
        await asyncio.sleep(1)

def standalone_function():
    """A standalone function."""
    x = 1
    for i in range(10):
        x += i
    return x

CONSTANT = "value"
'''
        module1_path.write_text(module1_content, encoding="utf-8")
        
        module2_path = self.project_root / "module2.py"
        module2_path.write_text('''
from module1 import MyClass

def another_function():
    obj = MyClass()
    return obj.method1()
''', encoding="utf-8")

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.global_db = GlobalDatabase(self.temp_dir / "global.db")
        self.global_db.initialize()
        
        self.project_root = self.temp_dir / "test_project"
        self.project_root.mkdir()
        
        self.project_db = ProjectDatabase(self.project_root)
        self.project_db.initialize()
        
        # Carga el catálogo
        self.catalog_service = CatalogService(self.global_db.connect())
        load_initial_catalog(self.catalog_service)
        
        # Crea el proyecto de prueba
        self.project_id = generate_project_id()
        self.project = Project(
            id=self.project_id,
            nombre="Test Project",
            descripcion="Test",
            perfil=ProjectProfile(pais_operacion=["ES"]),
        )
        self.project_db.connect().execute(
            "INSERT INTO project (id, name, description, profile_json) VALUES (?, ?, ?, ?)",
            (self.project.id, self.project.nombre, self.project.descripcion, 
             '{"pais_operacion": ["ES"]}')
        )
        
        # Añade datos de prueba
        self.req1_id = generate_requirement_id()
        conn = self.project_db.connect()
        conn.execute("""
            INSERT INTO project_requirements 
            (id, catalog_requirement_id, instrument_id, instrument_version, article, 
             title, operative_paraphrase, obligated_subject, subject_role, 
             applicability_condition, criticality, applicability_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (self.req1_id, "CAT-REQ-1", "RD-311-2022", "1.0", "Art. 16", 
              "Cifrado", "Cifrar comunicaciones", "Responsable", "OWNER", 
              "{}", "ALTA", "APPLICABLE"))
        conn.commit()

    def tearDown(self):
        close_all_databases()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_parse_file(self):
        self._create_test_files()
        retriever = ASTRetriever(ASTRetrieverConfig(project_root=self.project_root))
        file_obj = retriever.parse_file(self.project_root / "module1.py")
        
        self.assertEqual(len(file_obj.parse_errors), 0)
        self.assertGreater(len(file_obj.symbols), 0)
        
        # Comprueba la clase
        classes = [s for s in file_obj.symbols if s.node_type.value == "class"]
        self.assertEqual(len(classes), 1)
        self.assertEqual(classes[0].name, "MyClass")
        
        # Comprueba los métodos
        methods = [s for s in file_obj.symbols if s.node_type.value in ("method", "function", "async_function")]
        self.assertGreaterEqual(len(methods), 3)

    def test_find_symbol(self):
        self._create_test_files()
        retriever = ASTRetriever(ASTRetrieverConfig(project_root=self.project_root))
        retriever.parse_project()
        
        results = retriever.find_symbol("MyClass")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0][1].name, "MyClass")
        
        results = retriever.find_symbol("method1")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0][1].node_type.value, "method")

    def test_get_complexity_report(self):
        self._create_test_files()
        retriever = ASTRetriever(ASTRetrieverConfig(project_root=self.project_root))
        retriever.parse_project()
        
        report = retriever.get_complexity_report()
        self.assertGreater(report["total_files"], 0)
        self.assertGreater(report["total_symbols"], 0)
        self.assertIn("top_complex_functions", report)

    def test_get_call_graph(self):
        self._create_test_files()
        retriever = ASTRetriever(ASTRetrieverConfig(project_root=self.project_root))
        retriever.parse_project()
        
        call_graph = retriever.get_call_graph()
        self.assertIsInstance(call_graph, dict)
        # module2.py invoca a module1.MyClass.method1()

    def test_hybrid_config(self):
        config = HybridRetrieverConfig(
            project_db=self.project_db,
            global_db=self.global_db,
            project_root=self.project_root,
            default_mode="hybrid",
            enable_sql=True,
            enable_fts=True,
            enable_graph=True,
            enable_ast=True,
            enable_embedding=False,
        )
        
        self.assertTrue(config.enable_sql)
        self.assertTrue(config.enable_fts)
        self.assertTrue(config.enable_graph)
        self.assertTrue(config.enable_ast)
        self.assertFalse(config.enable_embedding)

    def test_hybrid_retrieve_sql_mode(self):
        config = HybridRetrieverConfig(
            project_db=self.project_db,
            global_db=self.global_db,
            default_mode="sql_only",
        )
        retriever = HybridRetriever(config)
        
        result = retriever.retrieve("Art. 16", mode="sql_only")
        self.assertEqual(result.mode, RetrievalMode.SQL_ONLY)
        self.assertGreater(len(result.results), 0)

    def test_hybrid_retrieve_hybrid_mode(self):
        config = HybridRetrieverConfig(
            project_db=self.project_db,
            global_db=self.global_db,
            project_root=self.project_root,
            default_mode="hybrid",
            enable_sql=True,
            enable_fts=True,
            enable_graph=True,
            enable_ast=True,
        )
        retriever = HybridRetriever(config)
        
        result = retriever.retrieve("Art. 16")
        self.assertEqual(result.mode, RetrievalMode.HYBRID)
        self.assertGreaterEqual(len(result.results), 0)

    def test_hybrid_explain(self):
        config = HybridRetrieverConfig(
            project_db=self.project_db,
            global_db=self.global_db,
        )
        retriever = HybridRetriever(config)
        
        explanation = retriever.explain_retrieval("Art. 16", mode="hybrid")
        self.assertIn("retrievers_active", explanation)
        self.assertIn("execution_order", explanation)


if __name__ == "__main__":
    unittest.main()