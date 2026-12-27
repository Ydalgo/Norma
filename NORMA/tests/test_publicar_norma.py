# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias para `scripts/publicar_norma.py` (modalidades base y con_paquete)."""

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
    """Verifica autodetección de modalidad, --sin-ship, --sin-paquete y parada al fallo."""

    def test_modalidad_base_sin_pyproject(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = _MOD.ejecutar_pipeline(Path(tmp), "Prueba", dry_run=True)
        self.assertTrue(res["ok"])
        self.assertEqual(res["modalidad"], "base")
        self.assertEqual([p["id"] for p in res["pasos"]], ["gtm_ship", "doc_tecnico"])

    def test_modalidad_con_paquete_detectado_en_subdirectorio(self):
        with tempfile.TemporaryDirectory() as tmp:
            sub = Path(tmp) / "NORMA"
            sub.mkdir()
            (sub / "pyproject.toml").write_text("[project]\nname='x'\n", encoding="utf-8")
            docs = Path(tmp) / "docs"
            docs.mkdir()
            (docs / "ROADMAP.md").write_text("# Roadmap\n", encoding="utf-8")
            res = _MOD.ejecutar_pipeline(Path(tmp), "Prueba", dry_run=True)
        self.assertEqual(res["modalidad"], "con_paquete")
        self.assertEqual(
            [p["id"] for p in res["pasos"]],
            ["roadmap_sync", "gtm_ship", "reinstalar_paquete", "doc_tecnico"],
        )

    def test_sin_ship_y_sin_paquete(self):
        res = _MOD.ejecutar_pipeline(Path("."), "", dry_run=True, sin_ship=True, sin_paquete=True, sin_sync=True)
        self.assertEqual(res["modalidad"], "base")
        self.assertEqual([p["id"] for p in res["pasos"]], ["doc_tecnico"])

    def test_detiene_en_primer_fallo(self):
        fallo = SimpleNamespace(returncode=1, stdout="", stderr="fallo sync")
        with patch.object(_MOD.subprocess, "run", return_value=fallo) as mock_run:
            res = _MOD.ejecutar_pipeline(Path("."), "msg")
        self.assertFalse(res["ok"])
        self.assertEqual(mock_run.call_count, 1)
        self.assertEqual(res["pasos"][0]["id"], "roadmap_sync")


if __name__ == "__main__":
    unittest.main()
