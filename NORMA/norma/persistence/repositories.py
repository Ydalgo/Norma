# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Implementaciones SQLite de repositorios para las entidades de dominio de NORMA."""

from __future__ import annotations
import sqlite3
import json
import uuid
from typing import Optional, List, Dict, Any
from dataclasses import asdict
from datetime import datetime, timezone

from norma.dependencias import PROJECT_VERSION_DEFECTO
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
    Run,
)
from norma.domain.contracts import (
    RunRepository,
)
from norma.domain.identifiers import (
    generate_requirement_id,
    generate_finding_id,
    generate_decision_id,
    generate_task_id,
    generate_evidence_id,
    generate_project_id,
    generate_assessment_id,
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
)
from norma.domain.contracts import (
    RequirementRepository,
    FindingRepository,
    DecisionRepository,
    TaskRepository,
    EvidenceRepository,
    ProjectRepository,
    AssessmentRepository,
    PaginatedResult,
    NotFoundError,
    ConflictError,
    ValidationError,
)
from norma.domain.relationships import Relationship, RelationshipType


# =============================================================================
# FUNCIONES AUXILIARES
# =============================================================================

def _row_to_dict(row: sqlite3.Row) -> dict:
    """Convierte sqlite3.Row a diccionario."""
    return dict(row) if row else None


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _json_dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False)


def _json_loads(text: str) -> Any:
    if not text:
        return None
    return json.loads(text)


# =============================================================================
# REPOSITORIO BASE
# =============================================================================

class SQLiteBaseRepository:
    """Clase base para repositorios SQLite."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def _execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        return self.conn.execute(sql, params)

    def _fetchone(self, sql: str, params: tuple = ()) -> Optional[dict]:
        row = self.conn.execute(sql, params).fetchone()
        return _row_to_dict(row) if row else None

    def _fetchall(self, sql: str, params: tuple = ()) -> List[dict]:
        rows = self.conn.execute(sql, params).fetchall()
        return [_row_to_dict(r) for r in rows]

    def _paginate(self, base_sql: str, params: tuple, page: int, page_size: int) -> PaginatedResult:
        """Ejecuta una consulta paginada."""
        # Cuenta el total
        count_sql = f"SELECT COUNT(*) as total FROM ({base_sql})"
        total = self._fetchone(count_sql, params)["total"]

        # Aplica la paginación
        offset = (page - 1) * page_size
        paginated_sql = f"{base_sql} LIMIT ? OFFSET ?"
        items = self._fetchall(paginated_sql, params + (page_size, offset))

        return PaginatedResult(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            has_next=offset + page_size < total,
            has_prev=page > 1,
        )


# =============================================================================
# REQUIREMENT REPOSITORY (Global/Catalog)
# =============================================================================

class SQLiteRequirementRepository(SQLiteBaseRepository, RequirementRepository):
    """Implementación SQLite para requisitos (catálogo global)."""

    def get_by_id(self, requirement_id: str) -> Optional[Requirement]:
        row = self._fetchone(
            "SELECT * FROM catalog_requirements WHERE id = ?",
            (requirement_id,)
        )
        return self._row_to_requirement(row) if row else None

    def get_by_instrument(self, instrument_id: str, version: str) -> List[Requirement]:
        rows = self._fetchall(
            "SELECT * FROM catalog_requirements WHERE instrument_id = ? AND instrument_version = ?",
            (instrument_id, version)
        )
        return [self._row_to_requirement(r) for r in rows]

    def get_applicable(self, profile: ProjectProfile, jurisdiction: Optional[str] = None) -> List[Requirement]:
        # Aquí se haría un join con applicability_rules; simplificado por ahora
        sql = "SELECT * FROM catalog_requirements WHERE implementation_status != 'NOT_SUPPORTED'"
        if jurisdiction:
            sql += " AND instrument_id IN (SELECT id FROM catalog_instruments WHERE jurisdiction_id = ?)"
            rows = self._fetchall(sql, (jurisdiction,))
        else:
            rows = self._fetchall(sql)
        return [self._row_to_requirement(r) for r in rows]

    def search(self, query: str, filters: Optional[dict] = None, page: int = 1, page_size: int = 50) -> PaginatedResult:
        sql = "SELECT * FROM catalog_requirements WHERE 1=1"
        params = []

        if query:
            sql += " AND (operative_paraphrase LIKE ? OR official_text LIKE ? OR article LIKE ?)"
            like_q = f"%{query}%"
            params.extend([like_q, like_q, like_q])

        if filters:
            if filters.get("criticality"):
                sql += " AND criticality = ?"
                params.append(filters["criticality"])
            if filters.get("instrument_id"):
                sql += " AND instrument_id = ?"
                params.append(filters["instrument_id"])
            if filters.get("implementation_status"):
                sql += " AND implementation_status = ?"
                params.append(filters["implementation_status"])

        sql += " ORDER BY instrument_id, article"
        return self._paginate(sql, tuple(params), page, page_size)

    def save(self, requirement: Requirement) -> Requirement:
        now = _now_iso()
        if not requirement.id:
            requirement.id = generate_requirement_id()

        # Comprueba si existe
        existing = self.get_by_id(requirement.id)
        if existing:
            # Actualiza
            self._execute("""
                UPDATE catalog_requirements SET
                    instrument_id = ?, instrument_version = ?, article = ?, annex = ?, section = ?,
                    official_text = ?, operative_paraphrase = ?, obligated_subject = ?, subject_role = ?,
                    applicability_condition = ?, criticality = ?, known_consequences = ?,
                    required_evidence = ?, associated_controls = ?, automatic_verifier = ?,
                    requires_human_review = ?, requires_specialist = ?, implementation_status = ?,
                    updated_at = ?, last_reviewed = ?, validated_by = ?
                WHERE id = ?
            """, (
                requirement.instrumento_id, requirement.version_instrumento, requirement.articulo,
                requirement.anexo, requirement.apartado, requirement.texto_oficial,
                requirement.parafrasis_operativa, requirement.sujeto_obligado, requirement.rol_sujeto,
                requirement.condicion_aplicabilidad, requirement.criticidad, requirement.consecuencias_conocidas,
                requirement.evidencia_requerida, _json_dumps(requirement.controles_asociados),
                requirement.verificador_automatico, int(requirement.requiere_revision_humana),
                int(requirement.requiere_asesoramiento_especializado), requirement.estado_implementacion,
                now, requirement.ultima_revision, requirement.responsable_validacion,
                requirement.id
            ))
        else:
            # Inserta
            self._execute("""
                INSERT INTO catalog_requirements (
                    id, instrument_id, instrument_version, article, annex, section,
                    official_text, operative_paraphrase, obligated_subject, subject_role,
                    applicability_condition, criticality, known_consequences, required_evidence,
                    associated_controls, automatic_verifier, requires_human_review,
                    requires_specialist, implementation_status, last_reviewed, validated_by,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                requirement.id, requirement.instrumento_id, requirement.version_instrumento,
                requirement.articulo, requirement.anexo, requirement.apartado,
                requirement.texto_oficial, requirement.parafrasis_operativa, requirement.sujeto_obligado,
                requirement.rol_sujeto, requirement.condicion_aplicabilidad, requirement.criticidad,
                requirement.consecuencias_conocidas, requirement.evidencia_requerida,
                _json_dumps(requirement.controles_asociados), requirement.verificador_automatico,
                int(requirement.requiere_revision_humana), int(requirement.requiere_asesoramiento_especializado),
                requirement.estado_implementacion, requirement.ultima_revision, requirement.responsable_validacion,
                now, now
            ))
        return requirement

    def bulk_save(self, requirements: List[Requirement]) -> List[Requirement]:
        for req in requirements:
            self.save(req)
        return requirements

    def update_state(self, requirement_id: str, new_state: RequirementState, actor: str, reason: str) -> Requirement:
        req = self.get_by_id(requirement_id)
        if not req:
            raise NotFoundError("Requisito", requirement_id)
        req.estado = new_state
        req.ultima_revision = _now_iso()
        req.responsable_validacion = actor
        return self.save(req)

    def _row_to_requirement(self, row: dict) -> Requirement:
        return Requirement(
            id=row["id"],
            instrumento_id=row["instrument_id"],
            version_instrumento=row["instrument_version"],
            articulo=row["article"],
            anexo=row["annex"],
            apartado=row["section"],
            texto_oficial=row["official_text"] or "",
            idioma="es",
            parafrasis_operativa=row["operative_paraphrase"] or "",
            sujeto_obligado=row["obligated_subject"],
            rol_sujeto=row["subject_role"] or "",
            condicion_aplicabilidad=row["applicability_condition"] or "",
            criticidad=row["criticality"],
            consecuencias_conocidas=row["known_consequences"] or "",
            evidencia_requerida=row["required_evidence"] or "",
            controles_asociados=_json_loads(row["associated_controls"]) or [],
            verificador_automatico=row["automatic_verifier"],
            requiere_revision_humana=bool(row["requires_human_review"]),
            requiere_asesoramiento_especializado=bool(row["requires_specialist"]),
            estado_implementacion=row["implementation_status"],
            estado=RequirementState(row["status"] if "status" in row.keys() else "ACTIVE"),
            ultima_revision=row["last_reviewed"] or "",
            responsable_validacion=row["validated_by"] or "",
        )


# =============================================================================
# REPOSITORIO DEL CATÁLOGO (instrumentos, jurisdicciones)
# =============================================================================

class SQLiteCatalogRepository:
    """Repositorio del catálogo regulatorio (instrumentos, jurisdicciones)."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def get_jurisdictions(self) -> List[dict]:
        rows = self._fetchall("SELECT * FROM catalog_jurisdictions ORDER BY level, name")
        return rows

    def get_instrument(self, instrument_id: str, version: Optional[str] = None) -> Optional[dict]:
        if version:
            return self._fetchone(
                "SELECT * FROM catalog_instruments WHERE id = ? AND version = ?",
                (instrument_id, version)
            )
        return self._fetchone(
            "SELECT * FROM catalog_instruments WHERE id = ? ORDER BY version DESC LIMIT 1",
            (instrument_id,)
        )

    def list_instruments(self, jurisdiction_id: Optional[str] = None, status: Optional[str] = None) -> List[dict]:
        sql = "SELECT * FROM catalog_instruments WHERE 1=1"
        params = []
        if jurisdiction_id:
            sql += " AND jurisdiction_id = ?"
            params.append(jurisdiction_id)
        if status:
            sql += " AND status = ?"
            params.append(status)
        sql += " ORDER BY publication_date DESC"
        return self._fetchall(sql, tuple(params))

    def save_instrument(self, instrument: dict) -> dict:
        # Similar al guardado de requisitos
        return instrument

    def log_update(self, update_data: dict) -> str:
        update_id = f"UPD-{uuid.uuid4().hex[:12]}"
        self._execute("""
            INSERT INTO catalog_update_log (id, instrument_id, previous_version, new_version, change_type, change_summary, impact_assessment)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            update_id, update_data["instrument_id"], update_data.get("previous_version"),
            update_data.get("new_version"), update_data["change_type"],
            update_data.get("change_summary"), _json_dumps(update_data.get("impact_assessment"))
        ))
        return update_id

    def _fetchone(self, sql: str, params: tuple = ()) -> Optional[dict]:
        row = self.conn.execute(sql, params).fetchone()
        return _row_to_dict(row) if row else None

    def _fetchall(self, sql: str, params: tuple = ()) -> List[dict]:
        rows = self.conn.execute(sql, params).fetchall()
        return [_row_to_dict(r) for r in rows]


# =============================================================================
# KNOWLEDGE REPOSITORY (Learned Knowledge)
# =============================================================================

class SQLiteKnowledgeRepository(SQLiteBaseRepository):
    """Repositorio de Learned Knowledge (ámbito global)."""

    def propose(self, proposal: dict) -> str:
        import hashlib
        proposal_id = f"LKP-{uuid.uuid4().hex[:12]}"
        content_json = _json_dumps(proposal["content"])
        content_hash = hashlib.sha256(content_json.encode()).hexdigest()
        self._execute("""
            INSERT INTO learned_knowledge (id, source_project_id, content_type, title, content, provenance, restrictions, validation_status, hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'PENDING', ?)
        """, (
            proposal_id, proposal["source_project_id"], proposal["content_type"],
            proposal["title"], content_json, _json_dumps(proposal["provenance"]),
            _json_dumps(proposal.get("restrictions", {})), content_hash
        ))
        return proposal_id

    def evaluate(self, proposal_id: str, evaluation: dict) -> None:
        self._execute("""
            UPDATE learned_knowledge SET validation_status = ?, validated_by = ?, validated_at = ?
            WHERE id = ?
        """, (evaluation["status"], evaluation["evaluator"], _now_iso(), proposal_id))

    def promote(self, proposal_id: str, authorized_by: str, restrictions: list[str]) -> str:
        self._execute("""
            UPDATE learned_knowledge SET validation_status = 'APPROVED', validated_by = ?, validated_at = ?, restrictions = ?
            WHERE id = ?
        """, (authorized_by, _now_iso(), _json_dumps(restrictions), proposal_id))

        row = self._fetchone("SELECT * FROM learned_knowledge WHERE id = ?", (proposal_id,))
        return row["id"] if row else ""

    def get_pending(self) -> List[dict]:
        return self._fetchall("SELECT * FROM learned_knowledge WHERE validation_status = 'PENDING'")

    def get_approved(self, content_type: Optional[str] = None) -> List[dict]:
        sql = "SELECT * FROM learned_knowledge WHERE validation_status = 'APPROVED'"
        params = []
        if content_type:
            sql += " AND content_type = ?"
            params.append(content_type)
        return self._fetchall(sql, tuple(params))

    def check_reusability(self, knowledge_id: str, target_license: str) -> dict:
        row = self._fetchone("SELECT * FROM learned_knowledge WHERE id = ?", (knowledge_id,))
        if not row:
            return {"reusable": False, "reason": "Not found"}

        restrictions = _json_loads(row["restrictions"]) or {}
        provenance = _json_loads(row["provenance"]) or {}

        # Comprueba compatibilidad de licencia
        source_license = provenance.get("license", "UNKNOWN")
        # Comprobación simplificada; en realidad se usaría una matriz de compatibilidad de licencias
        compatible = source_license in ["MIT", "Apache-2.0", target_license] or target_license in ["MIT", "Apache-2.0"]

        return {
            "reusable": compatible and not restrictions.get("forbid_commercial", False),
            "source_license": source_license,
            "restrictions": restrictions,
            "provenance": provenance,
        }

    def _fetchone(self, sql: str, params: tuple = ()) -> Optional[dict]:
        row = self.conn.execute(sql, params).fetchone()
        return _row_to_dict(row) if row else None

    def _fetchall(self, sql: str, params: tuple = ()) -> List[dict]:
        rows = self.conn.execute(sql, params).fetchall()
        return [_row_to_dict(r) for r in rows]


# =============================================================================
# PROJECT REPOSITORY
# =============================================================================

class SQLiteProjectRepository(SQLiteBaseRepository, ProjectRepository):
    """Implementación SQLite para proyectos."""

    def get_by_id(self, project_id: str) -> Optional[Project]:
        row = self._fetchone("SELECT * FROM project WHERE id = ?", (project_id,))
        return self._row_to_project(row) if row else None

    def get_by_name(self, name: str) -> Optional[Project]:
        row = self._fetchone("SELECT * FROM project WHERE name = ?", (name,))
        return self._row_to_project(row) if row else None

    def list_all(self) -> List[Project]:
        rows = self._fetchall("SELECT * FROM project ORDER BY created_at DESC")
        return [self._row_to_project(r) for r in rows]

    def save(self, project: Project) -> Project:
        now = _now_iso()
        if not project.id:
            project.id = generate_project_id()

        existing = self.get_by_id(project.id)
        profile_json = _json_dumps(project.perfil.to_dict())
        config_json = _json_dumps(project.configuracion_local)

        if existing:
            self._execute("""
                UPDATE project SET name = ?, description = ?, version = ?, profile_json = ?, config_json = ?, updated_at = ?
                WHERE id = ?
            """, (project.nombre, project.descripcion, project.version, profile_json, config_json, now, project.id))
        else:
            self._execute("""
                INSERT INTO project (id, name, description, version, profile_json, config_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (project.id, project.nombre, project.descripcion, project.version, profile_json, config_json, now, now))
        return project

    def update_profile(self, project_id: str, profile: ProjectProfile) -> Project:
        project = self.get_by_id(project_id)
        if not project:
            raise NotFoundError("Proyecto", project_id)
        project.perfil = profile
        project.actualizado_en = _now_iso()
        return self.save(project)

    def update_config(self, project_id: str, config: dict) -> Project:
        project = self.get_by_id(project_id)
        if not project:
            raise NotFoundError("Proyecto", project_id)
        project.configuracion_local = config
        project.actualizado_en = _now_iso()
        return self.save(project)

    def _row_to_project(self, row: dict) -> Project:
        return Project(
            id=row["id"],
            nombre=row["name"],
            descripcion=row["description"] or "",
            version=row["version"] or PROJECT_VERSION_DEFECTO,
            perfil=ProjectProfile(**_json_loads(row["profile_json"])) if row["profile_json"] else ProjectProfile(),
            configuracion_local=_json_loads(row["config_json"]) or {},
            creado_en=row["created_at"],
            actualizado_en=row["updated_at"],
        )


# =============================================================================
# FINDING REPOSITORY
# =============================================================================

class SQLiteFindingRepository(SQLiteBaseRepository, FindingRepository):
    """Implementación SQLite para hallazgos."""

    def get_by_id(self, finding_id: str) -> Optional[Finding]:
        row = self._fetchone("SELECT * FROM findings WHERE id = ?", (finding_id,))
        return self._row_to_finding(row) if row else None

    def get_by_assessment(self, assessment_id: str) -> List[Finding]:
        rows = self._fetchall("SELECT * FROM findings WHERE assessment_id = ?", (assessment_id,))
        return [self._row_to_finding(r) for r in rows]

    def get_by_requirement(self, requirement_id: str, project_id: str) -> List[Finding]:
        rows = self._fetchall("""
            SELECT f.* FROM findings f
            JOIN assessments a ON f.assessment_id = a.id
            WHERE f.requirement_id = ? AND a.project_id = ?
        """, (requirement_id, project_id))
        return [self._row_to_finding(r) for r in rows]

    def get_open_findings(self, project_id: str) -> List[Finding]:
        rows = self._fetchall("""
            SELECT f.* FROM findings f
            JOIN assessments a ON f.assessment_id = a.id
            WHERE a.project_id = ? AND f.finding_state IN ('OPEN', 'IN_TREATMENT')
        """, (project_id,))
        return [self._row_to_finding(r) for r in rows]

    def get_by_compliance_state(self, project_id: str, state: ComplianceState) -> List[Finding]:
        rows = self._fetchall("""
            SELECT f.* FROM findings f
            JOIN assessments a ON f.assessment_id = a.id
            WHERE a.project_id = ? AND f.compliance_state = ?
        """, (project_id, state.value))
        return [self._row_to_finding(r) for r in rows]

    def save(self, finding: Finding) -> Finding:
        now = _now_iso()
        if not finding.id:
            finding.id = generate_finding_id()

        existing = self.get_by_id(finding.id)
        evidence_json = _json_dumps(finding.evidencia_ids)

        if existing:
            self._execute("""
                UPDATE findings SET compliance_state = ?, intrinsic_criticality = ?, description = ?,
                    evidence_ids = ?, finding_state = ?, resolved_at = ?, detected_by = ?, decision_id = ?
                WHERE id = ?
            """, (
                finding.compliance_state.value, finding.criticidad_intrinseca, finding.descripcion,
                evidence_json, finding.estado.value, finding.resuelto_en, finding.detectado_por, finding.decision_id,
                finding.id
            ))
        else:
            self._execute("""
                INSERT INTO findings (id, requirement_id, assessment_id, compliance_state, intrinsic_criticality,
                    description, evidence_ids, finding_state, detected_at, resolved_at, detected_by, decision_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                finding.id, finding.requirement_id, finding.assessment_id, finding.compliance_state.value,
                finding.criticidad_intrinseca, finding.descripcion, evidence_json, finding.estado.value,
                finding.detectado_en, finding.resuelto_en, finding.detectado_por, finding.decision_id
            ))
        return finding

    def update_compliance_state(self, finding_id: str, new_state: ComplianceState, actor: str, reason: str, evidence_id: Optional[str] = None) -> Finding:
        finding = self.get_by_id(finding_id)
        if not finding:
            raise NotFoundError("Hallazgo", finding_id)

        finding.compliance_state = new_state
        if evidence_id:
            finding.evidencia_ids = finding.evidencia_ids + [evidence_id]
        if new_state in (ComplianceState.CONFORME, ComplianceState.EXCEPCION_ACEPTADA):
            finding.resuelto_en = _now_iso()
            finding.estado = FindingState.RESOLVED if new_state == ComplianceState.CONFORME else FindingState.ACCEPTED_RISK
        return self.save(finding)

    def link_decision(self, finding_id: str, decision_id: str) -> Finding:
        finding = self.get_by_id(finding_id)
        if not finding:
            raise NotFoundError("Hallazgo", finding_id)
        finding.decision_id = decision_id
        return self.save(finding)

    def _row_to_finding(self, row: dict) -> Finding:
        return Finding(
            id=row["id"],
            requirement_id=row["requirement_id"],
            assessment_id=row["assessment_id"],
            compliance_state=ComplianceState(row["compliance_state"]),
            criticidad_intrinseca=row["intrinsic_criticality"],
            descripcion=row["description"],
            evidencia_ids=_json_loads(row["evidence_ids"]) or [],
            estado=FindingState(row["finding_state"]),
            detectado_en=row["detected_at"],
            resuelto_en=row["resolved_at"],
            detectado_por=row["detected_by"],
            decision_id=row["decision_id"],
        )


# =============================================================================
# DECISION REPOSITORY
# =============================================================================

class SQLiteDecisionRepository(SQLiteBaseRepository, DecisionRepository):
    """Implementación SQLite para decisiones."""

    def get_by_id(self, decision_id: str) -> Optional[Decision]:
        row = self._fetchone("SELECT * FROM decisions WHERE id = ?", (decision_id,))
        return self._row_to_decision(row) if row else None

    def get_by_finding(self, finding_id: str) -> List[Decision]:
        rows = self._fetchall("SELECT * FROM decisions WHERE finding_id = ? ORDER BY proposed_at DESC", (finding_id,))
        return [self._row_to_decision(r) for r in rows]

    def get_pending_approval(self, project_id: str) -> List[Decision]:
        rows = self._fetchall("""
            SELECT d.* FROM decisions d
            JOIN findings f ON d.finding_id = f.id
            JOIN assessments a ON f.assessment_id = a.id
            WHERE a.project_id = ? AND d.state = 'PROPOSED'
        """, (project_id,))
        return [self._row_to_decision(r) for r in rows]

    def save(self, decision: Decision) -> Decision:
        if not decision.id:
            decision.id = generate_decision_id()

        existing = self.get_by_id(decision.id)
        now = _now_iso()

        if existing:
            self._execute("""
                UPDATE decisions SET type = ?, description = ?, justification = ?, state = ?,
                    proposed_by = ?, approved_by = ?, proposed_at = ?, approved_at = ?, expires_at = ?, superseded_by_id = ?
                WHERE id = ?
            """, (
                decision.tipo, decision.descripcion, decision.justificacion, decision.estado.value,
                decision.propuesto_por, decision.aprobado_por, decision.propuesto_en, decision.aprobado_en,
                decision.vencimiento, decision.decision_superceded_id, decision.id
            ))
        else:
            self._execute("""
                INSERT INTO decisions (id, finding_id, requirement_id, type, description, justification, state,
                    proposed_by, approved_by, proposed_at, approved_at, expires_at, superseded_by_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                decision.id, decision.finding_id, decision.requirement_id, decision.tipo,
                decision.descripcion, decision.justificacion, decision.estado.value,
                decision.propuesto_por, decision.aprobado_por, decision.propuesto_en,
                decision.aprobado_en, decision.vencimiento, decision.decision_superceded_id
            ))
        return decision

    def approve(self, decision_id: str, human_actor: str) -> Decision:
        decision = self.get_by_id(decision_id)
        if not decision:
            raise NotFoundError("Decisión", decision_id)
        if decision.estado != DecisionState.PROPOSED:
            raise ValidationError("Decisión", "state", "Solo se pueden aprobar decisiones en estado PROPOSED")

        decision.estado = DecisionState.APPROVED
        decision.aprobado_por = human_actor
        decision.aprobado_en = _now_iso()
        return self.save(decision)

    def reject(self, decision_id: str, human_actor: str, reason: str) -> Decision:
        decision = self.get_by_id(decision_id)
        if not decision:
            raise NotFoundError("Decisión", decision_id)

        decision.estado = DecisionState.REJECTED
        decision.aprobado_por = human_actor
        decision.aprobado_en = _now_iso()
        decision.justificacion = f"{decision.justificacion}\n[RECHAZADA] {reason}"
        return self.save(decision)

    def _row_to_decision(self, row: dict) -> Decision:
        return Decision(
            id=row["id"],
            finding_id=row["finding_id"],
            requirement_id=row["requirement_id"],
            tipo=row["type"],
            descripcion=row["description"],
            justificacion=row["justification"],
            estado=DecisionState(row["state"]),
            propuesto_por=row["proposed_by"],
            aprobado_por=row["approved_by"],
            propuesto_en=row["proposed_at"],
            aprobado_en=row["approved_at"],
            vencimiento=row["expires_at"],
            decision_superceded_id=row["superseded_by_id"],
        )


# =============================================================================
# TASK REPOSITORY
# =============================================================================

class SQLiteTaskRepository(SQLiteBaseRepository, TaskRepository):
    """Implementación SQLite para tareas de roadmap."""

    def get_by_id(self, task_id: str) -> Optional[RoadmapTask]:
        row = self._fetchone("SELECT * FROM roadmap_tasks WHERE id = ?", (task_id,))
        return self._row_to_task(row) if row else None

    def get_by_finding(self, finding_id: str) -> List[RoadmapTask]:
        rows = self._fetchall("SELECT * FROM roadmap_tasks WHERE finding_id = ?", (finding_id,))
        return [self._row_to_task(r) for r in rows]

    def get_by_project(self, project_id: str) -> List[RoadmapTask]:
        rows = self._fetchall("""
            SELECT t.* FROM roadmap_tasks t
            JOIN findings f ON t.finding_id = f.id
            JOIN assessments a ON f.assessment_id = a.id
            WHERE a.project_id = ?
        """, (project_id,))
        return [self._row_to_task(r) for r in rows]

    def get_by_state(self, project_id: str, state: TaskState) -> List[RoadmapTask]:
        rows = self._fetchall("""
            SELECT t.* FROM roadmap_tasks t
            JOIN findings f ON t.finding_id = f.id
            JOIN assessments a ON f.assessment_id = a.id
            WHERE a.project_id = ? AND t.state = ?
        """, (project_id, state.value))
        return [self._row_to_task(r) for r in rows]

    def get_blocked_tasks(self, project_id: str) -> List[RoadmapTask]:
        return self.get_by_state(project_id, TaskState.BLOCKED)

    def save(self, task: RoadmapTask) -> RoadmapTask:
        if not task.id:
            task.id = generate_task_id()

        existing = self.get_by_id(task.id)
        now = _now_iso()

        depends_json = _json_dumps(task.depende_de)
        blocks_json = _json_dumps(task.bloquea)
        criteria_json = _json_dumps(task.criterios_aceptacion)
        commands_json = _json_dumps(task.comandos_verificacion)
        files_json = _json_dumps(task.archivos_afectados)
        evidence_json = _json_dumps(task.evidencias_requeridas)

        if existing:
            self._execute("""
                UPDATE roadmap_tasks SET finding_id = ?, requirement_id = ?, decision_id = ?,
                    title = ?, description = ?, intrinsic_criticality = ?, effective_priority = ?,
                    priority_explanation = ?, depends_on = ?, blocks = ?, acceptance_criteria = ?,
                    verification_commands = ?, affected_files = ?, required_evidence = ?,
                    state = ?, assigned_to = ?, started_at = ?, completed_at = ?, due_date = ?,
                    phase_id = ?, milestone_id = ?, release_version = ?
                WHERE id = ?
            """, (
                task.finding_id, task.requirement_id, task.decision_id, task.titulo, task.descripcion,
                task.criticidad_intrinseca, task.prioridad_efectiva, task.prioridad_explicacion or "",
                depends_json, blocks_json, criteria_json, commands_json, files_json, evidence_json,
                task.estado.value, task.asignado_a, task.iniciado_en, task.completado_en, task.vencimiento,
                task.phase_id, task.milestone_id, task.release_version,
                task.id
            ))
            # Log evento de actualización
            from norma.persistence.events import log_task_changed
            log_task_changed(
                task_id=task.id,
                old_state=existing.estado.value,
                new_state=task.estado.value,
                phase_id=task.phase_id,
                milestone_id=task.milestone_id,
                release_version=task.release_version,
            )
        else:
            self._execute("""
                INSERT INTO roadmap_tasks (id, finding_id, requirement_id, decision_id, title, description,
                    intrinsic_criticality, effective_priority, priority_explanation, depends_on, blocks,
                    acceptance_criteria, verification_commands, affected_files, required_evidence,
                    state, assigned_to, created_at, started_at, completed_at, due_date,
                    phase_id, milestone_id, release_version)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                task.id, task.finding_id, task.requirement_id, task.decision_id, task.titulo, task.descripcion,
                task.criticidad_intrinseca, task.prioridad_efectiva, task.prioridad_explicacion or "",
                depends_json, blocks_json, criteria_json, commands_json, files_json, evidence_json,
                task.estado.value, task.asignado_a, now, task.iniciado_en, task.completado_en, task.vencimiento,
                task.phase_id, task.milestone_id, task.release_version
            ))
            # Log evento de creación
            from norma.persistence.events import log_task_changed
            log_task_changed(
                task_id=task.id,
                old_state=None,
                new_state=task.estado.value,
                phase_id=task.phase_id,
                milestone_id=task.milestone_id,
                release_version=task.release_version,
            )
        return task

    def update_state(self, task_id: str, new_state: TaskState, actor: str) -> RoadmapTask:
        task = self.get_by_id(task_id)
        if not task:
            raise NotFoundError("Tarea", task_id)

        old_state = task.estado.value

        # Validate transition (would use domain validate_transition)
        task.estado = new_state
        if new_state == TaskState.IN_PROGRESS and not task.iniciado_en:
            task.iniciado_en = _now_iso()
            task.asignado_a = actor
        elif new_state == TaskState.COMPLETED:
            task.completado_en = _now_iso()

        saved = self.save(task)

        # Log evento de cambio de estado (save ya loggea, pero aseguramos old_state correcto)
        from norma.persistence.events import log_task_changed
        log_task_changed(
            task_id=task.id,
            old_state=old_state,
            new_state=new_state.value,
            phase_id=saved.phase_id,
            milestone_id=saved.milestone_id,
            release_version=saved.release_version,
        )

        return saved

    def add_dependency(self, task_id: str, depends_on_id: str) -> RoadmapTask:
        task = self.get_by_id(task_id)
        if not task:
            raise NotFoundError("Tarea", task_id)
        if depends_on_id not in task.depende_de:
            task.depende_de = task.depende_de + [depends_on_id]
        return self.save(task)

    def remove_dependency(self, task_id: str, depends_on_id: str) -> RoadmapTask:
        task = self.get_by_id(task_id)
        if not task:
            raise NotFoundError("Tarea", task_id)
        task.depende_de = [d for d in task.depende_de if d != depends_on_id]
        return self.save(task)

    def get_dependency_graph(self, project_id: str) -> dict:
        """Devuelve los datos del grafo para construir DependencyGraph."""
        tasks = self.get_by_project(project_id)
        edges = []
        for task in tasks:
            for dep in task.depende_de:
                edges.append({"source": task.id, "target": dep, "type": "TASK_DEPENDS_ON"})
        return {"nodes": [t.id for t in tasks], "edges": edges}

    def _row_to_task(self, row: dict) -> RoadmapTask:
        return RoadmapTask(
            id=row["id"],
            finding_id=row["finding_id"],
            requirement_id=row["requirement_id"],
            decision_id=row["decision_id"],
            phase_id=row["phase_id"],
            milestone_id=row["milestone_id"],
            release_version=row["release_version"],
            titulo=row["title"],
            descripcion=row["description"] or "",
            criticidad_intrinseca=row["intrinsic_criticality"],
            prioridad_efectiva=row["effective_priority"],
            depende_de=_json_loads(row["depends_on"]) or [],
            bloquea=_json_loads(row["blocks"]) or [],
            criterios_aceptacion=_json_loads(row["acceptance_criteria"]) or [],
            comandos_verificacion=_json_loads(row["verification_commands"]) or [],
            archivos_afectados=_json_loads(row["affected_files"]) or [],
            evidencias_requeridas=_json_loads(row["required_evidence"]) or [],
            estado=TaskState(row["state"]),
            asignado_a=row["assigned_to"],
            creado_en=row["created_at"],
            iniciado_en=row["started_at"],
            completado_en=row["completed_at"],
            vencimiento=row["due_date"],
        )


# =============================================================================
# EVIDENCE REPOSITORY
# =============================================================================

class SQLiteEvidenceRepository(SQLiteBaseRepository, EvidenceRepository):
    """Implementación SQLite para evidencias."""

    def get_by_id(self, evidence_id: str) -> Optional[Evidence]:
        row = self._fetchone("SELECT * FROM evidences WHERE id = ?", (evidence_id,))
        return self._row_to_evidence(row) if row else None

    def get_by_finding(self, finding_id: str) -> List[Evidence]:
        rows = self._fetchall("SELECT * FROM evidences WHERE finding_id = ?", (finding_id,))
        return [self._row_to_evidence(r) for r in rows]

    def get_by_task(self, task_id: str) -> List[Evidence]:
        rows = self._fetchall("SELECT * FROM evidences WHERE task_id = ?", (task_id,))
        return [self._row_to_evidence(r) for r in rows]

    def get_pending_validation(self, project_id: str) -> List[Evidence]:
        rows = self._fetchall("""
            SELECT e.* FROM evidences e
            JOIN findings f ON e.finding_id = f.id
            JOIN assessments a ON f.assessment_id = a.id
            WHERE a.project_id = ? AND e.state = 'COLLECTED'
        """, (project_id,))
        return [self._row_to_evidence(r) for r in rows]

    def save(self, evidence: Evidence) -> Evidence:
        if not evidence.id:
            evidence.id = generate_evidence_id()

        existing = self.get_by_id(evidence.id)
        params_json = _json_dumps(evidence.parametros)
        env_json = _json_dumps(evidence.entorno)

        if existing:
            self._execute("""
                UPDATE evidences SET finding_id = ?, requirement_id = ?, task_id = ?, type = ?,
                    description = ?, content_hash = ?, content_ref = ?, executed_by = ?,
                    parameters = ?, environment = ?, output = ?, state = ?, validated_by = ?,
                    validated_at = ?, expires_at = ?
                WHERE id = ?
            """, (
                evidence.finding_id, evidence.requirement_id, evidence.task_id, evidence.tipo,
                evidence.descripcion, evidence.contenido_hash, evidence.contenido_ref, evidence.ejecutado_por,
                params_json, env_json, evidence.salida, evidence.estado.value,
                evidence.validado_por, evidence.validado_en, evidence.expira_en, evidence.id
            ))
        else:
            self._execute("""
                INSERT INTO evidences (id, finding_id, requirement_id, task_id, type, description,
                    content_hash, content_ref, executed_by, parameters, environment, output,
                    state, validated_by, validated_at, collected_at, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                evidence.id, evidence.finding_id, evidence.requirement_id, evidence.task_id, evidence.tipo,
                evidence.descripcion, evidence.contenido_hash, evidence.contenido_ref, evidence.ejecutado_por,
                params_json, env_json, evidence.salida, evidence.estado.value,
                evidence.validado_por, evidence.validado_en, evidence.recopilada_en, evidence.expira_en
            ))
        return evidence

    def validate(self, evidence_id: str, validator: str, hash_verified: bool) -> Evidence:
        evidence = self.get_by_id(evidence_id)
        if not evidence:
            raise NotFoundError("Evidencia", evidence_id)

        if hash_verified:
            evidence.estado = EvidenceState.VALIDATED
            evidence.validado_por = validator
            evidence.validado_en = _now_iso()
        else:
            evidence.estado = EvidenceState.REJECTED
        return self.save(evidence)

    def _row_to_evidence(self, row: dict) -> Evidence:
        return Evidence(
            id=row["id"],
            finding_id=row["finding_id"],
            requirement_id=row["requirement_id"],
            task_id=row["task_id"],
            tipo=row["type"],
            descripcion=row["description"] or "",
            contenido_hash=row["content_hash"],
            contenido_ref=row["content_ref"],
            ejecutado_por=row["executed_by"] or "",
            parametros=_json_loads(row["parameters"]) or {},
            entorno=_json_loads(row["environment"]) or {},
            salida=row["output"] or "",
            estado=EvidenceState(row["state"]),
            validado_por=row["validated_by"],
            validado_en=row["validated_at"],
            recopilada_en=row["collected_at"],
            expira_en=row["expires_at"],
        )


# =============================================================================
# ASSESSMENT REPOSITORY
# =============================================================================

class SQLiteAssessmentRepository(SQLiteBaseRepository, AssessmentRepository):
    """Implementación SQLite para evaluaciones."""

    def get_by_id(self, assessment_id: str) -> Optional[Assessment]:
        row = self._fetchone("SELECT * FROM assessments WHERE id = ?", (assessment_id,))
        if not row:
            return None
        assessment = self._row_to_assessment(row)
        # Carga los ítems
        assessment.items = self.get_items(assessment_id)
        return assessment

    def get_latest_for_project(self, project_id: str) -> Optional[Assessment]:
        row = self._fetchone(
            "SELECT * FROM assessments WHERE project_id = ? ORDER BY started_at DESC LIMIT 1",
            (project_id,)
        )
        return self.get_by_id(row["id"]) if row else None

    def get_history(self, project_id: str, limit: int = 10) -> List[Assessment]:
        rows = self._fetchall(
            "SELECT * FROM assessments WHERE project_id = ? ORDER BY started_at DESC LIMIT ?",
            (project_id, limit)
        )
        return [self.get_by_id(r["id"]) for r in rows]

    def save(self, assessment: Assessment) -> Assessment:
        if not assessment.id:
            assessment.id = generate_assessment_id()

        existing = self.get_by_id(assessment.id)
        profile_json = _json_dumps(assessment.perfil_aplicado.to_dict())
        now = _now_iso()

        if existing:
            self._execute("""
                UPDATE assessments SET catalog_id = ?, catalog_version = ?, profile_json = ?,
                    global_state = ?, total_controls = ?, conformes = ?, no_conformes = ?,
                    pendientes = ?, no_aplica = ?, no_verificable = ?, excepciones = ?,
                    completed_at = ?, evaluated_by = ?, reviewed_by = ?
                WHERE id = ?
            """, (
                assessment.catalogo_id, assessment.version_catalogo, profile_json,
                assessment.estado_global.value, assessment.total_controles, assessment.conformes,
                assessment.no_conformes, assessment.pendientes, assessment.no_aplica,
                assessment.no_verificable, assessment.excepciones, assessment.completada_en,
                assessment.evaluado_por, assessment.revisado_por, assessment.id
            ))
        else:
            self._execute("""
                INSERT INTO assessments (id, project_id, catalog_id, catalog_version, profile_json,
                    global_state, total_controls, conformes, no_conformes, pendientes, no_aplica,
                    no_verificable, excepciones, started_at, completed_at, evaluated_by, reviewed_by)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                assessment.id, assessment.project_id, assessment.catalogo_id, assessment.version_catalogo,
                profile_json, assessment.estado_global.value, assessment.total_controles,
                assessment.conformes, assessment.no_conformes, assessment.pendientes,
                assessment.no_aplica, assessment.no_verificable, assessment.excepciones,
                assessment.iniciada_en, assessment.completada_en, assessment.evaluado_por,
                assessment.revisado_por
            ))
        return assessment

    def save_items(self, assessment_id: str, items: List[AssessmentItem]) -> List[AssessmentItem]:
        for item in items:
            self._execute("""
                INSERT OR REPLACE INTO assessment_items (id, assessment_id, requirement_id, state, finding_id, evidence_ids, notes, evaluated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                f"AI-{uuid.uuid4().hex[:12]}", assessment_id, item.requirement_id, item.estado.value,
                item.finding_id, _json_dumps(item.evidence_ids), item.notas, item.evaluado_en
            ))
        # Actualiza los contadores de la evaluación
        assessment = self.get_by_id(assessment_id)
        if assessment:
            updated = assessment.update_counts(items)
            self.save(updated)
        return items

    def get_items(self, assessment_id: str) -> List[AssessmentItem]:
        rows = self._fetchall("SELECT * FROM assessment_items WHERE assessment_id = ?", (assessment_id,))
        return [AssessmentItem(
            requirement_id=r["requirement_id"],
            estado=ComplianceState(r["state"]),
            finding_id=r["finding_id"],
            evidence_ids=_json_loads(r["evidence_ids"]) or [],
            notas=r["notes"] or "",
            evaluado_en=r["evaluated_at"],
        ) for r in rows]

    def _row_to_assessment(self, row: dict) -> Assessment:
        return Assessment(
            id=row["id"],
            project_id=row["project_id"],
            catalogo_id=row["catalog_id"],
            version_catalogo=row["catalog_version"],
            perfil_aplicado=ProjectProfile(**_json_loads(row["profile_json"])) if row["profile_json"] else ProjectProfile(),
            estado_global=ComplianceState(row["global_state"]),
            total_controles=row["total_controls"],
            conformes=row["conformes"],
            no_conformes=row["no_conformes"],
            pendientes=row["pendientes"],
            no_aplica=row["no_aplica"],
            no_verificable=row["no_verificable"],
            excepciones=row["excepciones"],
            iniciada_en=row["started_at"],
            completada_en=row["completed_at"],
            evaluado_por=row["evaluated_by"],
            revisado_por=row["reviewed_by"],
        )


# =============================================================================
# RUN REPOSITORY (memoria de ejecuciones)
# =============================================================================

class SQLiteRunRepository(SQLiteBaseRepository, RunRepository):
    """Implementación SQLite para memoria de runs."""

    def get_by_id(self, run_id: str) -> Optional[Run]:
        row = self._fetchone("SELECT * FROM runs WHERE run_id = ?", (run_id,))
        return self._row_to_run(row) if row else None

    def get_by_project(self, project_id: str, limit: int = 100) -> List[Run]:
        rows = self._fetchall(
            "SELECT * FROM runs WHERE project_id = ? ORDER BY timestamp DESC LIMIT ?",
            (project_id, limit)
        )
        return [self._row_to_run(r) for r in rows]

    def get_by_type(self, project_id: str, tipo: str, limit: int = 100) -> List[Run]:
        rows = self._fetchall(
            "SELECT * FROM runs WHERE project_id = ? AND tipo = ? ORDER BY timestamp DESC LIMIT ?",
            (project_id, tipo, limit)
        )
        return [self._row_to_run(r) for r in rows]

    def save(self, run: Run) -> Run:
        if not run.id:
            run.id = f"RUN-{uuid.uuid4().hex[:12]}"
        if not run.run_id:
            run.run_id = uuid.uuid4().hex

        existing = self.get_by_id(run.run_id)
        resumen_json = _json_dumps(run.resumen)
        extra_json = run.extra_json
        timestamp = run.timestamp or _now_iso()

        if existing:
            self._execute("""
                UPDATE runs SET project_id = ?, branch = ?, tipo = ?, estado = ?,
                    resumen = ?, exit_code = ?, bytes_output = ?, tokens_est = ?,
                    extra_json = ?, timestamp = ?
                WHERE run_id = ?
            """, (
                run.project_id, run.branch, run.tipo, run.estado, resumen_json,
                run.exit_code, run.bytes_output, run.tokens_est, extra_json,
                timestamp, run.run_id
            ))
        else:
            self._execute("""
                INSERT INTO runs (id, run_id, project_id, branch, tipo, estado,
                    resumen, exit_code, bytes_output, tokens_est, extra_json, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                run.id, run.run_id, run.project_id, run.branch, run.tipo,
                run.estado, resumen_json, run.exit_code, run.bytes_output,
                run.tokens_est, extra_json, timestamp
            ))
        return run

    def delete_old(self, project_id: str, max_runs: int) -> int:
        # Obtener runs a mantener (los más recientes)
        rows_to_keep = self._fetchall(
            "SELECT run_id FROM runs WHERE project_id = ? ORDER BY timestamp DESC LIMIT ?",
            (project_id, max_runs)
        )
        if len(rows_to_keep) < max_runs:
            return 0

        keep_ids = [r["run_id"] for r in rows_to_keep]
        placeholders = ",".join("?" for _ in keep_ids)
        cursor = self._execute(
            f"DELETE FROM runs WHERE project_id = ? AND run_id NOT IN ({placeholders})",
            (project_id, *keep_ids)
        )
        return cursor.rowcount

    def _row_to_run(self, row: dict) -> Run:
        return Run(
            id=row["id"],
            project_id=row["project_id"],
            run_id=row["run_id"],
            branch=row["branch"],
            tipo=row["tipo"],
            estado=row["estado"],
            resumen=_json_loads(row["resumen"]) or {},
            exit_code=row["exit_code"] or 0,
            bytes_output=row["bytes_output"] or 0,
            tokens_est=row["tokens_est"] or 0,
            extra_json=row["extra_json"] or "",
            timestamp=row["timestamp"],
        )