# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Pruebas del actualizador regulatorio."""

import unittest
import tempfile
import shutil
import sqlite3
from pathlib import Path
from datetime import datetime, timezone, timedelta

from norma.persistence.connection import (
    GlobalDatabase,
    close_all_databases,
)
from norma.catalog.service import CatalogService
from norma.catalog.loader import load_initial_catalog
from norma.updater.models import (
    UpdateSource,
    SourceType,
    UpdateCheckResult,
    UpdatePackage,
    InstrumentChange,
    RequirementChange,
    ChangeType,
    ChangeSeverity,
    UpdateReview,
    ScheduleFrequency,
    ScheduledJob,
)
from norma.updater.connectors import (
    BaseConnector,
    BOEConnector,
    EURLEXConnector,
    CCNCERTConnector,
    AEPDConnector,
    ConnectorRegistry,
    FetchResult,
)
from norma.updater.diff import (
    compute_text_diff,
    diff_instruments,
    diff_requirements,
    classify_changes,
    generate_change_summary,
)
from norma.updater.service import UpdaterService, create_default_sources
from norma.updater.scheduler import UpdateScheduler, ScheduleFrequency, ScheduledJob, create_default_scheduler


class TestUpdaterModels(unittest.TestCase):
    """Pruebas de los modelos de datos del actualizador."""

    def test_update_source_creation(self):
        source = UpdateSource(
            id="TEST",
            name="Test Source",
            type=SourceType.BOE,
            base_url="https://example.com",
            rate_limit_rps=1.0,
        )
        self.assertEqual(source.id, "TEST")
        self.assertEqual(source.type, SourceType.BOE)
        d = source.to_dict()
        self.assertEqual(d["type"], "BOE")

    def test_update_package_creation(self):
        pkg = UpdatePackage.create("BOE")
        self.assertTrue(pkg.id.startswith("UPD-"))
        self.assertEqual(pkg.source_id, "BOE")
        self.assertEqual(pkg.status, "PENDING_REVIEW")

        # Añade cambios
        inst_change = InstrumentChange(
            instrument_id="RD-311-2022",
            change_type=ChangeType.NEW_VERSION,
            severity=ChangeSeverity.HIGH,
            previous_version="1.0",
            new_version="1.1",
        )
        pkg.add_instrument_change(inst_change)

        req_change = RequirementChange(
            requirement_id="REQ-001",
            instrument_id="RD-311-2022",
            change_type=ChangeType.MODIFIED_REQUIREMENT,
            severity=ChangeSeverity.MEDIUM,
        )
        pkg.add_requirement_change(req_change)

        summary = pkg.get_summary()
        self.assertEqual(summary["total_instrument_changes"], 1)
        self.assertEqual(summary["total_requirement_changes"], 1)
        self.assertEqual(summary["by_severity_instrument"]["HIGH"], 1)

    def test_scheduled_job(self):
        job = ScheduledJob(
            source_id="BOE",
            frequency=ScheduleFrequency.DAILY,
        )
        next_run = job.calculate_next_run(datetime(2026, 12, 11, 10, 0, 0, tzinfo=timezone.utc))
        # Debe ser al día siguiente a las 3 de la mañana
        self.assertEqual(next_run.hour, 3)
        self.assertEqual(next_run.minute, 0)

        # Prueba la frecuencia personalizada
        job_custom = ScheduledJob(
            source_id="CUSTOM",
            frequency=ScheduleFrequency.CUSTOM,
            custom_interval_hours=6,
        )
        next_run = job_custom.calculate_next_run(datetime(2026, 12, 11, 10, 0, 0, tzinfo=timezone.utc))
        self.assertEqual(next_run, datetime(2026, 12, 11, 16, 0, 0, tzinfo=timezone.utc))


class TestConnectors(unittest.TestCase):
    """Pruebas de los conectores de fuentes."""

    def test_connector_registry(self):
        # Comprueba los conectores integrados
        self.assertEqual(ConnectorRegistry.get_connector(SourceType.BOE), BOEConnector)
        self.assertEqual(ConnectorRegistry.get_connector(SourceType.EURLEX), EURLEXConnector)
        self.assertEqual(ConnectorRegistry.get_connector(SourceType.CCNCERT), CCNCERTConnector)
        self.assertEqual(ConnectorRegistry.get_connector(SourceType.AEPD), AEPDConnector)

        # Comprueba el registro personalizado
        class CustomConnector(BaseConnector):
            def check_updates(self): pass
            def fetch_instrument(self, id): pass

        ConnectorRegistry.register(SourceType.CUSTOM, CustomConnector)
        self.assertEqual(ConnectorRegistry.get_connector(SourceType.CUSTOM), CustomConnector)

    def test_fetch_result(self):
        result = FetchResult(success=True, content="test", content_hash="abc123")
        self.assertTrue(result.success)
        self.assertEqual(result.content, "test")

        error_result = FetchResult(success=False, error="Connection failed")
        self.assertFalse(error_result.success)
        self.assertEqual(error_result.error, "Connection failed")


class TestDiff(unittest.TestCase):
    """Pruebas de las utilidades de diff."""

    def test_compute_text_diff(self):
        old = "line 1\nline 2\nline 3"
        new = "line 1\nline 2 modified\nline 3\nline 4"

        diff = compute_text_diff(old, new)

        # "line 2 modified" sustituye a "line 2": es un reemplazo, no una inserción
        self.assertTrue(any("line 2 modified" in c["new"] for c in diff.changed_lines))
        self.assertTrue(any("line 2" in c["old"] for c in diff.changed_lines))
        self.assertIn("line 4", diff.added_lines)
        self.assertTrue(diff.has_changes)

    def test_compute_text_diff_no_changes(self):
        old = "line 1\nline 2"
        new = "line 1\nline 2"

        diff = compute_text_diff(old, new)
        self.assertFalse(diff.has_changes)

    def test_diff_instruments_version_change(self):
        old = {"id": "TEST-001", "version": "1.0", "status": "IN_FORCE"}
        new = {"id": "TEST-001", "version": "1.1", "status": "IN_FORCE"}

        changes = diff_instruments(old, new)
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0].change_type, ChangeType.NEW_VERSION)
        self.assertEqual(changes[0].previous_version, "1.0")
        self.assertEqual(changes[0].new_version, "1.1")

    def test_diff_instruments_status_change(self):
        old = {"id": "TEST-001", "status": "IN_FORCE"}
        new = {"id": "TEST-001", "status": "REPEALED"}

        changes = diff_instruments(old, new)
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0].change_type, ChangeType.STATUS_CHANGE)
        self.assertEqual(changes[0].severity, ChangeSeverity.CRITICAL)

    def test_diff_instruments_date_change(self):
        old = {"id": "TEST-001", "application_date": "2026-01-01"}
        new = {"id": "TEST-001", "application_date": "2026-06-01"}

        changes = diff_instruments(old, new)
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0].change_type, ChangeType.DATE_CHANGE)

    def test_diff_requirements_new(self):
        old = []
        new = [{
            "id": "REQ-001",
            "instrument_id": "TEST-001",
            "article": "Art. 1",
            "operative_paraphrase": "New requirement",
            "criticality": "ALTA",
            "automatic_verifier": "verifier1",
        }]

        changes = diff_requirements(old, new)
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0].change_type, ChangeType.NEW_REQUIREMENT)
        self.assertEqual(changes[0].requirement_id, "REQ-001")

    def test_diff_requirements_removed(self):
        old = [{
            "id": "REQ-001",
            "instrument_id": "TEST-001",
            "article": "Art. 1",
            "operative_paraphrase": "Old requirement",
        }]
        new = []

        changes = diff_requirements(old, new)
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0].change_type, ChangeType.REMOVED_REQUIREMENT)
        self.assertEqual(changes[0].severity, ChangeSeverity.CRITICAL)

    def test_diff_requirements_modified(self):
        old = [{
            "id": "REQ-001",
            "instrument_id": "TEST-001",
            "article": "Art. 1",
            "operative_paraphrase": "Old text",
            "criticality": "MEDIA",
            "automatic_verifier": "old_verifier",
            "implementation_status": "SUPPORTED",
        }]
        new = [{
            "id": "REQ-001",
            "instrument_id": "TEST-001",
            "article": "Art. 1",
            "operative_paraphrase": "New text",
            "criticality": "ALTA",
            "automatic_verifier": "new_verifier",
            "implementation_status": "PARTIAL",
        }]

        changes = diff_requirements(old, new)
        # Debe detectar los cambios de texto, criticidad, verificador y estado
        self.assertGreaterEqual(len(changes), 3)

        # Comprueba la severidad del cambio de criticidad
        crit_changes = [c for c in changes if c.change_type == ChangeType.MODIFIED_REQUIREMENT and c.new_criticality == "ALTA"]
        self.assertEqual(len(crit_changes), 1)
        self.assertEqual(crit_changes[0].severity, ChangeSeverity.HIGH)

    def test_classify_changes(self):
        inst_changes = [
            InstrumentChange(instrument_id="I1", change_type=ChangeType.NEW_VERSION, severity=ChangeSeverity.HIGH),
            InstrumentChange(instrument_id="I2", change_type=ChangeType.STATUS_CHANGE, severity=ChangeSeverity.CRITICAL),
        ]
        req_changes = [
            RequirementChange(requirement_id="R1", instrument_id="I1", change_type=ChangeType.MODIFIED_REQUIREMENT, severity=ChangeSeverity.MEDIUM),
            RequirementChange(requirement_id="R2", instrument_id="I1", change_type=ChangeType.NEW_REQUIREMENT, severity=ChangeSeverity.HIGH),
        ]

        classification = classify_changes(inst_changes, req_changes)
        self.assertEqual(classification["instrument_changes"]["total"], 2)
        self.assertEqual(classification["requirement_changes"]["total"], 2)
        self.assertEqual(classification["critical_count"], 1)
        self.assertEqual(classification["high_count"], 2)

    def test_generate_change_summary(self):
        inst_changes = [
            InstrumentChange(instrument_id="RD-311-2022", change_type=ChangeType.NEW_VERSION, severity=ChangeSeverity.HIGH, description="Version 1.1"),
        ]
        req_changes = [
            RequirementChange(requirement_id="REQ-001", instrument_id="RD-311-2022", change_type=ChangeType.MODIFIED_REQUIREMENT, severity=ChangeSeverity.HIGH),
        ]

        summary = generate_change_summary(inst_changes, req_changes)
        self.assertIn("RD-311-2022", summary)
        self.assertIn("NEW_VERSION", summary)
        self.assertIn("ALTOS", summary)  # 2 de severidad alta


class TestUpdaterService(unittest.TestCase):
    """Pruebas de UpdaterService."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.global_db = GlobalDatabase(self.temp_dir / "global.db")
        self.global_db.initialize()

        self.updater_db_path = self.temp_dir / "updater.db"
        self.updater_db = sqlite3.connect(self.updater_db_path)
        self.updater_db.row_factory = sqlite3.Row

        self.service = UpdaterService(self.global_db.connect(), self.updater_db)

        # Carga el catálogo inicial
        self.catalog_service = CatalogService(self.global_db.connect())
        load_initial_catalog(self.catalog_service)

    def tearDown(self):
        close_all_databases()
        if self.updater_db:
            self.updater_db.close()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_register_source(self):
        source = UpdateSource(
            id="TEST",
            name="Test Source",
            type=SourceType.CUSTOM,
            base_url="https://example.com",
        )
        registered = self.service.register_source(source)
        self.assertEqual(registered.id, "TEST")

        loaded = self.service.get_source("TEST")
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.name, "Test Source")

    def test_list_sources(self):
        # Registra las fuentes por defecto
        for source in create_default_sources():
            self.service.register_source(source)

        sources = self.service.list_sources()
        self.assertEqual(len(sources), 4)

        enabled = self.service.list_sources(enabled_only=True)
        self.assertEqual(len(enabled), 4)

    def test_create_update_package(self):
        source = UpdateSource(id="TEST", name="Test", type=SourceType.CUSTOM, base_url="https://example.com")
        self.service.register_source(source)

        inst_change = InstrumentChange(
            instrument_id="RD-311-2022",
            change_type=ChangeType.NEW_VERSION,
            severity=ChangeSeverity.HIGH,
        )
        req_change = RequirementChange(
            requirement_id="REQ-001",
            instrument_id="RD-311-2022",
            change_type=ChangeType.MODIFIED_REQUIREMENT,
            severity=ChangeSeverity.MEDIUM,
        )

        pkg = self.service.create_update_package("TEST", [inst_change], [req_change])
        self.assertIsNotNone(pkg.id)
        self.assertEqual(pkg.source_id, "TEST")
        self.assertEqual(len(pkg.instrument_changes), 1)
        self.assertEqual(len(pkg.requirement_changes), 1)

        # Recupera el paquete
        loaded = self.service.get_package(pkg.id)
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.status, "PENDING_REVIEW")

    def test_review_package(self):
        source = UpdateSource(id="TEST", name="Test", type=SourceType.CUSTOM, base_url="https://example.com")
        self.service.register_source(source)

        pkg = self.service.create_update_package("TEST", [], [])

        # Aprueba
        review = self.service.review_package(pkg.id, "reviewer1", "APPROVED", "Looks good")
        self.assertEqual(review.decision, "APPROVED")

        loaded = self.service.get_package(pkg.id)
        self.assertEqual(loaded.status, "APPROVED")

    def test_review_package_reject(self):
        source = UpdateSource(id="TEST", name="Test", type=SourceType.CUSTOM, base_url="https://example.com")
        self.service.register_source(source)

        pkg = self.service.create_update_package("TEST", [], [])

        review = self.service.review_package(pkg.id, "reviewer1", "REJECTED", "Not needed")
        self.assertEqual(review.decision, "REJECTED")

        loaded = self.service.get_package(pkg.id)
        self.assertEqual(loaded.status, "REJECTED")

    def test_package_summary(self):
        source = UpdateSource(id="TEST", name="Test", type=SourceType.CUSTOM, base_url="https://example.com")
        self.service.register_source(source)

        inst_change = InstrumentChange(
            instrument_id="RD-311-2022",
            change_type=ChangeType.NEW_VERSION,
            severity=ChangeSeverity.HIGH,
            description="Version 1.1",
        )
        pkg = self.service.create_update_package("TEST", [inst_change], [])

        summary = self.service.get_package_summary(pkg.id)
        self.assertIn("change_summary_text", summary)
        self.assertIn("RD-311-2022", summary["change_summary_text"])


class TestScheduler(unittest.TestCase):
    """Pruebas de UpdateScheduler."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.global_db = GlobalDatabase(self.temp_dir / "global.db")
        self.global_db.initialize()

        self.updater_db_path = self.temp_dir / "updater.db"
        self.updater_db = sqlite3.connect(self.updater_db_path)
        self.updater_db.row_factory = sqlite3.Row

        self.service = UpdaterService(self.global_db.connect(), self.updater_db)

    def tearDown(self):
        close_all_databases()
        if self.updater_db:
            self.updater_db.close()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_scheduler_job_management(self):
        scheduler = UpdateScheduler(self.service)

        # Añade la tarea
        job = scheduler.add_job("BOE", ScheduleFrequency.DAILY)
        self.assertEqual(job.source_id, "BOE")
        self.assertEqual(job.frequency, ScheduleFrequency.DAILY)

        # Obtiene la tarea
        retrieved = scheduler.get_job("BOE")
        self.assertIsNotNone(retrieved)

        # Lista las tareas
        jobs = scheduler.list_jobs()
        self.assertEqual(len(jobs), 1)

        # Deshabilita y habilita
        self.assertTrue(scheduler.disable_job("BOE"))
        self.assertFalse(scheduler.get_job("BOE").enabled)
        self.assertTrue(scheduler.enable_job("BOE"))
        self.assertTrue(scheduler.get_job("BOE").enabled)

        # Elimina
        self.assertTrue(scheduler.remove_job("BOE"))
        self.assertIsNone(scheduler.get_job("BOE"))

    def test_scheduled_job_next_run(self):
        base = datetime(2026, 12, 11, 10, 0, 0, tzinfo=timezone.utc)

        # Diaria
        job = ScheduledJob(source_id="TEST", frequency=ScheduleFrequency.DAILY)
        next_run = job.calculate_next_run(base)
        self.assertEqual(next_run.hour, 3)

        # Semanal (lunes)
        job = ScheduledJob(source_id="TEST", frequency=ScheduleFrequency.WEEKLY)
        next_run = job.calculate_next_run(base)
        self.assertEqual(next_run.weekday(), 0)  # Lunes
        self.assertEqual(next_run.hour, 3)

        # Personalizada
        job = ScheduledJob(source_id="TEST", frequency=ScheduleFrequency.CUSTOM, custom_interval_hours=6)
        next_run = job.calculate_next_run(base)
        self.assertEqual(next_run, base + timedelta(hours=6))

    def test_scheduler_callbacks(self):
        scheduler = UpdateScheduler(self.service)
        results = []

        def callback(source_id, result):
            results.append((source_id, result))

        scheduler.add_callback(callback)

        # Añade la tarea y ejecútala manualmente
        scheduler.add_job("BOE", ScheduleFrequency.DAILY)

        # Ejecución manual (fallará al no haber conector real, pero la retrollamada debería invocarse)
        # No se puede probar la ejecución completa sin simulaciones; solo comprueba el registro de retrollamadas
        self.assertEqual(len(scheduler._callbacks), 1)

    def test_create_default_scheduler(self):
        scheduler = create_default_scheduler(self.service)
        jobs = scheduler.list_jobs()

        # Debe tener 4 tareas por defecto
        source_ids = {j.source_id for j in jobs}
        self.assertEqual(source_ids, {"BOE", "EURLEX", "CCNCERT", "AEPD"})


class TestDefaultSources(unittest.TestCase):
    """Pruebas de la creación de fuentes por defecto."""

    def test_create_default_sources(self):
        sources = create_default_sources()
        self.assertEqual(len(sources), 4)

        source_ids = {s.id for s in sources}
        self.assertEqual(source_ids, {"BOE", "EURLEX", "CCNCERT", "AEPD"})

        # Comprueba los tipos
        boe = next(s for s in sources if s.id == "BOE")
        self.assertEqual(boe.type, SourceType.BOE)
        self.assertIn("seguridad", boe.config.get("keywords", []))

        eurlex = next(s for s in sources if s.id == "EURLEX")
        self.assertEqual(eurlex.type, SourceType.EURLEX)
        self.assertIn("32024R1689", eurlex.config.get("celex_ids", []))


if __name__ == "__main__":
    unittest.main()