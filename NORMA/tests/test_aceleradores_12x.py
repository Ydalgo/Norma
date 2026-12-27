# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias para ast_multilenguaje (tree-sitter opcional) y sbom_cve (pip-audit)."""

from __future__ import annotations

import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from norma.core.ast_multilenguaje import extraer_funciones_multilenguaje
from norma.core.sbom_cve import escanear_cves_pip_audit


class TestAceleradores12x(unittest.TestCase):
    """Verifica fallback regex multilenguaje y escaneo CVE mockeado."""

    def test_extraer_funciones_fallback_js_go_rust_php(self):
        muestras = [
            ("app.js", "function saludar(n) { return n; }\n", "saludar"),
            ("main.go", "func (s *Srv) Arrancar() error { return nil }\n", "Arrancar"),
            ("lib.rs", "pub fn calcular(x: i32) -> i32 { x }\n", "calcular"),
            ("index.php", "function procesar($d) { return $d; }\n", "procesar"),
        ]
        with patch("norma.core.ast_multilenguaje.tree_sitter_disponible", return_value=False):
            for archivo, codigo, esperado in muestras:
                res = extraer_funciones_multilenguaje(archivo, codigo)
                self.assertTrue(res["soportado"])
                self.assertEqual(res["motor"], "regex-fallback")
                self.assertEqual([f["nombre"] for f in res["funciones"]], [esperado])

    def test_archivo_no_soportado(self):
        res = extraer_funciones_multilenguaje("notas.txt", "hola")
        self.assertFalse(res["soportado"])
        self.assertEqual(res["funciones"], [])

    def test_sbom_cve_sin_pip_audit(self):
        with patch("norma.core.sbom_cve.shutil.which", return_value=None):
            res = escanear_cves_pip_audit()
        self.assertEqual(res["evidencia"]["disponible"], False)
        self.assertEqual(res["incidencias"][0]["identificador"], "SEC-CVE-000")

    def test_sbom_cve_detecta_vulnerabilidades(self):
        salida = json.dumps({
            "dependencies": [{
                "name": "demo",
                "version": "1.0.0",
                "vulns": [{"id": "CVE-2026-0001", "description": "fallo demo", "fix_versions": ["1.0.1"]}],
            }]
        })
        proc = SimpleNamespace(returncode=1, stdout=salida, stderr="")
        with patch("norma.core.sbom_cve.shutil.which", return_value="pip-audit"), patch(
            "norma.core.sbom_cve.subprocess.run", return_value=proc
        ):
            res = escanear_cves_pip_audit()
        self.assertFalse(res["ok"])
        self.assertEqual(res["evidencia"]["total_vulns"], 1)
        self.assertEqual(res["incidencias"][0]["identificador"], "SEC-CVE-001")


if __name__ == "__main__":
    unittest.main()
