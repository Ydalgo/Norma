# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Servicio de actualización: orquesta el proceso de actualización regulatoria."""

from __future__ import annotations
import json
import uuid
import sqlite3
import threading
from dataclasses import asdict
from datetime import datetime, timezone
from typing import List, Dict, Optional, Any

from .models import (
    UpdateSource,
    UpdateCheckResult,
    UpdatePackage,
    UpdateReview,
    InstrumentChange,
    RequirementChange,
    ChangeType,
    ChangeSeverity,
    SourceType,
)
from .connectors import ConnectorRegistry
from .diff import (
    diff_instruments,
    diff_requirements,
    classify_changes,
    generate_change_summary,
)
from norma.catalog.service import CatalogService


class UpdaterService:
    """Servicio para gestionar las actualizaciones regulatorias."""

    def __init__(self, catalog_db: sqlite3.Connection, updater_db: sqlite3.Connection):
        self.catalog_db = catalog_db
        self.updater_db = updater_db
        self.catalog_service = CatalogService(catalog_db)
        self._init_updater_schema()
        self._lock = threading.Lock()

    def _init_updater_schema(self) -> None:
        """Inicializa las tablas específicas del actualizador."""
        self.updater_db.executescript("""
            CREATE TABLE IF NOT EXISTS update_sources (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                type TEXT NOT NULL,
                base_url TEXT NOT NULL,
                auth_config TEXT,
                rate_limit_rps REAL DEFAULT 1.0,
                headers TEXT,
                config TEXT,
                enabled INTEGER DEFAULT 1,
                last_checked TEXT,
                last_updated TEXT
            );

            CREATE TABLE IF NOT EXISTS update_packages (
                id TEXT PRIMARY KEY,
                source_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                instrument_changes TEXT NOT NULL,  -- JSON
                requirement_changes TEXT NOT NULL, -- JSON
                affected_instruments TEXT NOT NULL, -- JSON
                affected_requirements TEXT NOT NULL, -- JSON
                status TEXT NOT NULL DEFAULT 'PENDING_REVIEW',
                reviewed_at TEXT,
                reviewed_by TEXT,
                review_notes TEXT,
                FOREIGN KEY (source_id) REFERENCES update_sources(id)
            );

            CREATE TABLE IF NOT EXISTS update_reviews (
                id TEXT PRIMARY KEY,
                package_id TEXT NOT NULL,
                reviewer TEXT NOT NULL,
                decision TEXT NOT NULL,
                notes TEXT,
                reviewed_at TEXT NOT NULL,
                approved_changes TEXT,
                rejected_changes TEXT,
                FOREIGN KEY (package_id) REFERENCES update_packages(id)
            );

            CREATE TABLE IF NOT EXISTS update_check_log (
                id TEXT PRIMARY KEY,
                source_id TEXT NOT NULL,
                checked_at TEXT NOT NULL,
                has_updates INTEGER NOT NULL,
                new_instruments TEXT,
                updated_instruments TEXT,
                error TEXT,
                raw_response_hash TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_packages_status ON update_packages(status);
            CREATE INDEX IF NOT EXISTS idx_packages_source ON update_packages(source_id);
            CREATE INDEX IF NOT EXISTS idx_reviews_package ON update_reviews(package_id);
            CREATE INDEX IF NOT EXISTS idx_check_log_source ON update_check_log(source_id);
        """)
        self.updater_db.commit()

    # =========================================================================
    # GESTIÓN DE FUENTES
    # =========================================================================

    def register_source(self, source: UpdateSource) -> UpdateSource:
        """Registra una fuente de actualización nueva."""
        self.updater_db.execute("""
            INSERT OR REPLACE INTO update_sources (
                id, name, type, base_url, auth_config, rate_limit_rps,
                headers, config, enabled, last_checked, last_updated
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            source.id, source.name, source.type.value, source.base_url,
            json.dumps(source.auth_config), source.rate_limit_rps,
            json.dumps(source.headers), json.dumps(source.config),
            int(source.enabled), source.last_checked, source.last_updated
        ))
        self.updater_db.commit()
        return source

    def get_source(self, source_id: str) -> Optional[UpdateSource]:
        """Obtiene una fuente de actualización por su identificador."""
        row = self.updater_db.execute(
            "SELECT * FROM update_sources WHERE id = ?", (source_id,)
        ).fetchone()
        if not row:
            return None
        return UpdateSource(
            id=row["id"],
            name=row["name"],
            type=SourceType(row["type"]),
            base_url=row["base_url"],
            auth_config=json.loads(row["auth_config"] or "{}"),
            rate_limit_rps=row["rate_limit_rps"],
            headers=json.loads(row["headers"] or "{}"),
            config=json.loads(row["config"] or "{}"),
            enabled=bool(row["enabled"]),
            last_checked=row["last_checked"],
            last_updated=row["last_updated"],
        )

    def list_sources(self, enabled_only: bool = False) -> List[UpdateSource]:
        """Lista todas las fuentes registradas."""
        sql = "SELECT * FROM update_sources"
        if enabled_only:
            sql += " WHERE enabled = 1"
        rows = self.updater_db.execute(sql).fetchall()
        return [UpdateSource(
            id=row["id"],
            name=row["name"],
            type=SourceType(row["type"]),
            base_url=row["base_url"],
            auth_config=json.loads(row["auth_config"] or "{}"),
            rate_limit_rps=row["rate_limit_rps"],
            headers=json.loads(row["headers"] or "{}"),
            config=json.loads(row["config"] or "{}"),
            enabled=bool(row["enabled"]),
            last_checked=row["last_checked"],
            last_updated=row["last_updated"],
        ) for row in rows]

    def update_source_timestamp(self, source_id: str, field: str) -> None:
        """Actualiza la marca de tiempo de la fuente (last_checked o last_updated)."""
        now = datetime.now(timezone.utc).isoformat()
        self.updater_db.execute(
            f"UPDATE update_sources SET {field} = ? WHERE id = ?",
            (now, source_id)
        )
        self.updater_db.commit()

    # =========================================================================
    # COMPROBACIÓN DE ACTUALIZACIONES
    # =========================================================================

    def check_source(self, source_id: str) -> UpdateCheckResult:
        """Comprueba actualizaciones en una fuente concreta."""
        source = self.get_source(source_id)
        if not source:
            raise ValueError(f"Fuente no encontrada: {source_id}")

        if not source.enabled:
            return UpdateCheckResult(
                source_id=source_id,
                checked_at=datetime.now(timezone.utc).isoformat(),
                has_updates=False,
                error="Fuente deshabilitada",
            )

        connector = ConnectorRegistry.create_connector(source)
        result = connector.check_updates()

        # Registra la comprobación
        self._log_check(result)

        # Actualiza la marca de tiempo de la última comprobación
        self.update_source_timestamp(source_id, "last_checked")

        return result

    def check_all_sources(self) -> List[UpdateCheckResult]:
        """Comprueba actualizaciones en todas las fuentes habilitadas."""
        results = []
        for source in self.list_sources(enabled_only=True):
            result = self.check_source(source.id)
            results.append(result)
        return results

    def _log_check(self, result: UpdateCheckResult) -> None:
        """Registra el resultado de una comprobación de actualizaciones."""
        check_id = f"CHK-{uuid.uuid4().hex[:12]}"
        self.updater_db.execute("""
            INSERT INTO update_check_log (
                id, source_id, checked_at, has_updates,
                new_instruments, updated_instruments, error, raw_response_hash
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            check_id, result.source_id, result.checked_at,
            int(result.has_updates),
            json.dumps(result.new_instruments),
            json.dumps(result.updated_instruments),
            result.error,
            result.raw_response_hash,
        ))
        self.updater_db.commit()

    # =========================================================================
    # CREACIÓN DE PAQUETES DE ACTUALIZACIÓN
    # =========================================================================

    def create_update_package(
        self,
        source_id: str,
        instrument_changes: List[InstrumentChange],
        requirement_changes: List[RequirementChange],
    ) -> UpdatePackage:
        """Crea un paquete de actualización a partir de los cambios detectados."""
        pkg = UpdatePackage.create(source_id)

        for c in instrument_changes:
            pkg.add_instrument_change(c)
        for c in requirement_changes:
            pkg.add_requirement_change(c)

        # Almacena el paquete
        self.updater_db.execute("""
            INSERT INTO update_packages (
                id, source_id, created_at,
                instrument_changes, requirement_changes,
                affected_instruments, affected_requirements,
                status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            pkg.id, pkg.source_id, pkg.created_at,
            json.dumps([c.to_dict() for c in pkg.instrument_changes]),
            json.dumps([c.to_dict() for c in pkg.requirement_changes]),
            json.dumps(pkg.affected_instruments),
            json.dumps(pkg.affected_requirements),
            pkg.status,
        ))
        self.updater_db.commit()

        return pkg

    def detect_changes_from_source(self, source_id: str) -> Optional[UpdatePackage]:
        """Detecta cambios en una fuente y crea el paquete de actualización."""
        source = self.get_source(source_id)
        if not source:
            return None

        connector = ConnectorRegistry.create_connector(source)

        # Obtendría los instrumentos actuales de la fuente
        # Esta es una versión simplificada; la implementación real:
        # 1. Obtendría la lista de identificadores de instrumentos relevantes de la fuente
        # 2. Obtendría cada uno de ellos
        # 3. Los compararía con el catálogo

        # Por ahora, devuelve None (pendiente de implementar)
        return None

    # =========================================================================
    # REVISIÓN Y APROBACIÓN DE PAQUETES
    # =========================================================================

    def get_package(self, package_id: str) -> Optional[UpdatePackage]:
        """Obtiene un paquete de actualización por su identificador."""
        row = self.updater_db.execute(
            "SELECT * FROM update_packages WHERE id = ?", (package_id,)
        ).fetchone()
        if not row:
            return None

        # Reconvierte las enumeraciones de cadena en objetos de enumeración
        def convert_instrument_change(c: dict) -> InstrumentChange:
            c = c.copy()
            c["change_type"] = ChangeType(c["change_type"])
            c["severity"] = ChangeSeverity(c["severity"])
            return InstrumentChange(**c)

        def convert_requirement_change(c: dict) -> RequirementChange:
            c = c.copy()
            c["change_type"] = ChangeType(c["change_type"])
            c["severity"] = ChangeSeverity(c["severity"])
            return RequirementChange(**c)

        return UpdatePackage(
            id=row["id"],
            source_id=row["source_id"],
            created_at=row["created_at"],
            instrument_changes=[convert_instrument_change(c) for c in json.loads(row["instrument_changes"])],
            requirement_changes=[convert_requirement_change(c) for c in json.loads(row["requirement_changes"])],
            affected_instruments=json.loads(row["affected_instruments"]),
            affected_requirements=json.loads(row["affected_requirements"]),
            status=row["status"],
            reviewed_at=row["reviewed_at"],
            reviewed_by=row["reviewed_by"],
            review_notes=row["review_notes"],
        )

    def list_packages(self, status: Optional[str] = None) -> List[UpdatePackage]:
        """Lista los paquetes de actualización, con filtro opcional por estado."""
        sql = "SELECT * FROM update_packages"
        params = []
        if status:
            sql += " WHERE status = ?"
            params.append(status)
        sql += " ORDER BY created_at DESC"

        def convert_instrument_change(c: dict) -> InstrumentChange:
            c = c.copy()
            c["change_type"] = ChangeType(c["change_type"])
            c["severity"] = ChangeSeverity(c["severity"])
            return InstrumentChange(**c)

        def convert_requirement_change(c: dict) -> RequirementChange:
            c = c.copy()
            c["change_type"] = ChangeType(c["change_type"])
            c["severity"] = ChangeSeverity(c["severity"])
            return RequirementChange(**c)

        rows = self.updater_db.execute(sql, tuple(params)).fetchall()
        return [UpdatePackage(
            id=row["id"],
            source_id=row["source_id"],
            created_at=row["created_at"],
            instrument_changes=[convert_instrument_change(c) for c in json.loads(row["instrument_changes"])],
            requirement_changes=[convert_requirement_change(c) for c in json.loads(row["requirement_changes"])],
            affected_instruments=json.loads(row["affected_instruments"]),
            affected_requirements=json.loads(row["affected_requirements"]),
            status=row["status"],
            reviewed_at=row["reviewed_at"],
            reviewed_by=row["reviewed_by"],
            review_notes=row["review_notes"],
        ) for row in rows]

    def review_package(
        self,
        package_id: str,
        reviewer: str,
        decision: str,  # APPROVED, REJECTED, NEEDS_MORE_INFO
        notes: str = "",
        approved_changes: Optional[List[str]] = None,
        rejected_changes: Optional[List[str]] = None,
    ) -> UpdateReview:
        """Registra la revisión humana de un paquete de actualización."""
        pkg = self.get_package(package_id)
        if not pkg:
            raise ValueError(f"Paquete no encontrado: {package_id}")

        now = datetime.now(timezone.utc).isoformat()

        review = UpdateReview(
            package_id=package_id,
            reviewer=reviewer,
            decision=decision,
            notes=notes,
            reviewed_at=now,
            approved_changes=approved_changes or [],
            rejected_changes=rejected_changes or [],
        )

        # Actualiza el estado del paquete
        new_status = "REJECTED" if decision == "REJECTED" else "APPROVED"
        if decision == "NEEDS_MORE_INFO":
            new_status = "PENDING_REVIEW"

        self.updater_db.execute("""
            UPDATE update_packages
            SET status = ?, reviewed_at = ?, reviewed_by = ?, review_notes = ?
            WHERE id = ?
        """, (new_status, now, reviewer, notes, package_id))

        # Registra la revisión
        review_id = f"REV-{uuid.uuid4().hex[:12]}"
        self.updater_db.execute("""
            INSERT INTO update_reviews (
                id, package_id, reviewer, decision, notes,
                reviewed_at, approved_changes, rejected_changes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            review_id, package_id, reviewer, decision, notes, now,
            json.dumps(approved_changes or []),
            json.dumps(rejected_changes or []),
        ))
        self.updater_db.commit()

        return review

    def get_package_summary(self, package_id: str) -> Dict[str, Any]:
        """Obtiene un resumen legible de los cambios del paquete."""
        pkg = self.get_package(package_id)
        if not pkg:
            return {}

        summary = pkg.get_summary()
        summary["change_summary_text"] = generate_change_summary(
            pkg.instrument_changes,
            pkg.requirement_changes,
        )
        return summary

    # =========================================================================
    # APLICACIÓN DE CAMBIOS APROBADOS
    # =========================================================================

    def apply_package(self, package_id: str, apply_by: str) -> Dict[str, Any]:
        """Aplica al catálogo un paquete de actualización aprobado."""
        pkg = self.get_package(package_id)
        if not pkg:
            raise ValueError(f"Paquete no encontrado: {package_id}")

        if pkg.status != "APPROVED":
            raise ValueError(f"El paquete no está aprobado: {pkg.status}")

        results = {
            "instruments_updated": 0,
            "requirements_updated": 0,
            "errors": [],
        }

        # Aplica los cambios de instrumentos
        for change in pkg.instrument_changes:
            try:
                self._apply_instrument_change(change)
                results["instruments_updated"] += 1
            except Exception as e:
                results["errors"].append(f"Instrumento {change.instrument_id}: {e}")

        # Aplica los cambios de requisitos
        for change in pkg.requirement_changes:
            try:
                self._apply_requirement_change(change)
                results["requirements_updated"] += 1
            except Exception as e:
                results["errors"].append(f"Requisito {change.requirement_id}: {e}")

        # Marca el paquete como aplicado
        self.updater_db.execute("""
            UPDATE update_packages SET status = 'APPLIED' WHERE id = ?
        """, (package_id,))
        self.updater_db.commit()

        # Invalida la caché del motor del catálogo
        self.catalog_service.invalidate_engine_cache()

        return results

    def _apply_instrument_change(self, change: InstrumentChange) -> None:
        """Aplica un cambio de instrumento al catálogo."""
        # La implementación depende del tipo de cambio
        if change.change_type == ChangeType.NEW_INSTRUMENT:
            # Crearía el instrumento nuevo
            pass
        elif change.change_type == ChangeType.NEW_VERSION:
            # Actualiza la versión
            self.catalog_service.conn.execute("""
                UPDATE catalog_instruments SET version = ?, updated_at = ?
                WHERE id = ?
            """, (change.new_version, datetime.now(timezone.utc).isoformat(), change.instrument_id))
        elif change.change_type == ChangeType.STATUS_CHANGE:
            # Actualiza el estado
            self.catalog_service.conn.execute("""
                UPDATE catalog_instruments SET status = ?, updated_at = ?
                WHERE id = ?
            """, (change.new_version, datetime.now(timezone.utc).isoformat(), change.instrument_id))
        elif change.change_type == ChangeType.DATE_CHANGE:
            # Actualizaría el campo de fecha concreto
            pass

        self.catalog_service.conn.commit()

    def _apply_requirement_change(self, change: RequirementChange) -> None:
        """Aplica un cambio de requisito al catálogo."""
        if change.change_type == ChangeType.NEW_REQUIREMENT:
            # Crearía el requisito nuevo (necesitaría los datos completos)
            pass
        elif change.change_type == ChangeType.MODIFIED_REQUIREMENT:
            # Actualiza los campos modificados
            updates = []
            params = []
            if change.new_text is not None:
                updates.append("operative_paraphrase = ?")
                params.append(change.new_text)
            if change.new_criticality is not None:
                updates.append("criticality = ?")
                params.append(change.new_criticality)
            if change.new_verifier is not None:
                updates.append("automatic_verifier = ?")
                params.append(change.new_verifier)

            if updates:
                updates.append("updated_at = ?")
                params.append(datetime.now(timezone.utc).isoformat())
                params.append(change.requirement_id)
                self.catalog_service.conn.execute(f"""
                    UPDATE catalog_requirements SET {", ".join(updates)} WHERE id = ?
                """, params)

        elif change.change_type == ChangeType.REMOVED_REQUIREMENT:
            # Borrado lógico o marcado como eliminado
            self.catalog_service.conn.execute("""
                UPDATE catalog_requirements SET implementation_status = 'REMOVED', updated_at = ?
                WHERE id = ?
            """, (datetime.now(timezone.utc).isoformat(), change.requirement_id))

        self.catalog_service.conn.commit()


def create_default_sources() -> List[UpdateSource]:
    """Crea las fuentes de actualización por defecto para España y la UE."""
    return [
        UpdateSource(
            id="BOE",
            name="Boletín Oficial del Estado",
            type=SourceType.BOE,
            base_url="https://www.boe.es",
            rate_limit_rps=0.5,
            config={"keywords": ["seguridad", "ciberseguridad", "inteligencia artificial", "protección datos"]},
        ),
        UpdateSource(
            id="EURLEX",
            name="EUR-Lex (Derecho de la UE)",
            type=SourceType.EURLEX,
            base_url="https://eur-lex.europa.eu",
            rate_limit_rps=0.5,
            config={"celex_ids": ["32024R1689", "32016R0679", "32022L2555", "32024R2847"]},
        ),
        UpdateSource(
            id="CCNCERT",
            name="Guías del CCN-CERT",
            type=SourceType.CCNCERT,
            base_url="https://www.ccn-cert.cni.es",
            rate_limit_rps=0.2,
            config={"guide_ids": ["803", "804", "805", "806"]},
        ),
        UpdateSource(
            id="AEPD",
            name="Directrices de la AEPD",
            type=SourceType.AEPD,
            base_url="https://www.aepd.es",
            rate_limit_rps=0.2,
            config={},
        ),
    ]
