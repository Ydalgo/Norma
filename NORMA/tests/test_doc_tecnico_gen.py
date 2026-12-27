# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias para el generador automatico del documento tecnico local."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from norma.core.doc_tecnico import (
    escribir_doc_tecnico_local,
    generar_doc_tecnico_markdown,
)


class TestDocTecnicoGen(unittest.TestCase):
    """Comprueba que las altas y bajas del repositorio se propagan automaticamente."""

    def test_propaga_altas_y_bajas_de_adrs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            adrs = root / "docs" / "DECISIONES"
            adrs.mkdir(parents=True)
            adr_file = adrs / "ADR-0001-demo.md"
            adr_file.write_text("# Demo\n", encoding="utf-8")

            md1 = generar_doc_tecnico_markdown(str(root))
            self.assertIn("ADR-0001-demo.md", md1)

            adr_file.unlink()
            md2 = generar_doc_tecnico_markdown(str(root))
            self.assertNotIn("ADR-0001-demo.md", md2)

    def test_escribir_doc_tecnico_local_crea_fichero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")
            ruta = escribir_doc_tecnico_local(str(root))
            self.assertTrue(ruta.is_file())
            txt = ruta.read_text(encoding="utf-8")
            self.assertIn("python", txt)


if __name__ == "__main__":
    unittest.main()
