# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias para la verificacion del documento tecnico local oculto de Git."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from norma.analyzers.documentation import comprobar_doc_tecnico_local


class TestDocTecnicoLocal(unittest.TestCase):
    """Comprueba DOC-TEC-001 (ausencia), DOC-TEC-002 (no ignorado) y estado ok."""

    def test_ausente_emite_advertencia_doc_tec_001(self):
        with tempfile.TemporaryDirectory() as tmp:
            incs = comprobar_doc_tecnico_local(Path(tmp))
            self.assertEqual(len(incs), 1)
            self.assertEqual(incs[0]["identificador"], "DOC-TEC-001")
            self.assertEqual(incs[0]["severidad"], "advertencia")

    def test_presente_y_excluido_en_gitignore_ok(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            doc = root / "docs" / "DOCUMENTO_TECNICO_LOCAL.md"
            doc.parent.mkdir(parents=True)
            doc.write_text("# Documento tecnico\n\nDescripcion completa del proyecto y arquitectura.\n", encoding="utf-8")
            (root / ".gitignore").write_text("docs/DOCUMENTO_TECNICO_LOCAL.md\n", encoding="utf-8")
            self.assertEqual(comprobar_doc_tecnico_local(root), [])

    def test_presente_sin_gitignore_emite_error_doc_tec_002(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            doc = root / "docs" / "DOCUMENTO_TECNICO_LOCAL.md"
            doc.parent.mkdir(parents=True)
            doc.write_text("# Documento tecnico\n\nDescripcion completa del proyecto y arquitectura.\n", encoding="utf-8")
            incs = comprobar_doc_tecnico_local(root)
            self.assertTrue(any(i["identificador"] == "DOC-TEC-002" and i["severidad"] == "error" for i in incs))

    def test_repo_actual_tiene_doc_tecnico_local_y_excluido(self):
        raiz = Path(__file__).resolve().parents[2]
        self.assertEqual(comprobar_doc_tecnico_local(raiz), [])


if __name__ == "__main__":
    unittest.main()
