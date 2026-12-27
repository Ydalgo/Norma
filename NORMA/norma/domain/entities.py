# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Entidades de dominio principales para la plataforma de cumplimiento NORMA."""

from __future__ import annotations
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone, timedelta
from typing import Optional
from enum import Enum
import uuid

from ..dependencias import PROJECT_VERSION_DEFECTO
from .identifiers import (
    generate_id,
    generate_requirement_id,
    generate_finding_id,
    generate_decision_id,
    generate_task_id,
    generate_evidence_id,
    generate_project_id,
    generate_assessment_id,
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
from .states import (
    ComplianceState,
    RequirementState,
    FindingState,
    DecisionState,
    TaskState,
    EvidenceState,
    validate_transition,
    TransitionError,
)


class CriticalityLevel(str, Enum):
    """Niveles de criticidad para requisitos y hallazgos."""
    CRITICA = "CRITICA"
    ALTA = "ALTA"
    MEDIA = "MEDIA"
    BAJA = "BAJA"


# =============================================================================
# HELPERS
# =============================================================================

def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _validate_not_empty(value: str, field_name: str) -> None:
    if not value or not value.strip():
        raise ValueError(f"{field_name} no puede estar vacío")


# =============================================================================
# PROJECT & PROFILE
# =============================================================================

@dataclass(frozen=True)
class ProjectProfile:
    """Perfil de aplicabilidad del proyecto (norma 2.3)."""
    pais_operacion: list[str] = field(default_factory=list)
    pais_establecimiento: list[str] = field(default_factory=list)
    sector: Optional[str] = None
    naturaleza_publica: bool = False
    tamano_entidad: Optional[str] = None
    finalidad: Optional[str] = None
    usuarios_previstos: list[str] = field(default_factory=list)
    categorias_datos: list[str] = field(default_factory=list)
    tiene_menores_vulnerables: bool = False
    usa_ia: bool = False
    finalidad_ia: Optional[str] = None
    rol_cadena_suministro: Optional[str] = None
    comercializa_producto: bool = False
    infraestructuras_criticas: bool = False
    requisitos_contractuales: list[str] = field(default_factory=list)
    licencias_requeridas: list[str] = field(default_factory=list)
    certificaciones_solicitadas: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "pais_operacion": self.pais_operacion,
            "pais_establecimiento": self.pais_establecimiento,
            "sector": self.sector,
            "naturaleza_publica": self.naturaleza_publica,
            "tamano_entidad": self.tamano_entidad,
            "finalidad": self.finalidad,
            "usuarios_previstos": self.usuarios_previstos,
            "categorias_datos": self.categorias_datos,
            "tiene_menores_vulnerables": self.tiene_menores_vulnerables,
            "usa_ia": self.usa_ia,
            "finalidad_ia": self.finalidad_ia,
            "rol_cadena_suministro": self.rol_cadena_suministro,
            "comercializa_producto": self.comercializa_producto,
            "infraestructuras_criticas": self.infraestructuras_criticas,
            "requisitos_contractuales": self.requisitos_contractuales,
            "licencias_requeridas": self.licencias_requeridas,
            "certificaciones_solicitadas": self.certificaciones_solicitadas,
        }


@dataclass
class Project:
    """Proyecto gestionado por NORMA (ámbito C: Project Knowledge)."""
    id: str = field(default_factory=generate_project_id)
    nombre: str = ""
    descripcion: str = ""
    version: str = PROJECT_VERSION_DEFECTO      # Versión del proyecto (SemVer)
    perfil: ProjectProfile = field(default_factory=ProjectProfile)
    creado_en: str = field(default_factory=_now_iso)
    actualizado_en: str = field(default_factory=_now_iso)
    version_esquema: int = 1
    configuracion_local: dict = field(default_factory=dict)

    def __post_init__(self):
        _validate_not_empty(self.nombre, "nombre")
        if not is_valid_id(self.id, ID_PREFIX_PROJECT):
            raise ValueError(f"ID de proyecto inválido: {self.id}")

    def touch(self) -> Project:
        return replace(self, actualizado_en=_now_iso())

    def bump_version(self, tipo: str = "patch") -> Project:
        """Incrementa versión SemVer (major/minor/patch)."""
        parts = self.version.split(".")
        if len(parts) != 3:
            return self
        major, minor, patch = map(int, parts)
        if tipo == "major":
            major += 1
            minor = 0
            patch = 0
        elif tipo == "minor":
            minor += 1
            patch = 0
        elif tipo == "patch":
            patch += 1
        return replace(self, version=f"{major}.{minor}.{patch}", actualizado_en=_now_iso())


# =============================================================================
# RUN (memoria de ejecuciones - ámbito C)
# =============================================================================

@dataclass
class Run:
    """Registro de ejecución (memoria de runs por proyecto)."""
    id: str = field(default_factory=lambda: f"RUN-{uuid.uuid4().hex[:12]}")
    project_id: str = ""
    run_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    branch: Optional[str] = None
    tipo: str = ""
    estado: str = ""
    resumen: dict = field(default_factory=dict)
    exit_code: int = 0
    bytes_output: int = 0
    tokens_est: int = 0
    extra_json: str = ""
    timestamp: str = field(default_factory=_now_iso)

    def __post_init__(self):
        if not self.project_id:
            raise ValueError("project_id es requerido para Run")
        if not self.tipo:
            raise ValueError("tipo es requerido para Run")


# =============================================================================
# REQUIREMENT (catálogo regulatorio - ámbito A)
# =============================================================================

@dataclass
class Requirement:
    """Requisito/obligación atómica del catálogo regulatorio (norma 2.4, arquitectura 1.7).

    Separado de hallazgos, decisiones y tareas. Existe independientemente de evaluaciones.
    """
    id: str = field(default_factory=generate_requirement_id)
    # Identificación normativa
    instrumento_id: str = ""           # ID del instrumento en catálogo
    version_instrumento: str = ""
    articulo: str = ""
    anexo: Optional[str] = None
    apartado: Optional[str] = None
    # Contenido
    texto_oficial: str = ""
    idioma: str = "es"
    parafrasis_operativa: str = ""
    # Sujeto y aplicabilidad
    sujeto_obligado: str = ""
    rol_sujeto: str = ""
    condicion_aplicabilidad: str = ""
    # Fechas
    fecha_entrada_vigor: str = ""
    fecha_aplicacion: str = ""
    transicion_exencion: Optional[str] = None
    # Clasificación
    criticidad: str = "MEDIA"          # CRITICA, ALTA, MEDIA, BAJA
    consecuencias_conocidas: str = ""
    # Evidencia y verificación
    evidencia_requerida: str = ""
    controles_asociados: list[str] = field(default_factory=list)
    verificador_automatico: Optional[str] = None
    requiere_revision_humana: bool = False
    requiere_asesoramiento_especializado: bool = False
    # Estado en NORMA
    estado_implementacion: str = "SOPORTADO"  # SOPORTADO, PARCIAL, NO_SOPORTADO, PENDIENTE_ANALISIS
    estado: RequirementState = RequirementState.ACTIVE
    # Metadatos
    fuente_oficial_url: str = ""
    hash_documento: str = ""
    fecha_consulta: str = ""
    nivel_autoridad: str = ""
    estado_verificacion_fuente: str = ""
    licencia_reproduccion: str = ""
    ultima_revision: str = field(default_factory=_now_iso)
    responsable_validacion: str = ""

    def __post_init__(self):
        _validate_not_empty(self.id, "id")
        _validate_not_empty(self.instrumento_id, "instrumento_id")
        _validate_not_empty(self.articulo, "articulo")
        _validate_not_empty(self.sujeto_obligado, "sujeto_obligado")
        if not is_valid_id(self.id, ID_PREFIX_REQUIREMENT):
            raise ValueError(f"ID de requisito inválido: {self.id}")

    def change_state(self, new_state: RequirementState, actor: str, reason: str) -> Requirement:
        """Cambia estado con validación y registro de transición."""
        validate_transition(self.estado, new_state)
        return replace(
            self,
            estado=new_state,
            ultima_revision=_now_iso(),
            responsable_validacion=actor,
        )


# =============================================================================
# FINDING (hallazgo - arquitectura 1.7, 1.9)
# =============================================================================

@dataclass
class Finding:
    """Hallazgo: incumplimiento concreto detectado en una evaluación.

    Diferente de requisito (que es la obligación), decisión (humana) y tarea (planificada).
    Relación típica: Requirement -> Finding -> Decision -> RoadmapTask
    """
    id: str = field(default_factory=generate_finding_id)
    requirement_id: str = ""
    assessment_id: str = ""
    # Clasificación
    compliance_state: ComplianceState = ComplianceState.PENDIENTE
    criticidad_intrinseca: str = "MEDIA"  # CRITICA, ALTA, MEDIA, BAJA
    # Detalle
    descripcion: str = ""
    evidencia_ids: list[str] = field(default_factory=list)
    # Estado del hallazgo
    estado: FindingState = FindingState.OPEN
    # Fechas
    detectado_en: str = field(default_factory=_now_iso)
    resuelto_en: Optional[str] = None
    # Trazabilidad
    detectado_por: str = "agent"  # "agent" | "human" | "system"
    decision_id: Optional[str] = None

    def __post_init__(self):
        _validate_not_empty(self.id, "id")
        _validate_not_empty(self.requirement_id, "requirement_id")
        _validate_not_empty(self.assessment_id, "assessment_id")
        _validate_not_empty(self.descripcion, "descripcion")
        if not is_valid_id(self.id, ID_PREFIX_FINDING):
            raise ValueError(f"ID de hallazgo inválido: {self.id}")

    def change_compliance_state(
        self,
        new_state: ComplianceState,
        actor: str,
        reason: str,
        evidence_id: Optional[str] = None
    ) -> Finding:
        """Cambia estado de cumplimiento con validación."""
        validate_transition(self.compliance_state, new_state)
        updates = {
            "compliance_state": new_state,
            "estado": self._derive_finding_state(new_state),
        }
        if evidence_id:
            updates["evidencia_ids"] = self.evidencia_ids + [evidence_id]
        if new_state in (ComplianceState.CONFORME, ComplianceState.EXCEPCION_ACEPTADA):
            updates["resuelto_en"] = _now_iso()
            updates["estado"] = FindingState.RESOLVED if new_state == ComplianceState.CONFORME else FindingState.ACCEPTED_RISK
        return replace(self, **updates)

    def _derive_finding_state(self, compliance: ComplianceState) -> FindingState:
        mapping = {
            ComplianceState.CONFORME: FindingState.RESOLVED,
            ComplianceState.NO_CONFORME: FindingState.OPEN,
            ComplianceState.PENDIENTE: FindingState.OPEN,
            ComplianceState.NO_APLICA: FindingState.RESOLVED,
            ComplianceState.NO_VERIFICABLE: FindingState.OPEN,
            ComplianceState.EXCEPCION_ACEPTADA: FindingState.ACCEPTED_RISK,
        }
        return mapping.get(compliance, FindingState.OPEN)

    def link_decision(self, decision_id: str) -> Finding:
        return replace(self, decision_id=decision_id)


# =============================================================================
# DECISION (decisión humana - arquitectura 1.7, 1.9)
# =============================================================================

@dataclass
class Decision:
    """Decisión humana documentada sobre riesgo/tratamiento.

    El agente puede PROPONER, pero NO APROBAR. Solo humano aprueba.
    No equivale a conformidad (arquitectura 1.8, 2.10).
    """
    id: str = field(default_factory=generate_decision_id)
    finding_id: str = ""
    requirement_id: str = ""
    # Tipo de decisión
    tipo: str = "TRATAMIENTO"  # TRATAMIENTO, EXCEPCION, ACEPTACION_RIESGO, NO_ACCION
    # Contenido
    descripcion: str = ""
    justificacion: str = ""
    # Estado
    estado: DecisionState = DecisionState.PROPOSED
    # Actor
    propuesto_por: str = "agent"  # "agent" | "human"
    aprobado_por: Optional[str] = None  # ID humano que aprueba
    # Fechas
    propuesto_en: str = field(default_factory=_now_iso)
    aprobado_en: Optional[str] = None
    vencimiento: Optional[str] = None  # Fecha reevaluación obligatoria
    # Trazabilidad
    decision_superceded_id: Optional[str] = None

    def __post_init__(self):
        _validate_not_empty(self.id, "id")
        _validate_not_empty(self.finding_id, "finding_id")
        _validate_not_empty(self.requirement_id, "requirement_id")
        _validate_not_empty(self.descripcion, "descripcion")
        _validate_not_empty(self.justificacion, "justificacion")
        if not is_valid_id(self.id, ID_PREFIX_DECISION):
            raise ValueError(f"ID de decisión inválido: {self.id}")

    def approve(self, human_actor: str) -> Decision:
        """Aprueba la decisión (solo humano)."""
        if self.estado != DecisionState.PROPOSED:
            raise TransitionError(f"Solo se pueden aprobar decisiones PROPOSED, actual: {self.estado.value}")
        return replace(
            self,
            estado=DecisionState.APPROVED,
            aprobado_por=human_actor,
            aprobado_en=_now_iso(),
        )

    def reject(self, human_actor: str, reason: str) -> Decision:
        return replace(
            self,
            estado=DecisionState.REJECTED,
            aprobado_por=human_actor,
            aprobado_en=_now_iso(),
            justificacion=f"{self.justificacion}\n[RECHAZADA] {reason}",
        )

    def expire(self) -> Decision:
        return replace(self, estado=DecisionState.EXPIRED)

    def supersede(self, new_decision_id: str) -> Decision:
        return replace(self, estado=DecisionState.SUPERSEDED, decision_superceded_id=new_decision_id)


# =============================================================================
# EXCEPTION (excepción controlada - arquitectura 1.8, 2.10)
# =============================================================================

@dataclass
class Exception_:
    """Excepción aceptada (≠ conformidad). Arquitectura 1.8: EXCEPCION_ACEPTADA no equivale a CONFORME."""
    id: str = field(default_factory=lambda: generate_id(ID_PREFIX_EXCEPTION))
    requirement_id: str = ""
    finding_id: str = ""
    decision_id: str = ""
    # Alcance
    alcance: str = ""  # Descripción del alcance de la excepción
    # Condiciones
    condicion_revision: str = ""  # Cuándo debe revisarse
    fecha_vencimiento: Optional[str] = None
    # Estado
    activa: bool = True
    # Metadatos
    creada_en: str = field(default_factory=_now_iso)
    creada_por: str = ""

    def __post_init__(self):
        _validate_not_empty(self.id, "id")
        _validate_not_empty(self.requirement_id, "requirement_id")
        _validate_not_empty(self.decision_id, "decision_id")
        _validate_not_empty(self.alcance, "alcance")
        _validate_not_empty(self.condicion_revision, "condicion_revision")
        if not is_valid_id(self.id, ID_PREFIX_EXCEPTION):
            raise ValueError(f"ID de excepción inválido: {self.id}")

    def revoke(self, reason: str) -> Exception_:
        return replace(self, activa=False, condicion_revision=f"{self.condicion_revision}\n[REVOCADA] {reason}")


# =============================================================================
# ROADMAP TASK (tarea de actuación - arquitectura 1.10, 1.9)
# =============================================================================

@dataclass
class RoadmapTask:
    """Tarea de roadmap: actuación planificada para resolver/mitigar.

    Prioridad efectiva ≠ criticidad intrínseca (arquitectura 1.9).
    """
    id: str = field(default_factory=generate_task_id)
    finding_id: str = ""
    requirement_id: str = ""
    decision_id: Optional[str] = None
    # Fases y releases (Fase 4.1 - automatización roadmap/CHANGELOG)
    phase_id: Optional[str] = None
    milestone_id: Optional[str] = None
    release_version: Optional[str] = None
    # Contenido
    titulo: str = ""
    descripcion: str = ""
    # Prioridad y criticidad
    criticidad_intrinseca: str = "MEDIA"   # Del requisito/hallazgo (catálogo/política)
    prioridad_efectiva: int = 0            # Calculada: impacto, vencimiento, bloqueos, dependencias
    prioridad_explicacion: str = ""        # Explicación de la prioridad efectiva (arquitectura 1.9)
    # Dependencias
    depende_de: list[str] = field(default_factory=list)  # IDs de tareas que deben completarse antes
    bloquea: list[str] = field(default_factory=list)     # IDs de tareas que esta bloquea
    # Aceptación
    criterios_aceptacion: list[str] = field(default_factory=list)
    comandos_verificacion: list[str] = field(default_factory=list)
    archivos_afectados: list[str] = field(default_factory=list)
    evidencias_requeridas: list[str] = field(default_factory=list)
    # Estado
    estado: TaskState = TaskState.PENDING
    asignado_a: Optional[str] = None
    # Fechas
    creado_en: str = field(default_factory=_now_iso)
    iniciado_en: Optional[str] = None
    completado_en: Optional[str] = None
    vencimiento: Optional[str] = None

    def __post_init__(self):
        _validate_not_empty(self.id, "id")
        _validate_not_empty(self.requirement_id, "requirement_id")
        _validate_not_empty(self.titulo, "titulo")
        if not is_valid_id(self.id, ID_PREFIX_TASK):
            raise ValueError(f"ID de tarea inválido: {self.id}")

    def start(self, actor: str) -> RoadmapTask:
        if self.estado != TaskState.PENDING:
            raise TransitionError(f"Solo se puede iniciar desde PENDING, actual: {self.estado.value}")
        return replace(self, estado=TaskState.IN_PROGRESS, iniciado_en=_now_iso(), asignado_a=actor)

    def block(self, reason: str) -> RoadmapTask:
        if self.estado not in (TaskState.PENDING, TaskState.IN_PROGRESS):
            raise TransitionError(f"No se puede bloquear desde {self.estado.value}")
        return replace(self, estado=TaskState.BLOCKED, descripcion=f"{self.descripcion}\n[BLOQUEADA] {reason}")

    def unblock(self) -> RoadmapTask:
        if self.estado != TaskState.BLOCKED:
            raise TransitionError(f"Solo se puede desbloquear desde BLOCKED, actual: {self.estado.value}")
        return replace(self, estado=TaskState.PENDING)

    def complete(self, evidence_ids: list[str]) -> RoadmapTask:
        if self.estado != TaskState.IN_PROGRESS:
            raise TransitionError(f"Solo se puede completar desde IN_PROGRESS, actual: {self.estado.value}")
        return replace(
            self,
            estado=TaskState.COMPLETED,
            completado_en=_now_iso(),
            evidencias_requeridas=evidence_ids,
        )

    def cancel(self, reason: str) -> RoadmapTask:
        return replace(self, estado=TaskState.CANCELLED, descripcion=f"{self.descripcion}\n[CANCELADA] {reason}")

    def add_dependency(self, task_id: str) -> RoadmapTask:
        if task_id == self.id:
            raise ValueError("Una tarea no puede depender de sí misma")
        if task_id in self.depende_de:
            return self
        return replace(self, depende_de=self.depende_de + [task_id])

    def remove_dependency(self, task_id: str) -> RoadmapTask:
        return replace(self, depende_de=[d for d in self.depende_de if d != task_id])


# =============================================================================
# EVIDENCE (evidencia - arquitectura 1.5, 1.8)
# =============================================================================

@dataclass
class Evidence:
    """Evidencia con hash y contexto de ejecución (arquitectura 1.5, 2.5).

    Referencia estable a la fuente. Resúmenes y embeddings NO reemplazan a la fuente.
    """
    id: str = field(default_factory=generate_evidence_id)
    finding_id: str = ""
    requirement_id: str = ""
    task_id: Optional[str] = None
    # Tipo y contenido
    tipo: str = "DOCUMENTAL"  # DOCUMENTAL, TECNICA, TESTIGO, PERICIAL, AUTOMATICA
    descripcion: str = ""
    contenido_hash: str = ""       # SHA-256 del contenido
    contenido_ref: str = ""        # Ruta, URL, o referencia al contenido completo
    # Contexto de ejecución
    ejecutado_por: str = ""        # Comando, script, herramienta, persona
    parametros: dict = field(default_factory=dict)
    entorno: dict = field(default_factory=dict)
    salida: str = ""               # Salida del comando/prueba
    # Validación
    estado: EvidenceState = EvidenceState.COLLECTED
    validado_por: Optional[str] = None
    validado_en: Optional[str] = None
    # Fechas
    recopilada_en: str = field(default_factory=_now_iso)
    expira_en: Optional[str] = None

    def __post_init__(self):
        _validate_not_empty(self.id, "id")
        _validate_not_empty(self.requirement_id, "requirement_id")
        _validate_not_empty(self.contenido_hash, "contenido_hash")
        _validate_not_empty(self.contenido_ref, "contenido_ref")
        _validate_not_empty(self.ejecutado_por, "ejecutado_por")
        if not is_valid_id(self.id, ID_PREFIX_EVIDENCE):
            raise ValueError(f"ID de evidencia inválido: {self.id}")

    def validate(self, validator: str, hash_verified: bool) -> Evidence:
        if self.estado != EvidenceState.COLLECTED:
            raise TransitionError(f"Solo se puede validar desde COLLECTED, actual: {self.estado.value}")
        if not hash_verified:
            return replace(self, estado=EvidenceState.REJECTED)
        return replace(
            self,
            estado=EvidenceState.VALIDATED,
            validado_por=validator,
            validado_en=_now_iso(),
        )

    def expire(self) -> Evidence:
        return replace(self, estado=EvidenceState.EXPIRED)


# =============================================================================
# ASSESSMENT (evaluación - arquitectura 1.8)
# =============================================================================

@dataclass
class Assessment:
    """Evaluación de cumplimiento para un proyecto y catálogo/versión específicos."""
    id: str = field(default_factory=generate_assessment_id)
    project_id: str = ""
    catalogo_id: str = ""
    version_catalogo: str = ""
    perfil_aplicado: ProjectProfile = field(default_factory=ProjectProfile)
    # Estado agregado
    estado_global: ComplianceState = ComplianceState.PENDIENTE
    # Métricas
    total_controles: int = 0
    conformes: int = 0
    no_conformes: int = 0
    pendientes: int = 0
    no_aplica: int = 0
    no_verificable: int = 0
    excepciones: int = 0
    # Fechas
    iniciada_en: str = field(default_factory=_now_iso)
    completada_en: Optional[str] = None
    # Trazabilidad
    evaluado_por: str = "agent"
    revisado_por: Optional[str] = None

    def __post_init__(self):
        _validate_not_empty(self.id, "id")
        _validate_not_empty(self.project_id, "project_id")
        _validate_not_empty(self.catalogo_id, "catalogo_id")
        if not is_valid_id(self.id, ID_PREFIX_ASSESSMENT):
            raise ValueError(f"ID de evaluación inválido: {self.id}")

    def update_counts(self, items: list[AssessmentItem]) -> Assessment:
        """Recalcula contadores desde items."""
        counts = {
            "total_controles": len(items),
            "conformes": 0,
            "no_conformes": 0,
            "pendientes": 0,
            "no_aplica": 0,
            "no_verificable": 0,
            "excepciones": 0,
        }
        for item in items:
            if item.estado == ComplianceState.CONFORME:
                counts["conformes"] += 1
            elif item.estado == ComplianceState.NO_CONFORME:
                counts["no_conformes"] += 1
            elif item.estado == ComplianceState.PENDIENTE:
                counts["pendientes"] += 1
            elif item.estado == ComplianceState.NO_APLICA:
                counts["no_aplica"] += 1
            elif item.estado == ComplianceState.NO_VERIFICABLE:
                counts["no_verificable"] += 1
            elif item.estado == ComplianceState.EXCEPCION_ACEPTADA:
                counts["excepciones"] += 1

        # Estado global: si hay no_conformes críticos -> NO_CONFORME
        # Si hay no_verificable en críticos -> NO_VERIFICABLE
        # Si todos conformes/no_aplica -> CONFORME
        # Else PENDIENTE
        if counts["no_conformes"] > 0:
            estado_global = ComplianceState.NO_CONFORME
        elif counts["no_verificable"] > 0:
            estado_global = ComplianceState.NO_VERIFICABLE
        elif counts["pendientes"] > 0:
            estado_global = ComplianceState.PENDIENTE
        else:
            estado_global = ComplianceState.CONFORME

        return replace(self, **counts, estado_global=estado_global)

    def complete(self, reviewer: Optional[str] = None) -> Assessment:
        return replace(
            self,
            completada_en=_now_iso(),
            revisado_por=reviewer,
        )


@dataclass
class AssessmentItem:
    """Ítem individual de evaluación (requisito + estado + hallazgo opcional)."""
    requirement_id: str = ""
    estado: ComplianceState = ComplianceState.PENDIENTE
    finding_id: Optional[str] = None
    evidence_ids: list[str] = field(default_factory=list)
    notas: str = ""
    evaluado_en: str = field(default_factory=_now_iso)


# =============================================================================
# RISK ACCEPTANCE (aceptación de riesgo - arquitectura 2.10)
# =============================================================================

@dataclass
class RiskAcceptance:
    """Aceptación formal de riesgo (≠ conformidad). Arquitectura 2.10."""
    id: str = field(default_factory=lambda: generate_id("RISK"))
    finding_id: str = ""
    requirement_id: str = ""
    decision_id: str = ""
    # Descripción del riesgo
    risk_description: str = ""
    risk_impact: str = ""           # CRITICO, ALTO, MEDIO, BAJO
    risk_likelihood: str = ""       # ALTO, MEDIO, BAJO
    residual_risk: str = ""         # Descripción del riesgo residual
    # Mitigación
    mitigation_measures: list[str] = field(default_factory=list)
    # Aprobación
    accepted_by: str = ""
    accepted_at: str = field(default_factory=_now_iso)
    review_date: Optional[str] = None  # Próxima revisión
    active: bool = True

    def __post_init__(self):
        _validate_not_empty(self.id, "id")
        _validate_not_empty(self.finding_id, "finding_id")
        _validate_not_empty(self.requirement_id, "requirement_id")
        _validate_not_empty(self.decision_id, "decision_id")
        _validate_not_empty(self.risk_description, "risk_description")
        _validate_not_empty(self.risk_impact, "risk_impact")
        _validate_not_empty(self.risk_likelihood, "risk_likelihood")
        _validate_not_empty(self.residual_risk, "residual_risk")

    def review(self, reviewer: str, continue_acceptance: bool, notes: str) -> RiskAcceptance:
        """Revisión periódica de la aceptación de riesgo."""
        if not continue_acceptance:
            return replace(self, active=False)
        return replace(
            self,
            review_date=(datetime.now(timezone.utc) + timedelta(days=365)).isoformat(),
        )