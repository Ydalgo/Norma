# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas de regresion para NOR-010 (cripto multi-lenguaje) y NOR-012 (baterias)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from norma.analyzers.security import auditar_seguridad
from norma.runners.baterias import _CHECKS


class TestAuditoriaHallazgos3(unittest.TestCase):
    """Verifica deteccion criptografica en varios lenguajes y COMPLETAS/PUBLICACION."""

    def test_nor010_detecta_cripto_debil_js_java_go_rust_cs_php(self):
        muestras = {
            "app.js": "const h = crypto.create" + "Hash('m" + "d5');\n",
            "App.java": "Message" + 'Digest.getInstance("SH' + 'A-1");\n',
            "main.go": "h := m" + "d5.New()\n",
            "lib.rs": "let h = Sh" + "a1::new();\n",
            "App.cs": "var h = M" + "D5.Create();\n",
            "index.php": "$h = m" + "d5($data);\n",
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for nombre, codigo in muestras.items():
                (root / nombre).write_text(codigo, encoding="utf-8")
            res = auditar_seguridad(str(root))
            refs = {i["referencia"] for i in res["incidencias"] if "criptografia clasica debil" in i["detalle"]}
            for nombre in muestras:
                self.assertIn(nombre, refs, f"No detecto cripto debil en {nombre}")

    def test_nor012_completas_y_publicacion_incluyen_auditar_codigo(self):
        self.assertIn("auditar_codigo", _CHECKS["COMPLETAS"])
        self.assertIn("auditar_codigo", _CHECKS["PUBLICACION"])


if __name__ == "__main__":
    unittest.main()
