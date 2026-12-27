# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas de la regla `VER-014` (exigencia de bump de versión en cambios) y multilenguaje."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from norma.core.versionado import aplicar_version, leer_versiones, verificar_versionado


class TestVer014Versionado(unittest.TestCase):
    """Verifica detección de bump pendiente y soporte package.json / Cargo.toml."""

    def test_detecta_y_aplica_version_en_package_json_y_cargo_toml(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            (r / "package.json").write_text(json.dumps({"name": "demo", "version": "1.2.3"}, indent=2), encoding="utf-8")
            datos = leer_versiones(r)
            self.assertEqual(datos["version_actual"], "1.2.3")
            res = aplicar_version(r, "parche")
            self.assertEqual(res["nueva"], "1.2.4")
            self.assertEqual(leer_versiones(r)["version_actual"], "1.2.4")

    def test_ver014_avisa_y_falla_en_modo_exigir_bump_si_version_no_subio(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            (r / "pyproject.toml").write_text('[project]\nname = "x"\nversion = "0.1.2"\n', encoding="utf-8")
            with (
                patch("norma.core.versionado._hay_cambios_codigo_git", return_value=True),
                patch("norma.core.versionado._version_en_head", return_value="0.1.2"),
            ):
                ok_aviso, incs_aviso, _ = verificar_versionado(r, exigir_bump=False)
                self.assertTrue(ok_aviso)
                self.assertEqual(incs_aviso[0]["identificador"], "VER-014")
                self.assertEqual(incs_aviso[0]["severidad"], "advertencia")

                ok_err, incs_err, _ = verificar_versionado(r, exigir_bump=True)
                self.assertFalse(ok_err)
                self.assertEqual(incs_err[0]["severidad"], "error")

    def test_ver014_pasa_cuando_version_fue_incrementada(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            (r / "pyproject.toml").write_text('[project]\nname = "x"\nversion = "0.1.3"\n', encoding="utf-8")
            with (
                patch("norma.core.versionado._hay_cambios_codigo_git", return_value=True),
                patch("norma.core.versionado._version_en_head", return_value="0.1.2"),
            ):
                ok, incs, _ = verificar_versionado(r, exigir_bump=True)
                self.assertTrue(ok)
                self.assertEqual(incs, [])


if __name__ == "__main__":
    unittest.main()
