# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas del módulo de informes."""

import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import Mock

from norma.domain.entities import (
    Project,
    ProjectProfile,
    Finding,
    Decision,
    Exception_,
    RoadmapTask,
    Evidence,
    Assessment,
    AssessmentItem,
    ComplianceState,
)
from norma.catalog.models import Requirement as CatalogRequirement
from norma.domain.identifiers import (
    generate_finding_id,
    generate_decision_id,
    generate_task_id,
    generate_evidence_id,
    generate_project_id,
    generate_assessment_id,
    generate_requirement_id,
)
from norma.domain.states import (
    ComplianceState,
    DecisionState,
    TaskState,
    FindingState,
)
from norma.reporting.roadmap import RoadmapGenerator, OperationalSummary
from norma.reporting.summary import SummaryGenerator
from norma.reporting.executive import ExecutiveReportGenerator, ExecutiveReport
from norma.reporting.html import HTMLReportGenerator, generate_html_report
from norma.evaluation.critical_controls import CriticalControlPolicy, NonExceptionableControl


class TestOperationalSummary(unittest.TestCase):
    """Pruebas de la generación de OperationalSummary."""

    def setUp(self):
        self.temp_dir = Path(__file__).parent.parent / "temp_test"
        self.temp_dir.mkdir(exist_ok=True)

        # Crea el proyecto simulado
        self.project = Project(
            id=generate_project_id(),
            nombre="Test Project",
            descripcion="Test",
            perfil=ProjectProfile(pais_operacion=["ES"], sector="tecnologia"),
        )

        # Crea la evaluación simulada
        self.assessment = Assessment(
            id=generate_assessment_id(),
            project_id=self.project.id,
            catalogo_id="CAT-ES",
            version_catalogo="1.0",
        )

        # Crea hallazgos con distintos estados
        self.findings = [
            Finding(
                id=generate_finding_id(),
                requirement_id="REQ-1",
                assessment_id=self.assessment.id,
                compliance_state=ComplianceState.CONFORME,
                criticidad_intrinseca="ALTA",
                descripcion="Cifrado OK",
            ),
            Finding(
                id=generate_finding_id(),
                requirement_id="REQ-2",
                assessment_id=self.assessment.id,
                compliance_state=ComplianceState.NO_CONFORME,
                criticidad_intrinseca="CRITICA",
                descripcion="Falta cifrado",
            ),
            Finding(
                id=generate_finding_id(),
                requirement_id="REQ-3",
                assessment_id=self.assessment.id,
                compliance_state=ComplianceState.PENDIENTE,
                criticidad_intrinseca="MEDIA",
                descripcion="Pendiente revisión",
            ),
            Finding(
                id=generate_finding_id(),
                requirement_id="REQ-4",
                assessment_id=self.assessment.id,
                compliance_state=ComplianceState.NO_VERIFICABLE,
                criticidad_intrinseca="BAJA",
                descripcion="Sin verificador",
            ),
            Finding(
                id=generate_finding_id(),
                requirement_id="REQ-5",
                assessment_id=self.assessment.id,
                compliance_state=ComplianceState.EXCEPCION_ACEPTADA,
                criticidad_intrinseca="MEDIA",
                descripcion="Excepción aceptada",
            ),
        ]

        # Crea los requisitos
        self.requirements = [
            CatalogRequirement(
                id="REQ-1",
                instrument_id="RD-311-2022",
                instrument_version="1.0",
                article="Art. 16",
                obligated_subject="Responsable",
                subject_role="OWNER",
                official_text="Cifrado...",
                required_evidence="Config TLS",
                criticality="ALTA",
            ),
            CatalogRequirement(
                id="REQ-2",
                instrument_id="REG-2016-679",
                instrument_version="1.0",
                article="Art. 6",
                obligated_subject="Responsable",
                subject_role="CONTROLLER",
                official_text="Base jurídica...",
                required_evidence="Registro actividades",
                criticality="CRITICA",
            ),
            CatalogRequirement(
                id="REQ-3",
                instrument_id="RD-311-2022",
                instrument_version="1.0",
                article="Art. 18",
                obligated_subject="Responsable",
                subject_role="OWNER",
                official_text="Control acceso...",
                required_evidence="Matriz accesos",
                criticality="ALTA",
            ),
            CatalogRequirement(
                id="REQ-4",
                instrument_id="REG-2024-1689",
                instrument_version="1.0",
                article="Art. 9",
                obligated_subject="Proveedor IA",
                subject_role="PROVIDER",
                official_text="Gestión riesgos...",
                required_evidence="Documentación riesgos",
                criticality="BAJA",
            ),
            CatalogRequirement(
                id="REQ-5",
                instrument_id="RD-311-2022",
                instrument_version="1.0",
                article="Art. 22",
                obligated_subject="Responsable",
                subject_role="OWNER",
                official_text="Continuidad...",
                required_evidence="Plan continuidad",
                criticality="MEDIA",
            ),
        ]

        self.tasks = []
        self.decisions = []
        self.exceptions = []

    def test_operational_summary_generation(self):
        generator = RoadmapGenerator(
            project=MockProject(self.project),
            assessment=MockAssessment(self.assessment),
            findings=self.findings,
            tasks=self.tasks,
            decisions=self.decisions,
            exceptions=self.exceptions,
            requirements=self.requirements,
        )

        summary = generator.generate_operational_summary()

        self.assertEqual(summary.project_id, self.project.id)
        self.assertEqual(summary.total_controls, 5)
        self.assertEqual(summary.conformes, 1)
        self.assertEqual(summary.no_conformes, 1)
        self.assertEqual(summary.pendientes, 1)
        self.assertEqual(summary.no_verificable, 1)
        self.assertEqual(summary.excepciones, 1)

        # Comprueba el desglose por criticidad
        self.assertIn("CRITICA", summary.by_criticality)
        self.assertIn("ALTA", summary.by_criticality)
        self.assertIn("MEDIA", summary.by_criticality)
        self.assertIn("BAJA", summary.by_criticality)

        # Comprueba las alertas
        self.assertTrue(len(summary.alerts) > 0)

    def test_detailed_roadmap_generation(self):
        # Añade tareas
        task1 = RoadmapTask(
            id=generate_task_id(),
            finding_id=self.findings[1].id,  # NO_CONFORME CRITICA
            requirement_id="REQ-2",
            titulo="Implementar base jurídica RGPD",
            descripcion="Documentar base legal",
            criticidad_intrinseca="CRITICA",
            estado=TaskState.PENDING,
            vencimiento=(datetime.now(timezone.utc) + timedelta(days=30)).isoformat(),
        )
        task2 = RoadmapTask(
            id=generate_task_id(),
            finding_id=self.findings[0].id,  # CONFORME
            requirement_id="REQ-1",
            titulo="Verificar configuración TLS",
            descripcion="Verificar TLS 1.3",
            criticidad_intrinseca="ALTA",
            estado=TaskState.IN_PROGRESS,
        )
        self.tasks = [task1, task2]

        generator = RoadmapGenerator(
            project=MockProject(self.project),
            assessment=MockAssessment(self.assessment),
            findings=self.findings,
            tasks=self.tasks,
            decisions=self.decisions,
            exceptions=self.exceptions,
            requirements=self.requirements,
        )

        roadmap = generator.generate_detailed_roadmap()

        self.assertEqual(len(roadmap), 2)
        # Deben estar ordenadas por prioridad
        self.assertGreaterEqual(roadmap[0].effective_priority.score, roadmap[1].effective_priority.score)


class TestSummaryGenerator(unittest.TestCase):
    """Pruebas de SummaryGenerator."""

    def setUp(self):
        self.project = Project(
            id=generate_project_id(),
            nombre="Test Project",
            descripcion="Test",
            perfil=ProjectProfile(pais_operacion=["ES"]),
        )
        self.assessment = Assessment(
            id=generate_assessment_id(),
            project_id=self.project.id,
            catalogo_id="CAT-ES",
            version_catalogo="1.0",
        )

        self.findings = [
            Finding(
                id=generate_finding_id(),
                requirement_id="REQ-1",
                assessment_id=self.assessment.id,
                compliance_state=ComplianceState.CONFORME,
                criticidad_intrinseca="ALTA",
                descripcion="OK",
            ),
            Finding(
                id=generate_finding_id(),
                requirement_id="REQ-2",
                assessment_id=self.assessment.id,
                compliance_state=ComplianceState.NO_CONFORME,
                criticidad_intrinseca="CRITICA",
                descripcion="Fail",
            ),
        ]

        self.requirements = {
            "REQ-1": CatalogRequirement(id="REQ-1", instrument_id="INST-1", instrument_version="1.0", article="Art. 1", obligated_subject="S", subject_role="R", official_text="T", required_evidence="E", criticality="ALTA"),
            "REQ-2": CatalogRequirement(id="REQ-2", instrument_id="INST-1", instrument_version="1.0", article="Art. 2", obligated_subject="S", subject_role="R", official_text="T", required_evidence="E", criticality="CRITICA"),
        }

    def test_summary_generation(self):
        generator = SummaryGenerator(
            project_id=self.project.id,
            project_name=self.project.nombre,
            findings=self.findings,
            requirements=self.requirements,
            assessment_id=self.assessment.id,
            catalog_id="CAT-ES",
            catalog_version="1.0",
        )

        summary = generator.generate()

        self.assertEqual(summary["total_controls"], 2)
        self.assertEqual(summary["conformes"], 1)
        self.assertEqual(summary["no_conformes"], 1)
        self.assertIn("CRITICA", summary["by_criticality"])
        self.assertIn("ALTA", summary["by_criticality"])


class TestExecutiveReportGenerator(unittest.TestCase):
    """Pruebas de ExecutiveReportGenerator."""

    def setUp(self):
        self.temp_dir = Path(__file__).parent.parent / "temp_test"
        self.temp_dir.mkdir(exist_ok=True)

        self.project = Project(
            id=generate_project_id(),
            nombre="Test Project",
            descripcion="Test project",
            perfil=ProjectProfile(pais_operacion=["ES"], sector="tecnologia"),
        )

        self.assessment = Assessment(
            id=generate_assessment_id(),
            project_id=self.project.id,
            catalogo_id="CAT-ES",
            version_catalogo="1.0",
            completada_en=datetime.now(timezone.utc).isoformat(),
        )

        self.findings = [
            Finding(
                id=generate_finding_id(),
                requirement_id="REQ-1",
                assessment_id=self.assessment.id,
                compliance_state=ComplianceState.CONFORME,
                criticidad_intrinseca="ALTA",
                descripcion="Cifrado OK",
            ),
            Finding(
                id=generate_finding_id(),
                requirement_id="REQ-2",
                assessment_id=self.assessment.id,
                compliance_state=ComplianceState.NO_CONFORME,
                criticidad_intrinseca="CRITICA",
                descripcion="Falta base jurídica",
            ),
        ]

        self.decisions = [
            Decision(
                id=generate_decision_id(),
                finding_id=self.findings[1].id,
                requirement_id="REQ-2",
                tipo="TRATAMIENTO",
                descripcion="Implementar base jurídica",
                justificacion="Art. 6 RGPD",
                estado=DecisionState.PROPOSED,
            ),
        ]

        self.exceptions = []
        self.tasks = []
        self.requirements = []

        self.critical_policy = CriticalControlPolicy(self.temp_dir / "policy")
        # Añade una regla de prueba
        from norma.evaluation.critical_controls import CriticalControlRule, ControlCategory, PolicyAction
        rule = CriticalControlRule(
            id="TEST-001",
            name="Test Rule",
            category=ControlCategory.LEGAL_MANDATORY,
            description="Test",
            instrument_ids=["REG-2016-679"],
            article_patterns=["Art. 6"],
            actions=[PolicyAction.BLOCK_EXCEPTION],
            allow_override=False,
        )
        self.critical_policy.add_rule(rule)

    def tearDown(self):
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_generate_report(self):
        generator = ExecutiveReportGenerator(
            project=self.project,
            assessment=self.assessment,
            findings=self.findings,
            decisions=self.decisions,
            exceptions=[],
            tasks=[],
            requirements=[],
            critical_control_policy=CriticalControlPolicy(self.temp_dir / "policy2"),
        )

        report = generator.generate(generated_by="test-user")

        self.assertIsInstance(report, ExecutiveReport)
        self.assertEqual(report.project["name"], "Test Project")
        self.assertIn("NO_CONFORME", report.executive_summary)
        self.assertIn("CRÍTICA", report.executive_summary)
        self.assertEqual(report.compliance_overview["total_controls"], 2)
        self.assertEqual(report.risk_assessment["critical_non_compliant_count"], 1)


class TestHTMLReportGenerator(unittest.TestCase):
    """Pruebas de la generación de informes HTML."""

    def setUp(self):
        self.generator = HTMLReportGenerator()

    def test_template_rendering(self):
        html = self.generator.generate(
            project_name="Test Project",
            project_id="PRJ-001",
            catalog_id="CAT-ES",
            catalog_version="1.0",
            generated_at=datetime.now(timezone.utc).isoformat(),
            generated_by="test",
            conformes=5,
            no_conformes=2,
            pendientes=1,
            no_verificable=1,
            excepciones=1,
            total=10,
            compliant=6,
            compliance_rate=60.0,
            compliance_table="<table></table>",
            critical_controls_section="<div>Critical</div>",
            roadmap_summary={"total_tasks": 5, "by_priority": {"ALTA": 2, "MEDIA": 2, "BAJA": 1}},
            pending_tasks_table="<table>Pending</table>",
            in_progress_tasks_table="<table>In Progress</table>",
            blocked_tasks_table="<table>Blocked</table>",
            completed_tasks_table="<table>Completed</table>",
            decisions_total=3,
            exceptions_active=2,
            decisions_table="<table>Decisions</table>",
            exceptions_table="<table>Exceptions</table>",
            limitations_list="<li>Limit 1</li><li>Limit 2</li>",
        )

        self.assertIn("Informe de Cumplimiento NORMA", html)
        self.assertIn("Test Project", html)
        self.assertIn("5", html)  # conformes
        self.assertIn("2", html)  # no_conformes
        self.assertIn("60.0%", html)  # tasa de cumplimiento
        # CSS y JS provienen de activos empaquetados separados y conservan sus llaves.
        self.assertIn(".container { max-width: 1200px;", html)
        self.assertIn("document.querySelectorAll('.tab').forEach", html)


class MockProject:
    def __init__(self, project):
        self.id = project.id
        self.nombre = project.nombre
        self.descripcion = project.descripcion
        self.perfil = project.perfil


class MockAssessment:
    def __init__(self, assessment):
        self.id = assessment.id
        self.catalogo_id = assessment.catalogo_id
        self.version_catalogo = assessment.version_catalogo


if __name__ == "__main__":
    unittest.main()