# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Motor de evaluación: lógica principal de evaluación de cumplimiento."""

from __future__ import annotations
import hashlib
import json
import subprocess
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
from abc import ABC, abstractmethod

from norma.domain.entities import (
    Requirement,
    Finding,
    Decision,
    Exception_,
    RoadmapTask,
    Evidence,
    Assessment,
    AssessmentItem,
    Project,
    ProjectProfile,
    ComplianceState,
    CriticalityLevel,
)
from norma.domain.states import (
    FindingState,
    DecisionState,
    TaskState,
    EvidenceState,
)
from norma.domain.identifiers import (
    generate_finding_id,
    generate_decision_id,
    generate_task_id,
    generate_evidence_id,
    generate_assessment_id,
)
from norma.domain.relationships import RelationshipType
from norma.catalog.models import Requirement as CatalogRequirement
from norma.catalog.applicability import ApplicabilityEngine, ProjectProfile as CatalogProjectProfile
from norma.catalog.service import CatalogService
from norma.evaluation.evidence_requirements import (
    get_required_evidence_types,
    get_all_evidence_requirements,
    validate_evidence_completeness,
    get_minimum_evidence_count,
    EvidenceType,
)


class VerificationMethodType(str, Enum):
    """Tipo de método de verificación."""
    AUTOMATED = "AUTOMATED"           # Ejecución de scripts o comandos
    MANUAL = "MANUAL"                 # Revisión humana de documentos
    DOCUMENT_REVIEW = "DOCUMENT_REVIEW"  # Revisión de documentos aportados
    CODE_ANALYSIS = "CODE_ANALYSIS"   # Análisis estático de código
    CONFIG_CHECK = "CONFIG_CHECK"     # Validación de configuración
    TEST_EXECUTION = "TEST_EXECUTION" # Ejecución de baterías de pruebas
    EXPERT_REVIEW = "EXPERT_REVIEW"   # Revisión humana por especialista
    NOT_SUPPORTED = "NOT_SUPPORTED"   # Sin método de verificación disponible


@dataclass
class VerificationMethod:
    """Definición de cómo verificar un requisito."""
    method_type: VerificationMethodType
    # Para AUTOMATED
    command: Optional[List[str]] = None
    working_dir: Optional[str] = None
    timeout_seconds: int = 60
    success_codes: List[int] = field(default_factory=lambda: [0])
    # Para MANUAL/DOCUMENT_REVIEW
    review_criteria: List[str] = field(default_factory=list)
    required_evidence_types: List[str] = field(default_factory=list)
    # Para CODE_ANALYSIS
    analysis_tool: Optional[str] = None
    analysis_rules: List[str] = field(default_factory=list)
    # Para CONFIG_CHECK
    config_paths: List[str] = field(default_factory=list)
    config_schema: Optional[Dict] = None
    # Para TEST_EXECUTION
    test_command: Optional[List[str]] = None
    test_framework: Optional[str] = None
    # Común
    description: str = ""
    estimated_duration_minutes: int = 5
    requires_human: bool = False


@dataclass
class VerificationResult:
    """Resultado de una verificación individual."""
    requirement_id: str
    method: VerificationMethod
    success: bool
    output: str = ""
    error: str = ""
    evidence_ids: List[str] = field(default_factory=list)
    execution_time_ms: int = 0
    exit_code: Optional[int] = None
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict:
        return {
            "requirement_id": self.requirement_id,
            "method_type": self.method.method_type.value,
            "success": self.success,
            "output": self.output,
            "error": self.error,
            "evidence_ids": self.evidence_ids,
            "execution_time_ms": self.execution_time_ms,
            "exit_code": self.exit_code,
            "timestamp": self.timestamp,
        }


@dataclass
class EvaluationContext:
    """Contexto de ejecución de la evaluación."""
    project: Project
    profile: ProjectProfile
    catalog_service: CatalogService
    project_root: Path
    # Configuración
    auto_collect_evidence: bool = True
    max_parallel_verifications: int = 4
    # Estado durante la evaluación
    current_assessment: Optional[Assessment] = None
    findings: List[Finding] = field(default_factory=list)
    decisions: List[Decision] = field(default_factory=list)
    tasks: List[RoadmapTask] = field(default_factory=list)
    evidences: List[Evidence] = field(default_factory=list)
    verification_results: List[VerificationResult] = field(default_factory=list)


class VerificationExecutor(ABC):
    """Clase base abstracta para los ejecutores de verificación."""

    @abstractmethod
    def can_execute(self, method: VerificationMethod) -> bool:
        pass

    @abstractmethod
    def execute(
        self,
        requirement: CatalogRequirement,
        method: VerificationMethod,
        context: EvaluationContext,
    ) -> VerificationResult:
        pass


class AutomatedVerificationExecutor(VerificationExecutor):
    """Ejecuta verificaciones automatizadas basadas en comandos."""

    def can_execute(self, method: VerificationMethod) -> bool:
        return method.method_type == VerificationMethodType.AUTOMATED and bool(method.command)

    def execute(
        self,
        requirement: CatalogRequirement,
        method: VerificationMethod,
        context: EvaluationContext,
    ) -> VerificationResult:
        start_time = datetime.now(timezone.utc)
        evidence_ids = []

        try:
            result = subprocess.run(
                method.command,
                cwd=method.working_dir or context.project_root,
                capture_output=True,
                text=True,
                timeout=method.timeout_seconds,
            )

            success = result.returncode in method.success_codes

            # Recoge la evidencia si tiene éxito y la recogida automática está habilitada
            if success and context.auto_collect_evidence:
                evidence_id = self._create_evidence(
                    requirement=requirement,
                    output=result.stdout,
                    command=method.command,
                    context=context,
                )
                if evidence_id:
                    evidence_ids.append(evidence_id)

            return VerificationResult(
                requirement_id=requirement.id,
                method=method,
                success=success,
                output=result.stdout,
                error=result.stderr if not success else "",
                evidence_ids=evidence_ids,
                execution_time_ms=int((datetime.now(timezone.utc) - start_time).total_seconds() * 1000),
                exit_code=result.returncode,
            )

        except subprocess.TimeoutExpired:
            return VerificationResult(
                requirement_id=requirement.id,
                method=method,
                success=False,
                output="",
                error=f"La verificación superó el tiempo límite de {method.timeout_seconds} s",
                execution_time_ms=int((datetime.now(timezone.utc) - start_time).total_seconds() * 1000),
            )
        except Exception as e:
            return VerificationResult(
                requirement_id=requirement.id,
                method=method,
                success=False,
                output="",
                error=f"Error de ejecución: {str(e)}",
                execution_time_ms=int((datetime.now(timezone.utc) - start_time).total_seconds() * 1000),
            )

    def _create_evidence(
        self,
        requirement: CatalogRequirement,
        output: str,
        command: List[str],
        context: EvaluationContext,
    ) -> Optional[str]:
        """Crea una evidencia automática a partir de la salida del comando."""
        evidence_id = generate_evidence_id()
        content = f"Comando: {' '.join(command)}\n\nSalida:\n{output}"
        content_hash = hashlib.sha256(content.encode()).hexdigest()

        evidence = Evidence(
            id=evidence_id,
            finding_id="",  # Se enlazará cuando se cree el hallazgo
            requirement_id=requirement.id,
            tipo="AUTOMATICA",
            descripcion=f"Resultado de verificación automática para {requirement.article}",
            contenido_hash=content_hash,
            contenido_ref=f"cmd:{' '.join(command)}",
            ejecutado_por=" ".join(command),
            parametros={"command": command},
            salida=output,
            estado=EvidenceState.COLLECTED,
        )
        context.evidences.append(evidence)
        return evidence_id


class ManualVerificationExecutor(VerificationExecutor):
    """Gestiona el flujo de verificación manual (crea tareas y evidencias pendientes)."""

    def can_execute(self, method: VerificationMethod) -> bool:
        return method.method_type in (
            VerificationMethodType.MANUAL,
            VerificationMethodType.DOCUMENT_REVIEW,
            VerificationMethodType.EXPERT_REVIEW,
        )

    def execute(
        self,
        requirement: CatalogRequirement,
        method: VerificationMethod,
        context: EvaluationContext,
    ) -> VerificationResult:
        # Para las verificaciones manuales se crea una tarea o evidencia pendiente
        # La verificación real ocurre después, cuando una persona aporta la evidencia

        # Crea una tarea para la verificación manual
        task_id = generate_task_id()
        task = RoadmapTask(
            id=task_id,
            finding_id="",  # Se enlazará cuando exista el hallazgo
            requirement_id=requirement.id,
            titulo=f"Verificación manual: {requirement.article}",
            descripcion=f"Verificación manual requerida para {requirement.operative_paraphrase}\n\nCriterios: {', '.join(method.review_criteria)}",
            criticidad_intrinseca=requirement.criticality,
            estado=TaskState.PENDING,
            criterios_aceptacion=method.review_criteria,
            archivos_afectados=method.config_paths,
            evidencias_requeridas=method.required_evidence_types,
            vencimiento=None,
        )
        context.tasks.append(task)

        return VerificationResult(
            requirement_id=requirement.id,
            method=method,
            success=False,  # Aún sin verificar
            output=f"Verificación manual pendiente. Tarea creada: {task_id}",
            evidence_ids=[],
            execution_time_ms=0,
        )


class CodeAnalysisExecutor(VerificationExecutor):
    """Ejecuta verificaciones de análisis estático de código."""

    def can_execute(self, method: VerificationMethod) -> bool:
        return method.method_type == VerificationMethodType.CODE_ANALYSIS

    def execute(
        self,
        requirement: CatalogRequirement,
        method: VerificationMethod,
        context: EvaluationContext,
    ) -> VerificationResult:
        # Punto de integración para el análisis estático
        # Podría integrarse con bandit, semgrep, sonar, etc.
        return VerificationResult(
            requirement_id=requirement.id,
            method=method,
            success=False,
            output="",
            error="Ejecutor de análisis de código sin implementar por completo",
            execution_time_ms=0,
        )


class ConfigCheckExecutor(VerificationExecutor):
    """Ejecuta verificaciones de validación de configuración."""

    def can_execute(self, method: VerificationMethod) -> bool:
        return method.method_type == VerificationMethodType.CONFIG_CHECK

    def execute(
        self,
        requirement: CatalogRequirement,
        method: VerificationMethod,
        context: EvaluationContext,
    ) -> VerificationResult:
        # Punto de integración para la validación de configuración
        return VerificationResult(
            requirement_id=requirement.id,
            method=method,
            success=False,
            output="",
            error="Ejecutor de comprobación de configuración sin implementar por completo",
            execution_time_ms=0,
        )


class TestExecutionExecutor(VerificationExecutor):
    """Ejecuta verificaciones mediante baterías de pruebas."""

    def can_execute(self, method: VerificationMethod) -> bool:
        return method.method_type == VerificationMethodType.TEST_EXECUTION

    def execute(
        self,
        requirement: CatalogRequirement,
        method: VerificationMethod,
        context: EvaluationContext,
    ) -> VerificationResult:
        if not method.test_command:
            return VerificationResult(
                requirement_id=requirement.id,
                method=method,
                success=False,
                output="",
                error="No se ha especificado un comando de pruebas",
                execution_time_ms=0,
            )

        start_time = datetime.now(timezone.utc)
        try:
            result = subprocess.run(
                method.test_command,
                cwd=context.project_root,
                capture_output=True,
                text=True,
                timeout=method.timeout_seconds,
            )

            success = result.returncode == 0

            return VerificationResult(
                requirement_id=requirement.id,
                method=method,
                success=success,
                output=result.stdout,
                error=result.stderr if not success else "",
                execution_time_ms=int((datetime.now(timezone.utc) - start_time).total_seconds() * 1000),
                exit_code=result.returncode,
            )

        except Exception as e:
            return VerificationResult(
                requirement_id=requirement.id,
                method=method,
                success=False,
                output="",
                error=f"Error en la ejecución de pruebas: {str(e)}",
                execution_time_ms=int((datetime.now(timezone.utc) - start_time).total_seconds() * 1000),
            )


class EvaluationEngine:
    """Motor principal de evaluación del cumplimiento."""

    def __init__(
        self,
        catalog_service: CatalogService,
        applicability_engine: ApplicabilityEngine,
        project_root: Path,
    ):
        self.catalog_service = catalog_service
        self.applicability_engine = applicability_engine
        self.project_root = project_root

        # Registra los ejecutores
        self.executors: List[VerificationExecutor] = [
            AutomatedVerificationExecutor(),
            ManualVerificationExecutor(),
            CodeAnalysisExecutor(),
            ConfigCheckExecutor(),
            TestExecutionExecutor(),
        ]

    def assess_project(
        self,
        project: Project,
        catalog_id: str,
        catalog_version: str,
        force_reassess: bool = False,
    ) -> Assessment:
        """Ejecuta la evaluación de cumplimiento completa de un proyecto."""

        # Crea la evaluación
        assessment = Assessment(
            id=generate_assessment_id(),
            project_id=project.id,
            catalogo_id=catalog_id,
            version_catalogo=catalog_version,
            perfil_aplicado=project.perfil,
            evaluado_por="agent",
        )

        # Obtiene los requisitos aplicables
        applicable_requirements = self._get_applicable_requirements(
            project.perfil, catalog_id, catalog_version
        )

        assessment.total_controles = len(applicable_requirements)

        # Crea el contexto de evaluación
        profile_catalog = self._to_catalog_profile(project.perfil)
        context = EvaluationContext(
            project=project,
            profile=project.perfil,
            catalog_service=self.catalog_service,
            project_root=self.project_root,
            current_assessment=assessment,
        )

        # Evalúa cada requisito
        for req in applicable_requirements:
            self._evaluate_requirement(req, context)

        # Finaliza la evaluación
        self._finalize_assessment(assessment, context)

        return assessment

    def _get_applicable_requirements(
        self,
        profile: ProjectProfile,
        catalog_id: str,
        catalog_version: str,
    ) -> List[CatalogRequirement]:
        """Obtiene los requisitos aplicables al perfil de este proyecto."""
        catalog_profile = self._to_catalog_profile(profile)
        return self.applicability_engine.get_applicable_requirements(
            catalog_profile,
            instrument_filter=None,
        )

    def _to_catalog_profile(self, profile: ProjectProfile) -> CatalogProjectProfile:
        """Convierte el perfil de dominio en perfil de catálogo."""
        return CatalogProjectProfile(
            pais_operacion=profile.pais_operacion,
            pais_establecimiento=profile.pais_establecimiento,
            sector=profile.sector,
            naturaleza_publica=profile.naturaleza_publica,
            tamano_entidad=profile.tamano_entidad,
            finalidad=profile.finalidad,
            usuarios_previstos=profile.usuarios_previstos,
            categorias_datos=profile.categorias_datos,
            tiene_menores_vulnerables=profile.tiene_menores_vulnerables,
            usa_ia=profile.usa_ia,
            finalidad_ia=profile.finalidad_ia,
            rol_ia=profile.rol_ia,
            rol_cadena_suministro=profile.rol_cadena_suministro,
            comercializa_producto=profile.comercializa_producto,
            producto_digital=profile.producto_digital,
            infraestructuras_criticas=profile.infraestructuras_criticas,
            sector_regulado=profile.sector_regulado,
            requisitos_contractuales=profile.requisitos_contractuales,
            licencias_requeridas=profile.licencias_requeridas,
            certificaciones_solicitadas=profile.certificaciones_solicitadas,
        )

    def _evaluate_requirement(
        self,
        requirement: CatalogRequirement,
        context: EvaluationContext,
    ) -> Tuple[ComplianceState, List[str], Optional[Finding]]:
        """Evalúa un requisito individual y devuelve estado, identificadores de evidencias y el hallazgo si no cumple.

        Fase 3.2: Valida completitud de evidencias según criticidad.
        """

        # Obtiene el método de verificación de este requisito
        method = self._get_verification_method(requirement)

        if method.method_type == VerificationMethodType.NOT_SUPPORTED:
            # No hay verificador disponible
            finding = self._create_finding(
                requirement=requirement,
                context=context,
                compliance_state=ComplianceState.NO_VERIFICABLE,
                description=f"No hay verificador disponible para {requirement.article}",
            )
            context.findings.append(finding)
            return ComplianceState.NO_VERIFICABLE, [], finding

        # Busca el ejecutor adecuado
        executor = self._find_executor(method)
        if not executor:
            finding = self._create_finding(
                requirement=requirement,
                context=context,
                compliance_state=ComplianceState.NO_VERIFICABLE,
                description=f"No hay ejecutor para método {method.method_type.value}",
            )
            context.findings.append(finding)
            return ComplianceState.NO_VERIFICABLE, [], finding

        # Ejecuta la verificación
        result = executor.execute(requirement, method, context)
        context.verification_results.append(result)

        # Fase 3.2: Validar completitud de evidencias según criticidad
        criticidad = getattr(requirement, 'criticality', 'MEDIA') or 'MEDIA'
        evidence_types = [e.value if hasattr(e, 'value') else e for e in result.evidence_types] if result.evidence_types else []

        # Obtener tipos de evidencia de los evidence_ids (simplificado: asumimos AUTOMATICA para automáticas)
        if result.evidence_ids and not evidence_types:
            evidence_types = ["AUTOMATICA"] * len(result.evidence_ids)

        # Validar completitud de evidencias
        is_complete, missing_types = validate_evidence_completeness(criticidad, evidence_types)
        min_count = get_minimum_evidence_count(criticidad)

        # Verificar cantidad mínima
        evidence_count = len(result.evidence_ids) if result.evidence_ids else 0
        if evidence_count < min_count:
            missing_types.append(f"min_count:{min_count}")

        # Determina el estado de cumplimiento a partir del resultado
        if result.success:
            compliance_state = ComplianceState.CONFORME
            finding = None

            # Fase 3.2: Si la verificación fue exitosa pero faltan evidencias requeridas,
            # marcar como PENDIENTE y crear hallazgo
            if missing_types:
                compliance_state = ComplianceState.PENDIENTE
                missing_desc = ", ".join(missing_types)
                finding = self._create_finding(
                    requirement=requirement,
                    context=context,
                    compliance_state=ComplianceState.PENDIENTE,
                    description=f"Verificación exitosa pero faltan evidencias requeridas para criticidad {criticidad}: {missing_desc}",
                )
                context.findings.append(finding)
                return ComplianceState.PENDIENTE, result.evidence_ids, finding
        else:
            # Comprueba si el requisito permite sustitución manual
            if requirement.requires_human_review or method.requires_human:
                compliance_state = ComplianceState.PENDIENTE
            else:
                compliance_state = ComplianceState.NO_CONFORME

            finding = self._create_finding(
                requirement=requirement,
                context=context,
                compliance_state=compliance_state,
                description=result.error or f"Verificación fallida: {result.output}",
            )
            context.findings.append(finding)

        return compliance_state, result.evidence_ids, finding

    def _get_verification_method(self, requirement: CatalogRequirement) -> VerificationMethod:
        """Obtiene el método de verificación de un requisito."""
        # Vendría del catálogo o se configuraría por requisito
        if requirement.verificador_automatico:
            return VerificationMethod(
                method_type=VerificationMethodType.AUTOMATED,
                command=requirement.verificador_automatico.split() if isinstance(requirement.verificador_automatico, str) else requirement.verificador_automatico,
                description=f"Verificador automático para {requirement.article}",
            )
        elif requirement.requires_human_review:
            return VerificationMethod(
                method_type=VerificationMethodType.MANUAL,
                review_criteria=["Revisar cumplimiento de " + requirement.article],
                required_evidence_types=["DOCUMENTAL"],
                requires_human=True,
            )
        elif requirement.requires_specialist:
            return VerificationMethod(
                method_type=VerificationMethodType.EXPERT_REVIEW,
                review_criteria=["Revisión por especialista en " + requirement.article],
                required_evidence_types=["PERICIAL"],
                requires_human=True,
            )
        else:
            return VerificationMethod(
                method_type=VerificationMethodType.NOT_SUPPORTED,
                description="Sin método de verificación definido",
            )

    def _find_executor(self, method: VerificationMethod) -> Optional[VerificationExecutor]:
        for executor in self.executors:
            if executor.can_execute(method):
                return executor
        return None

    def _create_finding(
        self,
        requirement: CatalogRequirement,
        context: EvaluationContext,
        compliance_state: ComplianceState,
        description: str,
    ) -> Finding:
        finding = Finding(
            id=generate_finding_id(),
            requirement_id=requirement.id,
            assessment_id=context.current_assessment.id if context.current_assessment else "",
            compliance_state=compliance_state,
            criticidad_intrinseca=requirement.criticality,
            description=description,
            detectado_por="agent",
        )
        return finding

    def _finalize_assessment(self, assessment: Assessment, context: EvaluationContext) -> None:
        """Finaliza la evaluación con los hallazgos recogidos."""
        # Cuenta los estados
        for finding in context.findings:
            if finding.compliance_state == ComplianceState.CONFORME:
                assessment.conformes += 1
            elif finding.compliance_state == ComplianceState.NO_CONFORME:
                assessment.no_conformes += 1
            elif finding.compliance_state == ComplianceState.PENDIENTE:
                assessment.pendientes += 1
            elif finding.compliance_state == ComplianceState.NO_APLICA:
                assessment.no_aplica += 1
            elif finding.compliance_state == ComplianceState.NO_VERIFICABLE:
                assessment.no_verificable += 1
            elif finding.compliance_state == ComplianceState.EXCEPCION_ACEPTADA:
                assessment.excepciones += 1

        # Determina el estado global
        if assessment.no_conformes > 0:
            assessment.estado_global = ComplianceState.NO_CONFORME
        elif assessment.no_verificable > 0:
            assessment.estado_global = ComplianceState.NO_VERIFICABLE
        elif assessment.pendientes > 0:
            assessment.estado_global = ComplianceState.PENDIENTE
        else:
            assessment.estado_global = ComplianceState.CONFORME

        assessment.completada_en = datetime.now(timezone.utc).isoformat()

    def generate_roadmap(self, assessment: Assessment, context: EvaluationContext) -> List[RoadmapTask]:
        """Genera el roadmap de remediación a partir de los hallazgos."""
        tasks = []

        for finding in context.findings:
            if finding.compliance_state in (ComplianceState.NO_CONFORME, ComplianceState.PENDIENTE):
                # Crea la tarea de remediación
                task = RoadmapTask(
                    id=generate_task_id(),
                    finding_id=finding.id,
                    requirement_id=finding.requirement_id,
                    titulo=f"Remediar: {finding.description[:80]}",
                    descripcion=f"Resolver hallazgo {finding.id}: {finding.description}",
                    criticidad_intrinseca=finding.criticidad_intrinseca,
                    estado=TaskState.PENDING,
                    criterios_aceptacion=[
                        f"Verificar cumplimiento de requisito {finding.requirement_id}",
                        "Evidencia de remediación validada",
                    ],
                    evidencias_requeridas=[],
                )
                tasks.append(task)
                context.tasks.append(task)

        return tasks
