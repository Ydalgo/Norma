# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Pruebas del motor de evaluación, evidencias, decisiones, reevaluación y controles críticos."""

import unittest
import tempfile
import shutil
import sys
from pathlib import Path
from datetime import datetime, timezone, timedelta
from unittest.mock import Mock, patch

from norma.persistence.connection import GlobalDatabase, close_all_databases
from norma.catalog.service import CatalogService
from norma.catalog.loader import load_initial_catalog
from norma.catalog.applicability import ApplicabilityEngine, ProjectProfile as CatalogProjectProfile
from norma.evaluation.engine import (
    EvaluationEngine,
    EvaluationContext,
    VerificationMethod,
    VerificationMethodType,
    VerificationResult,
    AutomatedVerificationExecutor,
    ManualVerificationExecutor,
)
from norma.evaluation.evidence import (
    EvidenceCollector,
    EvidenceValidator,
    AutomatedEvidence,
    ManualEvidence,
    EvidenceType,
    EvidenceMetadata,
)
from norma.evaluation.decision import (
    DecisionManager,
    ExceptionManager,
    RiskAcceptanceManager,
    DecisionProposal,
    DecisionType,
    DecisionPriority,
)
from norma.evaluation.reevaluation import (
    ReevaluationManager,
    TriggerType,
    TriggerPriority,
    ReevaluationTrigger,
    ReevaluationResult,
    create_default_triggers,
)
from norma.evaluation.critical_controls import (
    CriticalControlPolicy,
    CriticalControlRule,
    ControlCategory,
    PolicyAction,
    CriticalControlViolation,
    NonExceptionableControl,
    create_default_critical_controls,
)
from norma.domain.entities import (
    Finding,
    Decision,
    Exception_,
    RiskAcceptance,
    RoadmapTask,
    Evidence,
    Project,
    ProjectProfile,
    ComplianceState,
)
from norma.domain.identifiers import (
    generate_finding_id,
    generate_decision_id,
    generate_task_id,
    generate_evidence_id,
    generate_requirement_id,
)
from norma.domain.states import (
    FindingState,
    DecisionState,
    TaskState,
    EvidenceState,
)


class TestVerificationMethod(unittest.TestCase):
    """Pruebas de los métodos de verificación."""

    def test_automated_method(self):
        method = VerificationMethod(
            method_type=VerificationMethodType.AUTOMATED,
            command=["python", "-c", "print('hello')"],
            timeout_seconds=30,
        )
        self.assertEqual(method.method_type, VerificationMethodType.AUTOMATED)
        self.assertEqual(method.command, ["python", "-c", "print('hello')"])

    def test_manual_method(self):
        method = VerificationMethod(
            method_type=VerificationMethodType.MANUAL,
            review_criteria=["Revisar política", "Verificar implementación"],
            required_evidence_types=["DOCUMENTAL"],
            requires_human=True,
        )
        self.assertEqual(method.method_type, VerificationMethodType.MANUAL)
        self.assertTrue(method.requires_human)

    def test_not_supported_method(self):
        method = VerificationMethod(
            method_type=VerificationMethodType.NOT_SUPPORTED,
        )
        self.assertEqual(method.method_type, VerificationMethodType.NOT_SUPPORTED)


class TestAutomatedVerificationExecutor(unittest.TestCase):
    """Pruebas del ejecutor de verificación automática."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.executor = AutomatedVerificationExecutor()

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_can_execute(self):
        method = VerificationMethod(method_type=VerificationMethodType.AUTOMATED, command=["echo", "test"])
        self.assertTrue(self.executor.can_execute(method))

        method2 = VerificationMethod(method_type=VerificationMethodType.MANUAL)
        self.assertFalse(self.executor.can_execute(method2))

    def test_execute_success(self):
        import sys
        # Requisito de catálogo simulado
        requirement = Mock()
        requirement.id = "REQ-001"

        context = EvaluationContext(
            project=Mock(),
            profile=Mock(),
            catalog_service=Mock(),
            project_root=self.temp_dir,
        )

        # Usa el ejecutable de Python actual por compatibilidad multiplataforma
        method = VerificationMethod(
            method_type=VerificationMethodType.AUTOMATED,
            command=[sys.executable, "-c", "print('hello')"],
        )

        result = self.executor.execute(requirement, method, context)
        print(f"Result: success={result.success}, output={result.output}, error={result.error}, exit_code={result.exit_code}")
        self.assertTrue(result.success)
        self.assertIn("hello", result.output)
        self.assertEqual(result.exit_code, 0)

    def test_execute_failure(self):
        requirement = Mock()
        requirement.id = "REQ-001"

        context = EvaluationContext(
            project=Mock(),
            profile=Mock(),
            catalog_service=Mock(),
            project_root=self.temp_dir,
        )

        method = VerificationMethod(
            method_type=VerificationMethodType.AUTOMATED,
            command=["python", "-c", "import sys; sys.exit(1)"],
        )

        result = self.executor.execute(requirement, method, context)
        self.assertFalse(result.success)
        self.assertNotEqual(result.exit_code, 0)


class TestManualVerificationExecutor(unittest.TestCase):
    """Pruebas del ejecutor de verificación manual."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.executor = ManualVerificationExecutor()

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_can_execute(self):
        method = VerificationMethod(method_type=VerificationMethodType.MANUAL)
        self.assertTrue(self.executor.can_execute(method))

        method2 = VerificationMethod(method_type=VerificationMethodType.DOCUMENT_REVIEW)
        self.assertTrue(self.executor.can_execute(method2))

        method3 = VerificationMethod(method_type=VerificationMethodType.AUTOMATED)
        self.assertFalse(self.executor.can_execute(method3))

    def test_execute_creates_task(self):
        requirement = Mock()
        requirement.id = "REQ-001"
        requirement.operative_paraphrase = "Test requirement"

        context = EvaluationContext(
            project=Mock(),
            profile=Mock(),
            catalog_service=Mock(),
            project_root=self.temp_dir,
        )

        method = VerificationMethod(
            method_type=VerificationMethodType.MANUAL,
            review_criteria=["Criterion 1", "Criterion 2"],
            required_evidence_types=["DOCUMENTAL"],
        )

        result = self.executor.execute(requirement, method, context)
        self.assertFalse(result.success)
        self.assertIn("pendiente", result.output.lower())
        self.assertEqual(len(context.tasks), 1)
        self.assertEqual(context.tasks[0].criterios_aceptacion, ["Criterion 1", "Criterion 2"])


class TestEvidenceCollector(unittest.TestCase):
    """Pruebas de la recogida de evidencias."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.collector = EvidenceCollector(self.temp_dir)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_collect_automated_success(self):
        finding = Finding(
            id=generate_finding_id(),
            requirement_id="REQ-001",
            assessment_id="ASM-001",
            descripcion="Test finding",
        )

        evidence = self.collector.collect_automated(
            finding=finding,
            requirement_id="REQ-001",
            command=[sys.executable, "-c", "print('test output')"],
        )

        self.assertEqual(evidence.tipo, "AUTOMATICA")
        self.assertEqual(evidence.estado, EvidenceState.COLLECTED)
        self.assertIn("test output", evidence.salida)
        self.assertTrue(evidence.contenido_hash)

    def test_collect_automated_failure(self):
        finding = Finding(
            id=generate_finding_id(),
            requirement_id="REQ-001",
            assessment_id="ASM-001",
            descripcion="Test finding",
        )

        # Usa un comando que falla de forma multiplataforma
        evidence = self.collector.collect_automated(
            finding=finding,
            requirement_id="REQ-001",
            command=[sys.executable, "-c", "import sys; sys.exit(1)"],
        )

        self.assertEqual(evidence.estado, EvidenceState.REJECTED)

    def test_collect_document(self):
        finding = Finding(
            id=generate_finding_id(),
            requirement_id="REQ-001",
            assessment_id="ASM-001",
            descripcion="Test finding",
        )

        # Crea el documento de prueba
        doc_path = self.temp_dir / "policy.pdf"
        doc_path.write_text("Test policy document", encoding="utf-8")

        evidence = self.collector.collect_document(
            finding=finding,
            requirement_id="REQ-001",
            file_path=doc_path,
        )

        self.assertEqual(evidence.tipo, "DOCUMENTAL")
        self.assertEqual(evidence.estado, EvidenceState.COLLECTED)
        self.assertTrue(evidence.contenido_hash)

    def test_collect_screenshot(self):
        finding = Finding(
            id=generate_finding_id(),
            requirement_id="REQ-001",
            assessment_id="ASM-001",
            descripcion="Test finding",
        )

        image_data = b"fake png data"
        evidence = self.collector.collect_screenshot(
            finding=finding,
            requirement_id="REQ-001",
            image_data=image_data,
        )

        self.assertEqual(evidence.tipo, "CAPTURA_PANTALLA")
        self.assertEqual(evidence.estado, EvidenceState.COLLECTED)


class TestEvidenceValidator(unittest.TestCase):
    """Pruebas de la validación de evidencias."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.validator = EvidenceValidator(self.temp_dir)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_validate_hash(self):
        import hashlib
        test_content = "test content"
        initial_hash = hashlib.sha256(test_content.encode()).hexdigest()
        
        # Crea primero el fichero de prueba
        test_file = self.temp_dir / "test.txt"
        test_file.write_text(test_content, encoding="utf-8")
        
        evidence = Evidence(
            id=generate_evidence_id(),
            finding_id="FND-001",
            requirement_id="REQ-001",
            tipo="DOCUMENTAL",
            descripcion="Test",
            contenido_hash=initial_hash,
            contenido_ref=str(test_file),
            ejecutado_por="test",
        )

        evidence.contenido_hash = "test_hash_wrong"
        self.assertFalse(self.validator.validate_hash(evidence))

        # Hash correcto
        evidence.contenido_hash = hashlib.sha256(test_content.encode()).hexdigest()
        self.assertTrue(self.validator.validate_hash(evidence))

    def test_validate_relevance(self):
        test_file = self.temp_dir / "policy.txt"
        test_file.write_text("Esta es una política de seguridad de la información con cifrado", encoding="utf-8")

        evidence = Evidence(
            id=generate_evidence_id(),
            finding_id="FND-001",
            requirement_id="REQ-001",
            tipo="DOCUMENTAL",
            descripcion="Test",
            contenido_hash="hash",
            contenido_ref=str(test_file),
            ejecutado_por="test",
        )

        relevant, msg = self.validator.validate_relevance(evidence, "REQ-001", ["seguridad", "cifrado"])
        self.assertTrue(relevant)

        relevant2, msg2 = self.validator.validate_relevance(evidence, "REQ-002", ["finanzas", "contabilidad"])
        self.assertFalse(relevant2)


class TestAutomatedEvidence(unittest.TestCase):
    """Pruebas de los ayudantes de evidencias automáticas."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_from_config_file(self):
        config_path = self.temp_dir / "config.yaml"
        config_path.write_text("key: value\n", encoding="utf-8")

        evidence = AutomatedEvidence.from_config_file(
            config_path=config_path,
            requirement_id="REQ-001",
            finding_id="FND-001",
        )

        self.assertIsNotNone(evidence)
        self.assertEqual(evidence.tipo, "TECNICA")
        self.assertEqual(evidence.estado, EvidenceState.COLLECTED)

    def test_from_command_output(self):
        # Usa Python actual para imprimir, lo que funciona en cualquier plataforma
        evidence = AutomatedEvidence.from_command_output(
            command=[sys.executable, "-c", "print('hello world')"],
            working_dir=self.temp_dir,
            requirement_id="REQ-001",
            finding_id="FND-001",
        )

        self.assertEqual(evidence.tipo, "AUTOMATICA")
        self.assertEqual(evidence.estado, EvidenceState.COLLECTED)
        self.assertIn("hello world", evidence.salida)


class TestManualEvidence(unittest.TestCase):
    """Pruebas de los ayudantes de evidencias manuales."""

    def test_from_document(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        try:
            doc_path = self.temp_dir / "policy.pdf"
            doc_path.write_bytes(b"%PDF fake content")

            evidence = ManualEvidence.from_document(
                file_path=doc_path,
                requirement_id="REQ-001",
                finding_id="FND-001",
                description="Política de seguridad",
                collector="auditor",
            )

            self.assertEqual(evidence.tipo, "DOCUMENTAL")
            self.assertEqual(evidence.estado, EvidenceState.COLLECTED)
            self.assertEqual(evidence.ejecutado_por, "auditor")
        finally:
            shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_from_witness_statement(self):
        evidence = ManualEvidence.from_witness_statement(
            requirement_id="REQ-001",
            finding_id="FND-001",
            statement="Vi que se implementó el cifrado",
            witness="Juan Pérez",
            role="Administrador de sistemas",
        )

        self.assertEqual(evidence.tipo, "TESTIGO")
        self.assertIn("Juan Pérez", evidence.parametros["witness"])

    def test_from_expert_report(self):
        evidence = ManualEvidence.from_expert_report(
            requirement_id="REQ-001",
            finding_id="FND-001",
            expert="Dra. María García",
            credentials="PhD en Criptografía, CISSP",
            report="Se ha verificado la implementación de AES-256",
            conclusion="Cumple con los requisitos de cifrado",
        )

        self.assertEqual(evidence.tipo, "PERICIAL")
        self.assertIn("Dra. María García", evidence.parametros["expert"])


class TestDecisionManager(unittest.TestCase):
    """Pruebas de la gestión de decisiones."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.manager = DecisionManager(self.temp_dir)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_propose_treatment(self):
        proposal = self.manager.propose_treatment(
            finding_id="FND-001",
            requirement_id="REQ-001",
            description="Implementar cifrado",
            justification="Requerido por RGPD Art. 32",
            treatment_plan="Configurar TLS 1.3 en todos los endpoints",
            deadline="2026-12-31",
        )

        self.assertEqual(proposal.decision_type, DecisionType.TREATMENT)
        self.assertEqual(proposal.finding_id, "FND-001")
        self.assertEqual(proposal.status, "PENDING_REVIEW")

    def test_propose_exception(self):
        proposal = self.manager.propose_exception(
            finding_id="FND-001",
            requirement_id="REQ-001",
            scope="Solo servidor legacy",
            condition="Revisar en 6 meses",
            expires_at="2026-06-30",
            justification="Migración planificada",
        )

        self.assertEqual(proposal.decision_type, DecisionType.EXCEPTION)
        self.assertEqual(proposal.exception_scope, "Solo servidor legacy")
        self.assertEqual(proposal.exception_condition, "Revisar en 6 meses")

    def test_approve_proposal(self):
        proposal = self.manager.propose_treatment(
            finding_id="FND-001",
            requirement_id="REQ-001",
            description="Test",
            justification="Test",
            treatment_plan="Test",
        )

        decision = self.manager.approve_proposal(proposal.id, "human-reviewer", "Aprobado")

        self.assertEqual(decision.estado, DecisionState.APPROVED)
        self.assertEqual(decision.aprobado_por, "human-reviewer")
        self.assertIsNotNone(decision.aprobado_en)

    def test_reject_proposal(self):
        proposal = self.manager.propose_treatment(
            finding_id="FND-001",
            requirement_id="REQ-001",
            description="Test",
            justification="Test",
            treatment_plan="Test",
        )

        rejected = self.manager.reject_proposal(proposal.id, "human-reviewer", "No necesario")

        self.assertEqual(rejected.status, "REJECTED")


class TestExceptionManager(unittest.TestCase):
    """Pruebas de la gestión de excepciones."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.manager = ExceptionManager(self.temp_dir)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_create_exception(self):
        exception = self.manager.create_exception(
            requirement_id="REQ-001",
            finding_id="FND-001",
            decision_id="DEC-001",
            scope="Solo servidor legacy XYZ",
            review_condition="Revisar en 6 meses o al migrar",
            expires_at="2026-06-30",
            created_by="human-reviewer",
        )

        self.assertTrue(exception.activa)
        self.assertEqual(exception.alcance, "Solo servidor legacy XYZ")
        self.assertEqual(exception.condicion_revision, "Revisar en 6 meses o al migrar")

    def test_revoke_exception(self):
        exception = self.manager.create_exception(
            requirement_id="REQ-001",
            finding_id="FND-001",
            decision_id="DEC-001",
            scope="Test",
            review_condition="Test",
        )

        revoked = self.manager.revoke_exception(exception.id, "Servidor migrado", "admin")

        self.assertFalse(revoked.activa)
        self.assertIn("REVOCADA", revoked.condicion_revision)

    def test_check_expirations(self):
        # Crea una excepción vencida
        expired = self.manager.create_exception(
            requirement_id="REQ-001",
            finding_id="FND-001",
            decision_id="DEC-001",
            scope="Test",
            review_condition="Test",
            expires_at="2020-01-01",  # Fecha pasada
        )

        expired_list = self.manager.check_expirations()
        self.assertEqual(len(expired_list), 1)
        self.assertFalse(expired_list[0].activa)


class TestRiskAcceptanceManager(unittest.TestCase):
    """Pruebas de la gestión de aceptaciones de riesgo."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.manager = RiskAcceptanceManager(self.temp_dir)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_create_acceptance(self):
        acceptance = self.manager.create_acceptance(
            finding_id="FND-001",
            requirement_id="REQ-001",
            decision_id="DEC-001",
            risk_description="Falta de cifrado en reposo",
            risk_impact="ALTO",
            risk_likelihood="MEDIA",
            residual_risk="ACEPTABLE",
            mitigation_measures=["Monitoreo continuo", "Plan de migración a 6 meses"],
            accepted_by="CISO",
            review_date="2026-12-31",
        )

        self.assertTrue(acceptance.active)
        self.assertEqual(acceptance.risk_impact, "ALTO")
        self.assertEqual(len(acceptance.mitigation_measures), 2)


class TestReevaluationManager(unittest.TestCase):
    """Pruebas de la gestión de reevaluaciones."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.catalog_db = GlobalDatabase(self.temp_dir / "global.db")
        self.catalog_db.initialize()
        self.catalog_service = CatalogService(self.catalog_db.connect())
        load_initial_catalog(self.catalog_service)

        self.manager = ReevaluationManager(
            project_root=self.temp_dir,
            catalog_service=self.catalog_service,
        )

    def tearDown(self):
        close_all_databases()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_create_trigger(self):
        trigger = self.manager.create_trigger(
            trigger_type=TriggerType.SCHEDULED,
            project_id="PRJ-001",
            priority=TriggerPriority.NORMAL,
            description="Reevaluación trimestral",
            scheduled_for=(datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
        )

        self.assertEqual(trigger.trigger_type, TriggerType.SCHEDULED)
        self.assertEqual(trigger.project_id, "PRJ-001")

    def test_schedule_periodic(self):
        triggers = self.manager.schedule_periodic_reevaluations(
            project_id="PRJ-001",
            interval_days=90,
            priority=TriggerPriority.NORMAL,
        )

        self.assertEqual(len(triggers), 4)
        for t in triggers:
            self.assertEqual(t.trigger_type, TriggerType.SCHEDULED)

    def test_create_default_triggers(self):
        triggers = create_default_triggers(self.manager, "PRJ-001")
        self.assertGreater(len(triggers), 0)


class TestCriticalControlPolicy(unittest.TestCase):
    """Pruebas de las políticas de controles críticos."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.policy = CriticalControlPolicy(self.temp_dir)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_add_rule(self):
        rule = CriticalControlRule(
            id="TEST-001",
            name="Test Rule",
            category=ControlCategory.LEGAL_MANDATORY,
            description="Test rule",
            instrument_ids=["TEST-INST"],
            article_patterns=["Art. 1"],
            actions=[PolicyAction.BLOCK_EXCEPTION],
            allow_override=False,
        )

        self.policy.add_rule(rule)
        self.assertEqual(len(self.policy.rules), 1)

    def test_check_requirement(self):
        rule = CriticalControlRule(
            id="TEST-001",
            name="Test Rule",
            category=ControlCategory.LEGAL_MANDATORY,
            description="Test rule",
            instrument_ids=["RD-311-2022"],
            article_patterns=["Art. 16"],
            actions=[PolicyAction.BLOCK_EXCEPTION],
        )
        self.policy.add_rule(rule)

        # Usa un objeto simple en lugar de Mock para un acceso a atributos fiable
        class TestRequirement:
            def __init__(self):
                self.id = "REQ-001"
                self.instrument_id = "RD-311-2022"
                self.article = "Art. 16"
                self.operative_paraphrase = "Cifrado de comunicaciones"
                self.official_text = ""

        req = TestRequirement()

        violations = self.policy.check_requirement(req, "FND-001")
        self.assertEqual(len(violations), 1)
        self.assertEqual(violations[0].rule_id, "TEST-001")

    def test_can_create_exception(self):
        rule = CriticalControlRule(
            id="TEST-001",
            name="Test Rule",
            category=ControlCategory.LEGAL_MANDATORY,
            description="Test rule",
            instrument_ids=["RD-311-2022"],
            article_patterns=["Art. 16"],
            actions=[PolicyAction.BLOCK_EXCEPTION],
            allow_override=False,
        )
        self.policy.add_rule(rule)

        req = Mock()
        req.id = "REQ-001"
        req.instrument_id = "RD-311-2022"
        req.article = "Art. 16"

        can_create, reason = self.policy.can_create_exception(req)
        self.assertFalse(can_create)
        self.assertIn("Bloqueado", reason)

    def test_default_critical_controls(self):
        policy = CriticalControlPolicy(self.temp_dir)
        rules = create_default_critical_controls(policy)

        self.assertGreater(len(rules), 0)
        # Comprueba las reglas del RGPD
        gdpr_rules = [r for r in rules if r.category == ControlCategory.DATA_PROTECTION_CORE]
        self.assertGreater(len(gdpr_rules), 0)
        # Comprueba las reglas del AI Act
        ai_rules = [r for r in rules if r.category == ControlCategory.REGULATORY_NON_DEROGABLE]
        self.assertGreater(len(ai_rules), 0)


class TestNonExceptionableControl(unittest.TestCase):
    """Pruebas del ayudante de controles no excepcionables."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.policy = CriticalControlPolicy(self.temp_dir)
        create_default_critical_controls(self.policy)
        self.helper = NonExceptionableControl(self.policy)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _make_req(self, instrument_id: str, article: str, keywords: str = "", req_id: str = "REQ-001"):
        class TestRequirement:
            def __init__(self):
                self.id = req_id
                self.instrument_id = instrument_id
                self.article = article
                self.operative_paraphrase = keywords
                self.official_text = keywords
        return TestRequirement()

    def test_is_non_exceptionable(self):
        # El RGPD Art. 6 exige palabras clave como "base jurídica", "licitud", "consentimiento"
        req = self._make_req("REG-2016-679", "Art. 6", "base jurídica licitud consentimiento")

        is_blocked, reason = self.helper.is_non_exceptionable(req)
        self.assertTrue(is_blocked)

    def test_get_blocking_rules(self):
        # ENS Art. 16 (CC-ENS-001) tiene allow_override=True, así que no está en las reglas de bloqueo
        # Pero el RGPD Art. 6 (CC-GDPR-001) tiene allow_override=False
        req = self._make_req("REG-2016-679", "Art. 6", "base jurídica licitud consentimiento")

        blocking = self.helper.get_blocking_rules(req)
        self.assertGreater(len(blocking), 0)

    def test_get_override_requirements(self):
        # ENS Art. 16 (CC-ENS-001) tiene allow_override=True con override_requires=["CISO"]
        req = self._make_req("RD-311-2022", "Art. 16", "cifrado comunicaciones tls")

        overrides = self.helper.get_override_requirements(req)
        self.assertIn("CISO", overrides)
        req.instrument_id = "RD-311-2022"
        req.article = "Art. 16"

        overrides = self.helper.get_override_requirements(req)
        self.assertIn("CISO", overrides)
        self.assertIn("DPO", overrides)


if __name__ == "__main__":
    unittest.main()