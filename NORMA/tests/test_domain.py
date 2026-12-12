# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Pruebas de los modelos de dominio."""

import unittest
from datetime import datetime, timezone, timedelta

from norma.domain.identifiers import (
    generate_id,
    generate_requirement_id,
    generate_finding_id,
    generate_decision_id,
    generate_task_id,
    generate_evidence_id,
    generate_project_id,
    generate_assessment_id,
    parse_id,
    is_valid_id,
    ID_PREFIX_REQUIREMENT,
    ID_PREFIX_FINDING,
    ID_PREFIX_DECISION,
    ID_PREFIX_EXCEPTION,
    ID_PREFIX_TASK,
    ID_PREFIX_EVIDENCE,
    ID_PREFIX_PROJECT,
    ID_PREFIX_ASSESSMENT,
)
from norma.domain.states import (
    ComplianceState,
    RequirementState,
    FindingState,
    DecisionState,
    TaskState,
    EvidenceState,
    validate_transition,
    TransitionError,
    get_allowed_transitions,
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
from norma.domain.relationships import (
    RelationshipType,
    Relationship,
    DependencyGraph,
    CycleDetectedError,
    build_task_dependency_graph,
    detect_cycles_in_tasks,
)
from norma.domain.criticality import (
    CriticalityLevel,
    PriorityLevel,
    IntrinsicCriticality,
    EffectivePriority,
    calculate_effective_priority,
    propagate_priority,
)
from norma.domain.contracts import (
    NotFoundError,
    ConflictError,
    ValidationError,
    EventTypes,
)


class TestIdentifiers(unittest.TestCase):
    """Pruebas de la generación de identificadores estables."""

    def test_generate_id_format(self):
        id_str = generate_id("TEST")
        self.assertTrue(id_str.startswith("TEST-"))
        parts = id_str.split("-")
        self.assertEqual(len(parts), 3)
        self.assertEqual(parts[0], "TEST")
        self.assertEqual(len(parts[1]), 16)  # timestamp hex
        self.assertEqual(len(parts[2]), 12)  # random hex

    def test_uniqueness(self):
        ids = {generate_id("TEST") for _ in range(1000)}
        self.assertEqual(len(ids), 1000)

    def test_parse_id(self):
        id_str = generate_requirement_id()
        parsed = parse_id(id_str)
        self.assertIsNotNone(parsed)
        prefix, timestamp_ms, counter = parsed
        self.assertEqual(prefix, ID_PREFIX_REQUIREMENT)
        self.assertGreater(timestamp_ms, 0)
        self.assertGreaterEqual(counter, 0)

    def test_is_valid_id(self):
        valid_id = generate_requirement_id()
        self.assertTrue(is_valid_id(valid_id, ID_PREFIX_REQUIREMENT))
        self.assertFalse(is_valid_id(valid_id, ID_PREFIX_FINDING))
        self.assertFalse(is_valid_id("INVALID-FORMAT", ID_PREFIX_REQUIREMENT))
        self.assertFalse(is_valid_id("", ID_PREFIX_REQUIREMENT))

    def test_all_prefixes(self):
        prefixes = [
            ID_PREFIX_REQUIREMENT, ID_PREFIX_FINDING, ID_PREFIX_DECISION,
            ID_PREFIX_EXCEPTION, ID_PREFIX_TASK, ID_PREFIX_EVIDENCE,
            ID_PREFIX_PROJECT, ID_PREFIX_ASSESSMENT,
        ]
        for prefix in prefixes:
            gen_func = {
                ID_PREFIX_REQUIREMENT: generate_requirement_id,
                ID_PREFIX_FINDING: generate_finding_id,
                ID_PREFIX_DECISION: generate_decision_id,
                ID_PREFIX_EXCEPTION: lambda: generate_id(ID_PREFIX_EXCEPTION),
                ID_PREFIX_TASK: generate_task_id,
                ID_PREFIX_EVIDENCE: generate_evidence_id,
                ID_PREFIX_PROJECT: generate_project_id,
                ID_PREFIX_ASSESSMENT: generate_assessment_id,
            }[prefix]
            id_str = gen_func()
            self.assertTrue(is_valid_id(id_str, prefix), f"Failed for {prefix}")


class TestStates(unittest.TestCase):
    """Pruebas de las transiciones de estado."""

    def test_compliance_state_properties(self):
        self.assertTrue(ComplianceState.CONFORME.is_compliant)
        self.assertTrue(ComplianceState.NO_CONFORME.is_non_compliant)
        self.assertTrue(ComplianceState.PENDIENTE.requires_action)
        self.assertTrue(ComplianceState.CONFORME.is_final)
        self.assertFalse(ComplianceState.PENDIENTE.is_final)

    def test_valid_compliance_transitions(self):
        # PENDIENTE -> cualquier estado
        for target in ComplianceState:
            if target != ComplianceState.PENDIENTE:
                validate_transition(ComplianceState.PENDIENTE, target)

    def test_invalid_compliance_transitions(self):
        # CONFORME no puede ir a NO_APLICA directamente
        with self.assertRaises(TransitionError):
            validate_transition(ComplianceState.CONFORME, ComplianceState.NO_APLICA)
        # EXCEPCION_ACEPTADA no puede ir a CONFORME
        with self.assertRaises(TransitionError):
            validate_transition(ComplianceState.EXCEPCION_ACEPTADA, ComplianceState.CONFORME)

    def test_requirement_state_transitions(self):
        validate_transition(RequirementState.DRAFT, RequirementState.ACTIVE)
        validate_transition(RequirementState.ACTIVE, RequirementState.SUPERSEDED)
        validate_transition(RequirementState.ACTIVE, RequirementState.REPEALED)
        with self.assertRaises(TransitionError):
            validate_transition(RequirementState.REPEALED, RequirementState.ACTIVE)

    def test_finding_state_transitions(self):
        validate_transition(FindingState.OPEN, FindingState.IN_TREATMENT)
        validate_transition(FindingState.IN_TREATMENT, FindingState.RESOLVED)
        validate_transition(FindingState.RESOLVED, FindingState.OPEN)  # Reabrir
        with self.assertRaises(TransitionError):
            validate_transition(FindingState.FALSE_POSITIVE, FindingState.IN_TREATMENT)

    def test_decision_state_transitions(self):
        validate_transition(DecisionState.PROPOSED, DecisionState.APPROVED)
        validate_transition(DecisionState.PROPOSED, DecisionState.REJECTED)
        validate_transition(DecisionState.APPROVED, DecisionState.EXPIRED)
        with self.assertRaises(TransitionError):
            validate_transition(DecisionState.REJECTED, DecisionState.APPROVED)

    def test_task_state_transitions(self):
        validate_transition(TaskState.PENDING, TaskState.IN_PROGRESS)
        validate_transition(TaskState.IN_PROGRESS, TaskState.COMPLETED)
        validate_transition(TaskState.IN_PROGRESS, TaskState.BLOCKED)
        validate_transition(TaskState.BLOCKED, TaskState.PENDING)
        with self.assertRaises(TransitionError):
            validate_transition(TaskState.COMPLETED, TaskState.IN_PROGRESS)

    def test_evidence_state_transitions(self):
        validate_transition(EvidenceState.COLLECTED, EvidenceState.VALIDATED)
        validate_transition(EvidenceState.COLLECTED, EvidenceState.REJECTED)
        validate_transition(EvidenceState.VALIDATED, EvidenceState.EXPIRED)
        with self.assertRaises(TransitionError):
            validate_transition(EvidenceState.REJECTED, EvidenceState.VALIDATED)

    def test_cross_type_transition_error(self):
        with self.assertRaises(TransitionError):
            validate_transition(ComplianceState.CONFORME, RequirementState.ACTIVE)

    def test_get_allowed_transitions(self):
        allowed = get_allowed_transitions(ComplianceState.PENDIENTE)
        self.assertEqual(len(allowed), 5)
        self.assertIn(ComplianceState.CONFORME, allowed)


class TestEntities(unittest.TestCase):
    """Pruebas de las entidades del dominio."""

    def test_project_creation(self):
        profile = ProjectProfile(pais_operacion=["ES"], sector="tecnologia")
        project = Project(nombre="TestProj", perfil=profile)
        self.assertTrue(is_valid_id(project.id, ID_PREFIX_PROJECT))
        self.assertEqual(project.nombre, "TestProj")
        self.assertEqual(project.perfil.sector, "tecnologia")

    def test_project_validation(self):
        with self.assertRaises(ValueError):
            Project(nombre="")  # nombre vacío
        with self.assertRaises(ValueError):
            Project(nombre="Test", id="INVALID-ID")

    def test_project_touch(self):
        project = Project(nombre="Test")
        original = project.actualizado_en
        import time
        time.sleep(0.01)
        updated = project.touch()
        self.assertNotEqual(updated.actualizado_en, original)

    def test_requirement_creation(self):
        req = Requirement(
            instrumento_id="INST-001",
            version_instrumento="1.0",
            articulo="Art. 32",
            sujeto_obligado="Responsable del tratamiento",
            rol_sujeto="RESPONSABLE",
            texto_oficial="El responsable aplicará medidas...",
            evidencia_requerida="Documentación de medidas técnicas",
        )
        self.assertTrue(is_valid_id(req.id, ID_PREFIX_REQUIREMENT))
        self.assertEqual(req.estado, RequirementState.ACTIVE)

    def test_requirement_state_change(self):
        req = Requirement(
            instrumento_id="INST-001", version_instrumento="1.0", articulo="Art. 1",
            sujeto_obligado="Test", rol_sujeto="TEST", texto_oficial="Test",
            evidencia_requerida="Test",
        )
        updated = req.change_state(RequirementState.SUPERSEDED, "admin", "Nueva versión publicada")
        self.assertEqual(updated.estado, RequirementState.SUPERSEDED)
        self.assertEqual(updated.responsable_validacion, "admin")

    def test_finding_creation(self):
        finding = Finding(
            requirement_id="REQ-123",
            assessment_id="ASM-456",
            descripcion="Falta cifrado en reposo",
            criticidad_intrinseca="ALTA",
        )
        self.assertTrue(is_valid_id(finding.id, ID_PREFIX_FINDING))
        self.assertEqual(finding.compliance_state, ComplianceState.PENDIENTE)
        self.assertEqual(finding.estado, FindingState.OPEN)

    def test_finding_compliance_state_change(self):
        finding = Finding(
            requirement_id="REQ-123", assessment_id="ASM-456",
            descripcion="Test", criticidad_intrinseca="MEDIA",
        )
        # PENDIENTE -> NO_CONFORME
        updated = finding.change_compliance_state(
            ComplianceState.NO_CONFORME, "agent", "Detectado en auditoría"
        )
        self.assertEqual(updated.compliance_state, ComplianceState.NO_CONFORME)
        self.assertEqual(updated.estado, FindingState.OPEN)

        # NO_CONFORME -> CONFORME con evidencia
        updated2 = updated.change_compliance_state(
            ComplianceState.CONFORME, "agent", "Corregido", evidence_id="EVD-789"
        )
        self.assertEqual(updated2.compliance_state, ComplianceState.CONFORME)
        self.assertEqual(updated2.estado, FindingState.RESOLVED)
        self.assertIn("EVD-789", updated2.evidencia_ids)
        self.assertIsNotNone(updated2.resuelto_en)

    def test_decision_creation(self):
        decision = Decision(
            finding_id="FND-123",
            requirement_id="REQ-123",
            descripcion="Implementar cifrado AES-256",
            justificacion="Requerido por RGPD Art. 32",
        )
        self.assertTrue(is_valid_id(decision.id, ID_PREFIX_DECISION))
        self.assertEqual(decision.estado, DecisionState.PROPOSED)
        self.assertEqual(decision.propuesto_por, "agent")

    def test_decision_approve_reject(self):
        decision = Decision(
            finding_id="FND-123", requirement_id="REQ-123",
            descripcion="Test", justificacion="Test",
        )
        # Aprobar
        approved = decision.approve("human-reviewer")
        self.assertEqual(approved.estado, DecisionState.APPROVED)
        self.assertEqual(approved.aprobado_por, "human-reviewer")
        self.assertIsNotNone(approved.aprobado_en)

        # Rechazar
        rejected = decision.reject("human-reviewer", "No es necesario")
        self.assertEqual(rejected.estado, DecisionState.REJECTED)
        self.assertIn("[RECHAZADA]", rejected.justificacion)

    def test_exception_creation(self):
        exc = Exception_(
            requirement_id="REQ-123",
            finding_id="FND-123",
            decision_id="DEC-123",
            alcance="Solo para servidor legacy XYZ",
            condicion_revision="Revisar en 6 meses o al migrar servidor",
        )
        self.assertTrue(is_valid_id(exc.id, ID_PREFIX_EXCEPTION))
        self.assertTrue(exc.activa)

    def test_exception_revoke(self):
        exc = Exception_(
            requirement_id="REQ-123", finding_id="FND-123", decision_id="DEC-123",
            alcance="Test", condicion_revision="Test",
        )
        revoked = exc.revoke("Servidor migrado")
        self.assertFalse(revoked.activa)
        self.assertIn("[REVOCADA]", revoked.condicion_revision)

    def test_roadmap_task_creation(self):
        task = RoadmapTask(
            finding_id="FND-123",
            requirement_id="REQ-123",
            titulo="Implementar cifrado",
            descripcion="Configurar AES-256 en BD",
            criticidad_intrinseca="ALTA",
        )
        self.assertTrue(is_valid_id(task.id, ID_PREFIX_TASK))
        self.assertEqual(task.estado, TaskState.PENDING)
        self.assertEqual(task.prioridad_efectiva, 0)

    def test_task_lifecycle(self):
        task = RoadmapTask(
            finding_id="FND-123", requirement_id="REQ-123",
            titulo="Test", descripcion="Test", criticidad_intrinseca="MEDIA",
        )
        # Iniciar
        started = task.start("dev1")
        self.assertEqual(started.estado, TaskState.IN_PROGRESS)
        self.assertIsNotNone(started.iniciado_en)
        self.assertEqual(started.asignado_a, "dev1")

        # Bloquear
        blocked = started.block("Esperando aprobación seguridad")
        self.assertEqual(blocked.estado, TaskState.BLOCKED)

        # Desbloquear
        unblocked = blocked.unblock()
        self.assertEqual(unblocked.estado, TaskState.PENDING)

        # Completar
        completed = started.complete(["EVD-111", "EVD-222"])
        self.assertEqual(completed.estado, TaskState.COMPLETED)
        self.assertIsNotNone(completed.completado_en)
        self.assertEqual(completed.evidencias_requeridas, ["EVD-111", "EVD-222"])

    def test_task_dependencies(self):
        task = RoadmapTask(
            finding_id="FND-1", requirement_id="REQ-1",
            titulo="T1", descripcion="D1", criticidad_intrinseca="MEDIA",
        )
        task2 = task.add_dependency("TSK-OTHER")
        self.assertIn("TSK-OTHER", task2.depende_de)

        # No auto-dependencia
        with self.assertRaises(ValueError):
            task.add_dependency(task.id)

        # Eliminar dependencia
        task3 = task2.remove_dependency("TSK-OTHER")
        self.assertNotIn("TSK-OTHER", task3.depende_de)

    def test_evidence_creation(self):
        evidence = Evidence(
            finding_id="FND-123",
            requirement_id="REQ-123",
            tipo="AUTOMATICA",
            descripcion="Resultado test cifrado",
            contenido_hash="sha256:abc123...",
            contenido_ref="/tmp/test_output.txt",
            ejecutado_por="python -m pytest test_crypto.py",
        )
        self.assertTrue(is_valid_id(evidence.id, ID_PREFIX_EVIDENCE))
        self.assertEqual(evidence.estado, EvidenceState.COLLECTED)

    def test_evidence_validation(self):
        evidence = Evidence(
            finding_id="FND-123", requirement_id="REQ-123",
            tipo="TECNICA", descripcion="Test", contenido_hash="hash123",
            contenido_ref="ref", ejecutado_por="cmd",
        )
        validated = evidence.validate("reviewer1", True)
        self.assertEqual(validated.estado, EvidenceState.VALIDATED)
        self.assertEqual(validated.validado_por, "reviewer1")

        rejected = evidence.validate("reviewer1", False)
        self.assertEqual(rejected.estado, EvidenceState.REJECTED)

    def test_assessment_creation(self):
        profile = ProjectProfile(pais_operacion=["ES"])
        assessment = Assessment(
            project_id="PRJ-123",
            catalogo_id="CAT-ES",
            version_catalogo="2026.1",
            perfil_aplicado=profile,
        )
        self.assertTrue(is_valid_id(assessment.id, ID_PREFIX_ASSESSMENT))
        self.assertEqual(assessment.estado_global, ComplianceState.PENDIENTE)

    def test_assessment_update_counts(self):
        assessment = Assessment(project_id="PRJ-1", catalogo_id="CAT-1", version_catalogo="1.0")
        items = [
            AssessmentItem(requirement_id="REQ-1", estado=ComplianceState.CONFORME),
            AssessmentItem(requirement_id="REQ-2", estado=ComplianceState.NO_CONFORME),
            AssessmentItem(requirement_id="REQ-3", estado=ComplianceState.PENDIENTE),
            AssessmentItem(requirement_id="REQ-4", estado=ComplianceState.NO_APLICA),
            AssessmentItem(requirement_id="REQ-5", estado=ComplianceState.EXCEPCION_ACEPTADA),
        ]
        updated = assessment.update_counts(items)
        self.assertEqual(updated.total_controles, 5)
        self.assertEqual(updated.conformes, 1)
        self.assertEqual(updated.no_conformes, 1)
        self.assertEqual(updated.pendientes, 1)
        self.assertEqual(updated.no_aplica, 1)
        self.assertEqual(updated.excepciones, 1)
        self.assertEqual(updated.estado_global, ComplianceState.NO_CONFORME)


class TestRelationships(unittest.TestCase):
    """Pruebas del grafo de dependencias y las relaciones."""

    def test_relationship_creation(self):
        rel = Relationship(
            type=RelationshipType.TASK_DEPENDS_ON,
            source_id="TSK-1",
            target_id="TSK-2",
        )
        self.assertEqual(rel.source_id, "TSK-1")
        self.assertEqual(rel.target_id, "TSK-2")

    def test_relationship_validation(self):
        with self.assertRaises(ValueError):
            Relationship(type=RelationshipType.TASK_DEPENDS_ON, source_id="", target_id="TSK-2")
        with self.assertRaises(ValueError):
            Relationship(type=RelationshipType.TASK_DEPENDS_ON, source_id="TSK-1", target_id="TSK-1")

    def test_dependency_graph_basic(self):
        graph = DependencyGraph()
        graph.add_edge("A", "B")  # A depende de B
        graph.add_edge("B", "C")  # B depende de C

        self.assertEqual(graph.get_dependencies("A"), ["B"])
        self.assertEqual(graph.get_dependents("C"), ["B"])
        self.assertEqual(graph.get_all_dependencies("A"), {"B", "C"})
        self.assertEqual(graph.get_all_dependents("C"), {"B", "A"})

    def test_cycle_detection(self):
        graph = DependencyGraph()
        graph.add_edge("A", "B")
        graph.add_edge("B", "C")

        # A -> B -> C, intentar C -> A debe fallar
        with self.assertRaises(CycleDetectedError):
            graph.add_edge("C", "A")

    def test_topological_sort(self):
        graph = DependencyGraph()
        graph.add_edge("A", "B")  # A depende de B
        graph.add_edge("B", "C")  # B depende de C
        graph.add_edge("D", "B")  # D depende de B

        order = graph.topological_sort(["A", "B", "C", "D"])
        # Orden correcto: C (sin deps) -> B (dep de C) -> A,D (deps de B)
        self.assertEqual(order[0], "C")  # C primero (sin dependencias)
        self.assertEqual(order[1], "B")  # B segundo (depende de C)
        # A y D pueden estar en cualquier orden después de B
        self.assertIn(order[2], ["A", "D"])
        self.assertIn(order[3], ["A", "D"])
        self.assertNotEqual(order[2], order[3])

    def test_topological_sort_cycle(self):
        graph = DependencyGraph()
        graph.add_edge("A", "B")

        # Añadir B->A crea ciclo y debe fallar en add_edge
        with self.assertRaises(CycleDetectedError):
            graph.add_edge("B", "A")

        # También topological_sort debe detectar ciclo si se crea de otra forma
        graph2 = DependencyGraph()
        graph2._edges["A"].append(("B", RelationshipType.TASK_DEPENDS_ON))
        graph2._edges["B"].append(("A", RelationshipType.TASK_DEPENDS_ON))
        graph2._reverse_edges["B"].append(("A", RelationshipType.TASK_DEPENDS_ON))
        graph2._reverse_edges["A"].append(("B", RelationshipType.TASK_DEPENDS_ON))

        with self.assertRaises(CycleDetectedError):
            graph2.topological_sort(["A", "B"])

    def test_build_task_dependency_graph(self):
        t1_id = generate_task_id()
        t2_id = generate_task_id()
        tasks = [
            RoadmapTask(finding_id="F1", requirement_id="R1", titulo="T1", descripcion="D1", criticidad_intrinseca="MEDIA", id=t1_id),
            RoadmapTask(finding_id="F2", requirement_id="R2", titulo="T2", descripcion="D2", criticidad_intrinseca="ALTA", id=t2_id, depende_de=[t1_id]),
        ]
        graph = build_task_dependency_graph(tasks)
        self.assertEqual(graph.get_dependencies(t2_id), [t1_id])

    def test_detect_cycles_in_tasks(self):
        t1_id = generate_task_id()
        t2_id = generate_task_id()
        tasks = [
            RoadmapTask(finding_id="F1", requirement_id="R1", titulo="T1", descripcion="D1", criticidad_intrinseca="MEDIA", id=t1_id, depende_de=[t2_id]),
            RoadmapTask(finding_id="F2", requirement_id="R2", titulo="T2", descripcion="D2", criticidad_intrinseca="ALTA", id=t2_id, depende_de=[t1_id]),
        ]
        cycles = detect_cycles_in_tasks(tasks)
        self.assertEqual(len(cycles), 1)
        self.assertIn(t1_id, cycles[0])
        self.assertIn(t2_id, cycles[0])


class TestCriticality(unittest.TestCase):
    """Pruebas de los cálculos de criticidad y prioridad."""

    def test_criticality_levels(self):
        self.assertEqual(CriticalityLevel.CRITICA.weight, 1000)
        self.assertEqual(CriticalityLevel.ALTA.weight, 100)
        self.assertEqual(CriticalityLevel.MEDIA.weight, 10)
        self.assertEqual(CriticalityLevel.BAJA.weight, 1)
        self.assertTrue(CriticalityLevel.CRITICA.is_blocking)
        self.assertTrue(CriticalityLevel.ALTA.is_blocking)
        self.assertFalse(CriticalityLevel.MEDIA.is_blocking)

    def test_priority_levels(self):
        self.assertEqual(PriorityLevel.from_score(15000), PriorityLevel.URGENTE)
        self.assertEqual(PriorityLevel.from_score(5000), PriorityLevel.ALTA)
        self.assertEqual(PriorityLevel.from_score(500), PriorityLevel.MEDIA)
        self.assertEqual(PriorityLevel.from_score(50), PriorityLevel.BAJA)
        self.assertEqual(PriorityLevel.from_score(0), PriorityLevel.DIFERIDA)

    def test_intrinsic_criticality(self):
        crit = IntrinsicCriticality.from_string("CRITICA")
        self.assertEqual(crit.level, CriticalityLevel.CRITICA)
        crit2 = IntrinsicCriticality.from_string("INVALID")
        self.assertEqual(crit2.level, CriticalityLevel.MEDIA)

    def test_calculate_effective_priority_base(self):
        ep = calculate_effective_priority(CriticalityLevel.CRITICA)
        self.assertEqual(ep.base_criticality_weight, 1000)
        self.assertEqual(ep.level, PriorityLevel.ALTA)  # 1000 = ALTA

        ep2 = calculate_effective_priority(CriticalityLevel.MEDIA)
        self.assertEqual(ep2.base_criticality_weight, 10)
        self.assertEqual(ep2.level, PriorityLevel.BAJA)

    def test_calculate_effective_priority_deadline(self):
        # Vence en 3 días -> +1000, total 1010 = ALTA (>=1000)
        ep = calculate_effective_priority(CriticalityLevel.MEDIA, deadline_days=3)
        self.assertEqual(ep.deadline_score, 1000)
        self.assertEqual(ep.score, 1010)
        self.assertEqual(ep.level, PriorityLevel.ALTA)

        # Vencido hace 2 días -> +1000 (500*2), total 1010 = ALTA
        ep2 = calculate_effective_priority(CriticalityLevel.MEDIA, deadline_days=0, days_overdue=2)
        self.assertEqual(ep2.deadline_score, 1000)
        self.assertEqual(ep2.level, PriorityLevel.ALTA)

    def test_calculate_effective_priority_blocks_critical(self):
        ep = calculate_effective_priority(CriticalityLevel.BAJA, blocks_critical_tasks=2)
        self.assertEqual(ep.blocking_score, 2000)
        self.assertEqual(ep.score, 2001)
        self.assertEqual(ep.level, PriorityLevel.ALTA)

    def test_calculate_effective_priority_blocked_by(self):
        ep = calculate_effective_priority(CriticalityLevel.ALTA, blocked_by_count=3)
        self.assertEqual(ep.dependency_score, -150)  # -50 * 3

    def test_calculate_effective_priority_critical_path(self):
        ep = calculate_effective_priority(CriticalityLevel.MEDIA, is_blocking_critical_path=True)
        self.assertEqual(ep.dependency_score, 500)

    def test_propagate_priority_simple(self):
        from norma.domain.relationships import DependencyGraph

        graph = DependencyGraph()
        graph.add_edge("TSK-1", "TSK-2")  # TSK-1 depende de TSK-2
        graph.add_edge("TSK-2", "TSK-3")  # TSK-2 depende de TSK-3

        criticality_map = {
            "TSK-1": CriticalityLevel.BAJA,
            "TSK-2": CriticalityLevel.MEDIA,
            "TSK-3": CriticalityLevel.CRITICA,
        }
        deadline_map = {"TSK-1": None, "TSK-2": None, "TSK-3": 5}
        base_priorities = {}

        results = propagate_priority(graph, "TSK-1", criticality_map, deadline_map, base_priorities)

        # TSK-3 (CRITICA + deadline 5 días) = 1000 + 1000 = 2000 -> ALTA
        # TSK-2 (MEDIA, bloquea CRITICA) = 10 + 1000 = 1010 -> MEDIA
        # TSK-1 (BAJA, bloquea MEDIA que bloquea CRITICA) hereda de downstream
        self.assertIn("TSK-1", results)
        self.assertIn("TSK-2", results)
        self.assertIn("TSK-3", results)


class TestContracts(unittest.TestCase):
    """Pruebas de los tipos de error de los contratos."""

    def test_not_found_error(self):
        err = NotFoundError("Requirement", "REQ-123")
        self.assertEqual(err.code, "NOT_FOUND")
        self.assertIn("REQ-123", err.message)
        self.assertEqual(err.details["entity_type"], "Requirement")

    def test_conflict_error(self):
        err = ConflictError("Task", "TSK-123", "Cycle detected")
        self.assertEqual(err.code, "CONFLICT")
        self.assertIn("Cycle detected", err.message)

    def test_validation_error(self):
        err = ValidationError("Project", "nombre", "cannot be empty")
        self.assertEqual(err.code, "VALIDATION_ERROR")
        self.assertIn("nombre", err.message)

    def test_event_types(self):
        self.assertEqual(EventTypes.REQUIREMENT_CREATED, "requirement.created")
        self.assertEqual(EventTypes.FINDING_COMPLIANCE_CHANGED, "finding.compliance_changed")
        self.assertEqual(EventTypes.DECISION_APPROVED, "decision.approved")


if __name__ == "__main__":
    unittest.main()