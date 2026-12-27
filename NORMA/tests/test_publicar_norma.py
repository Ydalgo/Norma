# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias para `scripts/publicar_norma.py` (F5.3: pre-gate, render, sello e integrar)."""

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


def _ids(res: dict) -> list[str]:
    return [p["id"] for p in res["pasos"]]


class TestPublicarNorma(unittest.TestCase):
    """Verifica orden determinista, modalidades y parada al primer fallo."""

    def test_modalidad_base_minima(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = _MOD.ejecutar_pipeline(Path(tmp), "Prueba", dry_run=True)
        self.assertTrue(res["ok"])
        self.assertEqual(res["modalidad"], "base")
        self.assertEqual(_ids(res), ["pre_gate", "gtm_ship", "doc_tecnico"])

    def test_modalidad_con_paquete_norma_completa(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            sub = raiz / "NORMA"
            (sub / "norma").mkdir(parents=True)
            (sub / "norma" / "__init__.py").write_text("", encoding="utf-8")
            (sub / "tests").mkdir()
            (sub / "pyproject.toml").write_text('[project]\nname="x"\nversion="0.1.0"\n', encoding="utf-8")
            (raiz / "sbom.spdx.json").write_text("{}", encoding="utf-8")
            (raiz / ".norma").mkdir()
            (raiz / ".norma" / "sello.json").write_text("{}", encoding="utf-8")
            (raiz / "docs").mkdir()
            (raiz / "docs" / "ROADMAP.md").write_text("# Roadmap\n", encoding="utf-8")
            res = _MOD.ejecutar_pipeline(raiz, "Prueba", nivel="menor", dry_run=True)
        self.assertEqual(res["modalidad"], "con_paquete")
        self.assertEqual(
            _ids(res),
            [
                "pre_gate", "pruebas", "versionar", "sbom_generar", "render", "roadmap_sync",
                "sello_generar", "gtm_ship", "reinstalar_paquete", "integrar", "doc_tecnico",
            ],
        )
        versionar = next(p for p in res["pasos"] if p["id"] == "versionar")
        self.assertIn("menor", versionar["cmd"])
        self.assertIn("-m", versionar["cmd"])

    def test_omisiones_explicitas(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = _MOD.ejecutar_pipeline(
                Path(tmp), "", dry_run=True, sin_versionar=True, sin_ship=True,
                sin_paquete=True, sin_sync=True, sin_pregate=True, sin_pruebas=True,
            )
        self.assertEqual(res["modalidad"], "base")
        self.assertEqual(_ids(res), ["doc_tecnico"])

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
        fallo = SimpleNamespace(returncode=1, stdout="", stderr="fallo pre-gate")
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(_MOD.subprocess, "run", return_value=fallo) as mock_run:
                res = _MOD.ejecutar_pipeline(Path(tmp), "msg")
        self.assertFalse(res["ok"])
        self.assertEqual(mock_run.call_count, 1)
        self.assertEqual(res["pasos"][0]["id"], "pre_gate")


if __name__ == "__main__":
    unittest.main()
