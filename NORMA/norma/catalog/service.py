# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Servicio de catálogo: operaciones de alto nivel sobre el catálogo normativo."""

from __future__ import annotations
import sqlite3
import json
import uuid
from dataclasses import asdict
from typing import List, Dict, Optional, Any
from datetime import datetime, timezone

from .models import (
    Jurisdiction,
    Instrument,
    InstrumentType,
    InstrumentStatus,
    Requirement,
    ApplicabilityRule,
    ApplicabilityStatus,
    CatalogSnapshot,
)
from .applicability import ApplicabilityEngine, ProjectProfile
from norma.domain.identifiers import generate_id


class CatalogService:
    """Servicio para gestionar el catálogo normativo."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn
        self._engine: Optional[ApplicabilityEngine] = None

    # =========================================================================
    # JURISDICCIONES
    # =========================================================================

    def create_jurisdiction(self, jurisdiction: Jurisdiction) -> Jurisdiction:
        self.conn.execute("""
            INSERT INTO catalog_jurisdictions (id, parent_id, name, level, code)
            VALUES (?, ?, ?, ?, ?)
        """, (jurisdiction.id, jurisdiction.parent_id, jurisdiction.name, jurisdiction.level, jurisdiction.code))
        self.conn.commit()
        return jurisdiction

    def get_jurisdiction(self, jurisdiction_id: str) -> Optional[Jurisdiction]:
        row = self.conn.execute(
            "SELECT * FROM catalog_jurisdictions WHERE id = ?", (jurisdiction_id,)
        ).fetchone()
        return Jurisdiction(**dict(row)) if row else None

    def list_jurisdictions(self) -> List[Jurisdiction]:
        rows = self.conn.execute(
            "SELECT * FROM catalog_jurisdictions ORDER BY level, name"
        ).fetchall()
        return [Jurisdiction(**dict(r)) for r in rows]

    def get_jurisdiction_tree(self) -> List[Dict]:
        """Obtiene el árbol jerárquico de jurisdicciones."""
        jurisdictions = self.list_jurisdictions()
        by_id = {j.id: j for j in jurisdictions}
        roots = [j for j in jurisdictions if j.parent_id is None]

        def build_tree(j: Jurisdiction) -> Dict:
            children = [build_tree(by_id[cid]) for cid in by_id if by_id[cid].parent_id == j.id]
            return {
                "id": j.id,
                "name": j.name,
                "level": j.level,
                "code": j.code,
                "children": children,
            }

        return [build_tree(r) for r in roots]

    # =========================================================================
    # INSTRUMENTOS
    # =========================================================================

    def create_instrument(self, instrument: Instrument) -> Instrument:
        now = datetime.now(timezone.utc).isoformat()
        instrument.created_at = now
        instrument.updated_at = now

        self.conn.execute("""
            INSERT INTO catalog_instruments (
                id, jurisdiction_id, type, title, official_id, official_url, language,
                version, previous_version_id, publication_date, entry_into_force_date,
                application_date, repeal_date, status, authority_level, source_verification,
                reproduction_license, content_hash, downloaded_at, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            instrument.id, instrument.jurisdiction_id, instrument.type.value, instrument.title,
            instrument.official_id, instrument.official_url, instrument.language,
            instrument.version, instrument.previous_version_id, instrument.publication_date,
            instrument.entry_into_force_date, instrument.application_date, instrument.repeal_date,
            instrument.status.value, instrument.authority_level, instrument.source_verification,
            instrument.reproduction_license, instrument.content_hash, instrument.downloaded_at,
            instrument.created_at, instrument.updated_at
        ))
        self.conn.commit()
        return instrument

    def get_instrument(self, instrument_id: str, version: Optional[str] = None) -> Optional[Instrument]:
        if version:
            row = self.conn.execute(
                "SELECT * FROM catalog_instruments WHERE id = ? AND version = ?",
                (instrument_id, version)
            ).fetchone()
        else:
            row = self.conn.execute(
                "SELECT * FROM catalog_instruments WHERE id = ? ORDER BY version DESC LIMIT 1",
                (instrument_id,)
            ).fetchone()
        return Instrument(**dict(row)) if row else None

    def list_instruments(
        self,
        jurisdiction_id: Optional[str] = None,
        status: Optional[InstrumentStatus] = None,
        type_: Optional[InstrumentType] = None,
    ) -> List[Instrument]:
        sql = "SELECT * FROM catalog_instruments WHERE 1=1"
        params = []

        if jurisdiction_id:
            sql += " AND jurisdiction_id = ?"
            params.append(jurisdiction_id)
        if status:
            sql += " AND status = ?"
            params.append(status.value)
        if type_:
            sql += " AND type = ?"
            params.append(type_.value)

        sql += " ORDER BY publication_date DESC"
        rows = self.conn.execute(sql, tuple(params)).fetchall()
        return [Instrument(**dict(r)) for r in rows]

    def update_instrument_status(self, instrument_id: str, status: InstrumentStatus) -> None:
        now = datetime.now(timezone.utc).isoformat()
        self.conn.execute(
            "UPDATE catalog_instruments SET status = ?, updated_at = ? WHERE id = ?",
            (status.value, now, instrument_id)
        )
        self.conn.commit()

    # =========================================================================
    # REQUISITOS
    # =========================================================================

    def create_requirement(self, requirement: Requirement) -> Requirement:
        now = datetime.now(timezone.utc).isoformat()
        requirement.created_at = now
        requirement.updated_at = now

        self.conn.execute("""
            INSERT INTO catalog_requirements (
                id, instrument_id, instrument_version, article, annex, section,
                official_text, operative_paraphrase, obligated_subject, subject_role,
                applicability_condition, criticality, known_consequences, required_evidence,
                associated_controls, automatic_verifier, requires_human_review,
                requires_specialist, implementation_status, last_reviewed, validated_by,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            requirement.id, requirement.instrument_id, requirement.instrument_version,
            requirement.article, requirement.annex, requirement.section,
            requirement.official_text, requirement.operative_paraphrase, requirement.obligated_subject,
            requirement.subject_role, requirement.applicability_condition, requirement.criticality,
            requirement.known_consequences, requirement.required_evidence,
            json.dumps(requirement.associated_controls), requirement.automatic_verifier,
            int(requirement.requires_human_review), int(requirement.requires_specialist),
            requirement.implementation_status, requirement.last_reviewed, requirement.validated_by,
            requirement.created_at, requirement.updated_at
        ))
        self.conn.commit()
        return requirement

    def get_requirement(self, requirement_id: str) -> Optional[Requirement]:
        row = self.conn.execute(
            "SELECT * FROM catalog_requirements WHERE id = ?", (requirement_id,)
        ).fetchone()
        if not row:
            return None
        r = dict(row)
        r["associated_controls"] = json.loads(r["associated_controls"] or "[]")
        return Requirement(**r)

    def list_requirements(
        self,
        instrument_id: Optional[str] = None,
        criticality: Optional[str] = None,
        implementation_status: Optional[str] = None,
    ) -> List[Requirement]:
        sql = "SELECT * FROM catalog_requirements WHERE 1=1"
        params = []

        if instrument_id:
            sql += " AND instrument_id = ?"
            params.append(instrument_id)
        if criticality:
            sql += " AND criticality = ?"
            params.append(criticality)
        if implementation_status:
            sql += " AND implementation_status = ?"
            params.append(implementation_status)

        sql += " ORDER BY instrument_id, article"
        rows = self.conn.execute(sql, tuple(params)).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["associated_controls"] = json.loads(d["associated_controls"] or "[]")
            result.append(Requirement(**d))
        return result

    def search_requirements(self, query: str, limit: int = 50) -> List[Requirement]:
        like_q = f"%{query}%"
        rows = self.conn.execute("""
            SELECT * FROM catalog_requirements
            WHERE operative_paraphrase LIKE ? OR official_text LIKE ? OR article LIKE ?
            ORDER BY instrument_id, article
            LIMIT ?
        """, (like_q, like_q, like_q, limit)).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["associated_controls"] = json.loads(d["associated_controls"] or "[]")
            result.append(Requirement(**d))
        return result

    def bulk_create_requirements(self, requirements: List[Requirement]) -> List[Requirement]:
        for req in requirements:
            self.create_requirement(req)
        return requirements

    # =========================================================================
    # REGLAS DE APLICABILIDAD
    # =========================================================================

    def create_applicability_rule(self, rule: ApplicabilityRule) -> ApplicabilityRule:
        now = datetime.now(timezone.utc).isoformat()
        rule.created_at = now

        self.conn.execute("""
            INSERT INTO catalog_applicability_rules (id, requirement_id, rule_type, condition_json, description, confidence)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (rule.id, rule.requirement_id, rule.rule_type, rule.condition_json, rule.description, rule.confidence))
        self.conn.commit()
        return rule

    def get_rules_for_requirement(self, requirement_id: str) -> List[ApplicabilityRule]:
        rows = self.conn.execute(
            "SELECT * FROM catalog_applicability_rules WHERE requirement_id = ?",
            (requirement_id,)
        ).fetchall()
        return [ApplicabilityRule(**dict(r)) for r in rows]

    # =========================================================================
    # DEPENDENCIAS
    # =========================================================================

    def add_dependency(
        self,
        source_req_id: str,
        target_req_id: str,
        dep_type: str,
        description: str = "",
    ) -> str:
        dep_id = f"DEP-{uuid.uuid4().hex[:12]}"
        now = datetime.now(timezone.utc).isoformat()
        self.conn.execute("""
            INSERT INTO catalog_dependencies (id, source_requirement_id, target_requirement_id, dependency_type, description, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (dep_id, source_req_id, target_req_id, dep_type, description, now))
        self.conn.commit()
        return dep_id

    def get_dependencies(self, requirement_id: str) -> List[Dict]:
        rows = self.conn.execute("""
            SELECT * FROM catalog_dependencies WHERE source_requirement_id = ?
        """, (requirement_id,)).fetchall()
        return [dict(r) for r in rows]

    # =========================================================================
    # MOTOR DE APLICABILIDAD
    # =========================================================================

    def _ensure_engine(self) -> ApplicabilityEngine:
        if self._engine is None:
            self._engine = ApplicabilityEngine()
            # Carga todos los datos
            requirements = self.list_requirements()
            rules = []
            for req in requirements:
                rules.extend(self.get_rules_for_requirement(req.id))
            instruments = self.list_instruments()
            self._engine.load_catalog(requirements, rules, instruments)
        return self._engine

    def invalidate_engine_cache(self) -> None:
        self._engine = None

    def evaluate_profile(
        self,
        profile: ProjectProfile,
        instrument_filter: Optional[List[str]] = None,
    ) -> List[Any]:
        """Evalúa la aplicabilidad para un perfil de proyecto."""
        engine = self._ensure_engine()
        return engine.evaluate_all(profile, instrument_filter)

    def get_applicable_requirements(
        self,
        profile: ProjectProfile,
        instrument_filter: Optional[List[str]] = None,
    ) -> List[Requirement]:
        engine = self._ensure_engine()
        return engine.get_applicable_requirements(profile, instrument_filter)

    def get_applicability_summary(
        self,
        profile: ProjectProfile,
        instrument_filter: Optional[List[str]] = None,
    ) -> Dict[str, int]:
        engine = self._ensure_engine()
        results = engine.evaluate_all(profile, instrument_filter)
        return engine.get_summary(results)

    # =========================================================================
    # INSTÁNTANEAS DEL CATÁLOGO
    # =========================================================================

    def create_snapshot(
        self,
        project_id: str,
        catalog_version: str,
        profile: ProjectProfile,
        instrument_versions: Dict[str, str],
        requirement_ids: List[str],
    ) -> CatalogSnapshot:
        import hashlib
        snapshot_id = f"SNP-{uuid.uuid4().hex[:12]}"
        profile_hash = hashlib.sha256(json.dumps(profile.to_dict(), sort_keys=True).encode()).hexdigest()[:16]

        snapshot = CatalogSnapshot(
            id=snapshot_id,
            project_id=project_id,
            catalog_version=catalog_version,
            instrument_versions=instrument_versions,
            requirement_ids=requirement_ids,
            profile_hash=profile_hash,
        )

        self.conn.execute("""
            INSERT INTO catalog_snapshots (id, project_id, catalog_version, instrument_versions, requirement_ids, profile_hash)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            snapshot.id, snapshot.project_id, snapshot.catalog_version,
            json.dumps(snapshot.instrument_versions), json.dumps(snapshot.requirement_ids),
            snapshot.profile_hash
        ))
        self.conn.commit()
        return snapshot

    # =========================================================================
    # REGISTRO DE ACTUALIZACIONES
    # =========================================================================

    def log_update(
        self,
        instrument_id: str,
        previous_version: Optional[str],
        new_version: str,
        change_type: str,
        change_summary: str,
        impact_assessment: Optional[Dict] = None,
    ) -> str:
        update_id = f"UPD-{uuid.uuid4().hex[:12]}"
        now = datetime.now(timezone.utc).isoformat()

        self.conn.execute("""
            INSERT INTO catalog_update_log (id, instrument_id, previous_version, new_version, change_type, change_summary, impact_assessment, detected_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            update_id, instrument_id, previous_version, new_version, change_type,
            change_summary, json.dumps(impact_assessment) if impact_assessment else None, now
        ))
        self.conn.commit()
        return update_id

    def get_pending_updates(self) -> List[Dict]:
        rows = self.conn.execute("""
            SELECT * FROM catalog_update_log WHERE reviewed_at IS NULL ORDER BY detected_at
        """).fetchall()
        return [dict(r) for r in rows]

    def mark_update_reviewed(self, update_id: str, reviewer: str, promoted: bool = False) -> None:
        now = datetime.now(timezone.utc).isoformat()
        if promoted:
            self.conn.execute(
                "UPDATE catalog_update_log SET reviewed_at = ?, reviewed_by = ?, promoted_at = ?, promoted_by = ? WHERE id = ?",
                (now, reviewer, now, reviewer, update_id)
            )
        else:
            self.conn.execute(
                "UPDATE catalog_update_log SET reviewed_at = ?, reviewed_by = ? WHERE id = ?",
                (now, reviewer, update_id)
            )
        self.conn.commit()

    # =========================================================================
    # ESTADÍSTICAS
    # =========================================================================

    def get_statistics(self) -> Dict[str, Any]:
        stats = {}

        # Jurisdicciones
        stats["jurisdictions"] = self.conn.execute("SELECT COUNT(*) as c FROM catalog_jurisdictions").fetchone()["c"]

        # Instrumentos por estado
        inst_rows = self.conn.execute("""
            SELECT status, COUNT(*) as c FROM catalog_instruments GROUP BY status
        """).fetchall()
        stats["instruments_by_status"] = {r["status"]: r["c"] for r in inst_rows}

        # Instrumentos por tipo
        type_rows = self.conn.execute("""
            SELECT type, COUNT(*) as c FROM catalog_instruments GROUP BY type
        """).fetchall()
        stats["instruments_by_type"] = {r["type"]: r["c"] for r in type_rows}

        # Requisitos
        stats["requirements_total"] = self.conn.execute("SELECT COUNT(*) as c FROM catalog_requirements").fetchone()["c"]

        req_crit = self.conn.execute("""
            SELECT criticality, COUNT(*) as c FROM catalog_requirements GROUP BY criticality
        """).fetchall()
        stats["requirements_by_criticality"] = {r["criticality"]: r["c"] for r in req_crit}

        req_impl = self.conn.execute("""
            SELECT implementation_status, COUNT(*) as c FROM catalog_requirements GROUP BY implementation_status
        """).fetchall()
        stats["requirements_by_implementation"] = {r["implementation_status"]: r["c"] for r in req_impl}

        # Reglas de aplicabilidad
        stats["applicability_rules"] = self.conn.execute("SELECT COUNT(*) as c FROM catalog_applicability_rules").fetchone()["c"]

        # Dependencias
        stats["dependencies"] = self.conn.execute("SELECT COUNT(*) as c FROM catalog_dependencies").fetchone()["c"]

        # Registro de actualizaciones
        stats["pending_updates"] = self.conn.execute("SELECT COUNT(*) as c FROM catalog_update_log WHERE reviewed_at IS NULL").fetchone()["c"]

        return stats