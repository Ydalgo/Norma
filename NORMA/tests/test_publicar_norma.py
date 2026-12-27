# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias para `scripts/publicar_norma.py` (con reversionado automático VER-014)."""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tests import RAIZ

_RUTA_SCRIPT = RAIZ.parent / "scripts" / "publicar_norma.py"
_SPEC = importlib.util.spec_from_file_location("publicar_norma", _RUTA_SCRIPT)
assert _SPEC and _SPEC.loader
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)


class TestPublicarNorma(unittest.TestCase):
    """Verifica versionado automático, sbom, roadmap_sync, modalidades y parada al fallo."""

    def test_modalidad_base_sin_pyproject_ni_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = _MOD.ejecutar_pipeline(Path(tmp), "Prueba", dry_run=True)
        self.assertTrue(res["ok"])
        self.assertEqual(res["modalidad"], "base")
        self.assertEqual([p["id"] for p in res["pasos"]], ["gtm_ship", "doc_tecnico"])

    def test_modalidad_con_paquete_incluye_versionar_sbom_y_sync(self):
        with tempfile.TemporaryDirectory() as tmp:
            sub = Path(tmp) / "NORMA"
            sub.mkdir()
            (sub / "pyproject.toml").write_text('[project]\nname="x"\nversion="0.1.0"\n', encoding="utf-8")
            (Path(tmp) / "sbom.spdx.json").write_text("{}", encoding="utf-8")
            docs = Path(tmp) / "docs"
            docs.mkdir()
            (docs / "ROADMAP.md").write_text("# Roadmap\n", encoding="utf-8")
            res = _MOD.ejecutar_pipeline(Path(tmp), "Prueba", nivel="menor", dry_run=True)
        self.assertEqual(res["modalidad"], "con_paquete")
        self.assertEqual(
            [p["id"] for p in res["pasos"]],
            ["versionar", "sbom_generar", "roadmap_sync", "gtm_ship", "reinstalar_paquete", "doc_tecnico"],
        )
        self.assertIn("menor", res["pasos"][0]["cmd"])

    def test_sin_versionar_sin_ship_y_sin_paquete(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = _MOD.ejecutar_pipeline(
                Path(tmp), "", dry_run=True, sin_versionar=True, sin_ship=True, sin_paquete=True, sin_sync=True
            )
        self.assertEqual(res["modalidad"], "base")
        self.assertEqual([p["id"] for p in res["pasos"]], ["doc_tecnico"])

    def test_sbom_usa_script_local_si_existe(self):
        with tempfile.TemporaryDirectory() as tmp:
            scripts_dir = Path(tmp) / "scripts"
            scripts_dir.mkdir()
            (scripts_dir / "sbom.py").write_text("# sbom\n", encoding="utf-8")
            (Path(tmp) / "sbom.spdx.json").write_text("{}", encoding="utf-8")
            res = _MOD.ejecutar_pipeline(Path(tmp), "Prueba", dry_run=True)
        paso_sbom = next(p for p in res["pasos"] if p["id"] == "sbom_generar")
        self.assertTrue(any(str(a).endswith("sbom.py") for a in paso_sbom["cmd"]))

    def test_detiene_en_primer_fallo(self):
        fallo = SimpleNamespace(returncode=1, stdout="", stderr="fallo versionar")
        with patch.object(_MOD.subprocess, "run", return_value=fallo) as mock_run:
            res = _MOD.ejecutar_pipeline(Path("."), "msg")
        self.assertFalse(res["ok"])
        self.assertEqual(mock_run.call_count, 1)
        self.assertEqual(res["pasos"][0]["id"], "versionar")


if __name__ == "__main__":
    unittest.main()
