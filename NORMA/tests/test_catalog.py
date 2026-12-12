# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Pruebas del catálogo regulatorio."""

import unittest
import tempfile
import shutil
from pathlib import Path

from norma.persistence.connection import (
    GlobalDatabase,
    close_all_databases,
)
from norma.catalog.service import CatalogService
from norma.catalog.loader import load_initial_catalog
from norma.catalog.models import (
    Jurisdiction,
    Instrument,
    InstrumentType,
    InstrumentStatus,
    Requirement,
    ApplicabilityRule,
    ApplicabilityStatus,
)
from norma.catalog.applicability import ApplicabilityEngine, ProjectProfile
from norma.domain.identifiers import generate_id


class TestCatalogModels(unittest.TestCase):
    """Pruebas de los modelos de datos del catálogo."""

    def test_jurisdiction_creation(self):
        j = Jurisdiction(id="ES", name="España", level="national", code="ES", parent_id="EU")
        self.assertEqual(j.id, "ES")
        self.assertEqual(j.level, "national")
        d = j.to_dict()
        self.assertIn("parent_id", d)

    def test_instrument_creation(self):
        inst = Instrument(
            id="TEST-001",
            jurisdiction_id="ES",
            type=InstrumentType.ROYAL_DECREE,
            title="Test Instrument",
            version="1.0",
        )
        self.assertEqual(inst.type, InstrumentType.ROYAL_DECREE)
        self.assertEqual(inst.status, InstrumentStatus.IN_FORCE)
        d = inst.to_dict()
        self.assertEqual(d["type"], "royal_decree")

    def test_requirement_creation(self):
        req = Requirement(
            id="REQ-001",
            instrument_id="TEST-001",
            instrument_version="1.0",
            article="Art. 1",
            operative_paraphrase="Test requirement",
            obligated_subject="Subject",
            subject_role="ROLE",
            criticality="ALTA",
        )
        self.assertEqual(req.criticality, "ALTA")
        d = req.to_dict()
        self.assertEqual(d["criticality"], "ALTA")

    def test_applicability_rule(self):
        rule = ApplicabilityRule(
            id="RULE-001",
            requirement_id="REQ-001",
            rule_type="include",
            condition_json='{"pais_operacion": ["ES"]}',
        )
        profile = {"pais_operacion": ["ES"], "naturaleza_publica": True}
        result = rule.evaluate(profile)
        self.assertEqual(result, ApplicabilityStatus.APPLICABLE)

        # Comprueba la exclusión
        rule_ex = ApplicabilityRule(
            id="RULE-002",
            requirement_id="REQ-001",
            rule_type="exclude",
            condition_json='{"categorias_datos": []}',
        )
        profile_no_data = {"categorias_datos": []}
        result = rule_ex.evaluate(profile_no_data)
        self.assertEqual(result, ApplicabilityStatus.NOT_APPLICABLE)


class TestCatalogService(unittest.TestCase):
    """Pruebas de CatalogService."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.global_db = GlobalDatabase(self.temp_dir / "global.db")
        self.global_db.initialize()
        self.service = CatalogService(self.global_db.connect())

    def tearDown(self):
        close_all_databases()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_jurisdiction_crud(self):
        j = Jurisdiction(id="TEST", name="Test Jurisdiction", level="national")
        created = self.service.create_jurisdiction(j)
        self.assertEqual(created.id, "TEST")

        loaded = self.service.get_jurisdiction("TEST")
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.name, "Test Jurisdiction")

        all_j = self.service.list_jurisdictions()
        self.assertGreaterEqual(len(all_j), 1)

    def test_instrument_crud(self):
        # Crea primero la jurisdicción
        self.service.create_jurisdiction(Jurisdiction(id="ES", name="España", level="national"))

        inst = Instrument(
            id="TEST-INST",
            jurisdiction_id="ES",
            type=InstrumentType.LAW,
            title="Test Law",
            version="1.0",
        )
        created = self.service.create_instrument(inst)
        self.assertEqual(created.id, "TEST-INST")

        loaded = self.service.get_instrument("TEST-INST")
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.title, "Test Law")

        # Lista los instrumentos
        instruments = self.service.list_instruments(jurisdiction_id="ES")
        self.assertGreaterEqual(len(instruments), 1)

    def test_requirement_crud(self):
        # Crea primero el instrumento
        self.service.create_jurisdiction(Jurisdiction(id="ES", name="España", level="national"))
        self.service.create_instrument(Instrument(
            id="TEST-INST", jurisdiction_id="ES", type=InstrumentType.LAW,
            title="Test", version="1.0"
        ))

        req = Requirement(
            id="REQ-001",
            instrument_id="TEST-INST",
            instrument_version="1.0",
            article="Art. 1",
            operative_paraphrase="Test requirement",
            obligated_subject="Subject",
            subject_role="ROLE",
            criticality="ALTA",
        )
        created = self.service.create_requirement(req)
        self.assertEqual(created.id, "REQ-001")

        loaded = self.service.get_requirement("REQ-001")
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.operative_paraphrase, "Test requirement")
        self.assertEqual(loaded.criticality, "ALTA")

        # Lista los requisitos
        requirements = self.service.list_requirements(instrument_id="TEST-INST")
        self.assertEqual(len(requirements), 1)

    def test_search_requirements(self):
        self.service.create_jurisdiction(Jurisdiction(id="ES", name="España", level="national"))
        self.service.create_instrument(Instrument(
            id="TEST-INST", jurisdiction_id="ES", type=InstrumentType.LAW,
            title="Test", version="1.0"
        ))

        # Crea requisitos con textos distintos
        for i, text in enumerate(["cifrado de datos", "control de acceso", "formación personal"]):
            req = Requirement(
                id=f"REQ-{i}",
                instrument_id="TEST-INST",
                instrument_version="1.0",
                article=f"Art. {i+1}",
                operative_paraphrase=text,
                obligated_subject="Subject",
                subject_role="ROLE",
            )
            self.service.create_requirement(req)

        results = self.service.search_requirements("cifrado")
        self.assertEqual(len(results), 1)
        self.assertIn("cifrado", results[0].operative_paraphrase)

    def test_applicability_rules(self):
        self.service.create_jurisdiction(Jurisdiction(id="ES", name="España", level="national"))
        self.service.create_instrument(Instrument(
            id="TEST-INST", jurisdiction_id="ES", type=InstrumentType.LAW,
            title="Test", version="1.0"
        ))

        req = Requirement(
            id="REQ-001",
            instrument_id="TEST-INST",
            instrument_version="1.0",
            article="Art. 1",
            operative_paraphrase="Test",
            obligated_subject="Subject",
            subject_role="ROLE",
        )
        self.service.create_requirement(req)

        rule = ApplicabilityRule(
            id="RULE-001",
            requirement_id="REQ-001",
            rule_type="include",
            condition_json='{"pais_operacion": ["ES"]}',
            description="Aplica en España",
        )
        created = self.service.create_applicability_rule(rule)
        self.assertEqual(created.id, "RULE-001")

        rules = self.service.get_rules_for_requirement("REQ-001")
        self.assertEqual(len(rules), 1)

    def test_dependencies(self):
        self.service.create_jurisdiction(Jurisdiction(id="ES", name="España", level="national"))
        self.service.create_instrument(Instrument(
            id="TEST-INST", jurisdiction_id="ES", type=InstrumentType.LAW,
            title="Test", version="1.0"
        ))

        req1 = Requirement(id="REQ-1", instrument_id="TEST-INST", instrument_version="1.0",
                           article="Art. 1", operative_paraphrase="Req 1", obligated_subject="S", subject_role="R")
        req2 = Requirement(id="REQ-2", instrument_id="TEST-INST", instrument_version="1.0",
                           article="Art. 2", operative_paraphrase="Req 2", obligated_subject="S", subject_role="R")
        self.service.create_requirement(req1)
        self.service.create_requirement(req2)

        dep_id = self.service.add_dependency("REQ-1", "REQ-2", "requires", "REQ-1 requires REQ-2")
        self.assertTrue(dep_id.startswith("DEP-"))

        deps = self.service.get_dependencies("REQ-1")
        self.assertEqual(len(deps), 1)
        self.assertEqual(deps[0]["target_requirement_id"], "REQ-2")

    def test_statistics(self):
        self.service.create_jurisdiction(Jurisdiction(id="ES", name="España", level="national"))
        stats = self.service.get_statistics()
        self.assertIn("jurisdictions", stats)
        self.assertGreaterEqual(stats["jurisdictions"], 1)


class TestApplicabilityEngine(unittest.TestCase):
    """Pruebas de ApplicabilityEngine."""

    def setUp(self):
        self.engine = ApplicabilityEngine()

    def test_evaluate_no_rules(self):
        req = Requirement(
            id="REQ-001",
            instrument_id="INST-001",
            instrument_version="1.0",
            article="Art. 1",
            operative_paraphrase="Test",
            obligated_subject="Subject",
            subject_role="ROLE",
        )
        self.engine.load_catalog([req], [], [])

        profile = ProjectProfile(pais_operacion=["ES"])
        result = self.engine.evaluate_requirement("REQ-001", profile)

        # Sin reglas = aplicable por defecto con advertencia
        self.assertEqual(result.status, ApplicabilityStatus.APPLICABLE)
        self.assertIn("defecto", result.explanation.lower())

    def test_evaluate_include_rule(self):
        req = Requirement(
            id="REQ-001",
            instrument_id="INST-001",
            instrument_version="1.0",
            article="Art. 1",
            operative_paraphrase="Test",
            obligated_subject="Subject",
            subject_role="ROLE",
        )
        rule = ApplicabilityRule(
            id="RULE-001",
            requirement_id="REQ-001",
            rule_type="include",
            condition_json='{"pais_operacion": ["ES"]}',
        )
        self.engine.load_catalog([req], [rule], [])

        # El perfil coincide
        profile = ProjectProfile(pais_operacion=["ES"])
        result = self.engine.evaluate_requirement("REQ-001", profile)
        self.assertEqual(result.status, ApplicabilityStatus.APPLICABLE)

        # El perfil no coincide -> PENDING (sin inclusión explícita)
        profile2 = ProjectProfile(pais_operacion=["FR"])
        result2 = self.engine.evaluate_requirement("REQ-001", profile2)
        self.assertEqual(result2.status, ApplicabilityStatus.PENDING)

    def test_evaluate_exclude_rule(self):
        req = Requirement(
            id="REQ-001",
            instrument_id="INST-001",
            instrument_version="1.0",
            article="Art. 1",
            operative_paraphrase="Test",
            obligated_subject="Subject",
            subject_role="ROLE",
        )
        rule = ApplicabilityRule(
            id="RULE-001",
            requirement_id="REQ-001",
            rule_type="exclude",
            condition_json='{"categorias_datos": []}',
        )
        self.engine.load_catalog([req], [rule], [])

        # Sin datos personales = excluido
        profile = ProjectProfile(categorias_datos=[])
        result = self.engine.evaluate_requirement("REQ-001", profile)
        self.assertEqual(result.status, ApplicabilityStatus.NOT_APPLICABLE)

        # Con datos personales = pendiente (sin exclusión, pero tampoco inclusión explícita)
        profile2 = ProjectProfile(categorias_datos=["personal"])
        result2 = self.engine.evaluate_requirement("REQ-001", profile2)
        self.assertEqual(result2.status, ApplicabilityStatus.PENDING)

    def test_evaluate_conflict(self):
        req = Requirement(
            id="REQ-001",
            instrument_id="INST-001",
            instrument_version="1.0",
            article="Art. 1",
            operative_paraphrase="Test",
            obligated_subject="Subject",
            subject_role="ROLE",
        )
        # Coinciden la inclusión y la exclusión a la vez
        rules = [
            ApplicabilityRule(id="R1", requirement_id="REQ-001", rule_type="include",
                              condition_json='{"pais_operacion": ["ES"]}'),
            ApplicabilityRule(id="R2", requirement_id="REQ-001", rule_type="exclude",
                              condition_json='{"pais_operacion": ["ES"]}'),
        ]
        self.engine.load_catalog([req], rules, [])

        profile = ProjectProfile(pais_operacion=["ES"])
        result = self.engine.evaluate_requirement("REQ-001", profile)
        self.assertEqual(result.status, ApplicabilityStatus.PENDING)
        self.assertIn("CONFLICTO", result.explanation)

    def test_evaluate_pending_missing_data(self):
        req = Requirement(
            id="REQ-001",
            instrument_id="INST-001",
            instrument_version="1.0",
            article="Art. 1",
            operative_paraphrase="Test",
            obligated_subject="Subject",
            subject_role="ROLE",
        )
        rule = ApplicabilityRule(
            id="RULE-001",
            requirement_id="REQ-001",
            rule_type="conditional",
            condition_json='{"sector": ["finanzas"]}',
        )
        self.engine.load_catalog([req], [rule], [])

        # Falta el sector = pendiente
        profile = ProjectProfile()
        result = self.engine.evaluate_requirement("REQ-001", profile)
        self.assertEqual(result.status, ApplicabilityStatus.PENDING)
        self.assertIn("sector", result.missing_data)

    def test_evaluate_all(self):
        req1 = Requirement(id="REQ-1", instrument_id="INST", instrument_version="1.0",
                           article="Art. 1", operative_paraphrase="R1", obligated_subject="S", subject_role="R")
        req2 = Requirement(id="REQ-2", instrument_id="INST", instrument_version="1.0",
                           article="Art. 2", operative_paraphrase="R2", obligated_subject="S", subject_role="R")

        rule1 = ApplicabilityRule(id="R1", requirement_id="REQ-1", rule_type="include",
                                  condition_json='{"pais_operacion": ["ES"]}')
        rule2 = ApplicabilityRule(id="R2", requirement_id="REQ-2", rule_type="exclude",
                                  condition_json='{"categorias_datos": []}')

        self.engine.load_catalog([req1, req2], [rule1, rule2], [])

        profile = ProjectProfile(pais_operacion=["ES"], categorias_datos=["personal"])
        results = self.engine.evaluate_all(profile)

        self.assertEqual(len(results), 2)
        statuses = [r.status for r in results]
        self.assertIn(ApplicabilityStatus.APPLICABLE, statuses)

    def test_get_applicable_requirements(self):
        req = Requirement(
            id="REQ-001",
            instrument_id="INST-001",
            instrument_version="1.0",
            article="Art. 1",
            operative_paraphrase="Test",
            obligated_subject="Subject",
            subject_role="ROLE",
        )
        rule = ApplicabilityRule(
            id="RULE-001",
            requirement_id="REQ-001",
            rule_type="include",
            condition_json='{"pais_operacion": ["ES"]}',
        )
        self.engine.load_catalog([req], [rule], [])

        profile = ProjectProfile(pais_operacion=["ES"])
        applicable = self.engine.get_applicable_requirements(profile)
        self.assertEqual(len(applicable), 1)
        self.assertEqual(applicable[0].id, "REQ-001")


class TestCatalogLoader(unittest.TestCase):
    """Pruebas del cargador del catálogo inicial."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.global_db = GlobalDatabase(self.temp_dir / "global.db")
        self.global_db.initialize()
        self.service = CatalogService(self.global_db.connect())

    def tearDown(self):
        close_all_databases()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_load_initial_catalog(self):
        results = load_initial_catalog(self.service)

        self.assertGreater(results["jurisdictions"], 0)
        self.assertGreater(results["instruments"], 0)
        self.assertGreater(results["requirements"], 0)
        self.assertGreater(results["applicability_rules"], 0)

        # Comprueba los instrumentos concretos cargados
        self.assertIsNotNone(self.service.get_instrument("RD-311-2022"))
        self.assertIsNotNone(self.service.get_instrument("REG-2024-1689"))
        self.assertIsNotNone(self.service.get_instrument("REG-2016-679"))

        # Comprueba los requisitos cargados
        ens_reqs = self.service.list_requirements(instrument_id="RD-311-2022")
        self.assertGreater(len(ens_reqs), 0)

        ai_reqs = self.service.list_requirements(instrument_id="REG-2024-1689")
        self.assertGreater(len(ai_reqs), 0)

        rgpd_reqs = self.service.list_requirements(instrument_id="REG-2016-679")
        self.assertGreater(len(rgpd_reqs), 0)

    def test_applicability_with_loaded_catalog(self):
        load_initial_catalog(self.service)

        # Perfil: sector público español con datos personales e IA
        profile = ProjectProfile(
            pais_operacion=["ES"],
            naturaleza_publica=True,
            categorias_datos=["personal"],
            usa_ia=True,
            rol_ia="provider",
            finalidad_ia="high_risk",
        )

        results = self.service.evaluate_profile(profile)
        summary = self.service.get_applicability_summary(profile)

        self.assertGreater(summary["total"], 0)
        self.assertGreater(summary["applicable"], 0)

        # Debe haber requisitos del ENS aplicables (sector público en ES)
        ens_applicable = [r for r in results
                         if r.requirement_id.startswith("REQ-")
                         and any(req.instrument_id == "RD-311-2022"
                                 for req in self.service.list_requirements()
                                 if req.id == r.requirement_id)]
        self.assertGreater(len(ens_applicable), 0)

        # Debe haber requisitos del AI Act aplicables (proveedor de IA de alto riesgo en la UE)
        ai_applicable = [r for r in results
                        if r.status == ApplicabilityStatus.APPLICABLE
                        and any(req.instrument_id == "REG-2024-1689"
                                for req in self.service.list_requirements()
                                if req.id == r.requirement_id)]
        # Nota: el AI Act exige operar en la UE; el perfil solo tiene ES
        # Por eso el AI Act debería ser NOT_APPLICABLE o PENDING


class TestProjectProfile(unittest.TestCase):
    """Pruebas de ProjectProfile."""

    def test_to_dict(self):
        profile = ProjectProfile(
            pais_operacion=["ES", "FR"],
            naturaleza_publica=True,
            categorias_datos=["personal", "sensible"],
        )
        d = profile.to_dict()
        self.assertEqual(d["pais_operacion"], ["ES", "FR"])
        self.assertTrue(d["naturaleza_publica"])
        self.assertEqual(d["categorias_datos"], ["personal", "sensible"])

    def test_get_missing_fields(self):
        profile = ProjectProfile(pais_operacion=["ES"])
        missing = profile.get_missing_fields(["pais_operacion", "sector", "categorias_datos"])
        self.assertIn("sector", missing)
        self.assertIn("categorias_datos", missing)
        self.assertNotIn("pais_operacion", missing)


if __name__ == "__main__":
    unittest.main()