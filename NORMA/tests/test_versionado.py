# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas del versionado normalizado X.Y.Z con arrastre (0-99)."""

import json
import tempfile
import unittest
from pathlib import Path

from norma.core.versionado import (
    aplicar_version,
    incrementar_version,
    parsear_version,
    verificar_versionado,
)


class TestIncrementoVersionado(unittest.TestCase):
    def test_parsear_valida_y_rechaza(self):
        self.assertEqual(parsear_version("0.1.0"), (0, 1, 0))
        self.assertEqual(parsear_version("2.15.99"), (2, 15, 99))
        for mala in ("0.1", "v0.1.0", "0.1.0-alpha", "01.0.0", ""):
            with self.assertRaises(ValueError):
                parsear_version(mala)

    def test_incremento_parche_y_arrastre_99(self):
        self.assertEqual(incrementar_version("0.1.0", "parche"), "0.1.1")
        self.assertEqual(incrementar_version("0.1.98", "parche"), "0.1.99")
        self.assertEqual(incrementar_version("0.1.99", "parche"), "0.2.0")
        self.assertEqual(incrementar_version("0.99.99", "parche"), "1.0.0")

    def test_incremento_menor_y_mayor(self):
        self.assertEqual(incrementar_version("0.1.14", "menor"), "0.2.0")
        self.assertEqual(incrementar_version("0.99.10", "menor"), "1.0.0")
        self.assertEqual(incrementar_version("1.4.2", "mayor"), "2.0.0")

    def test_limites_personalizados(self):
        self.assertEqual(
            incrementar_version("0.1.9", "parche", limite_parche=9, limite_menor=9),
            "0.2.0",
        )


class TestVerificacionYAplicacion(unittest.TestCase):
    def _crear_repo(self, tmp: str, v_toml: str = "0.1.0", v_dep: str = "0.1.0") -> Path:
        root = Path(tmp)
        (root / "NORMA" / "norma").mkdir(parents=True)
        (root / "NORMA" / "pyproject.toml").write_text(
            f'[project]\nname = "demo"\nversion = "{v_toml}"\n',
            encoding="utf-8",
        )
        (root / "NORMA" / "norma" / "dependencias.py").write_text(
            f'APP_VERSION: str = "{v_dep}"\n',
            encoding="utf-8",
        )
        return root

    def test_verificar_sincronizadas_y_desincronizadas(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._crear_repo(tmp, "0.1.5", "0.1.5")
            ok, inc, datos = verificar_versionado(root)
            self.assertTrue(ok)
            self.assertEqual(inc, [])
            self.assertEqual(datos["version_actual"], "0.1.5")

        with tempfile.TemporaryDirectory() as tmp:
            root = self._crear_repo(tmp, "0.1.5", "0.1.6")
            ok, inc, _ = verificar_versionado(root)
            self.assertFalse(ok)
            self.assertEqual(inc[0]["identificador"], "VER-011")

    def test_aplicar_version_actualiza_ambas_fuentes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._crear_repo(tmp, "0.1.99", "0.1.99")
            res = aplicar_version(root, "parche")
            self.assertEqual(res["anterior"], "0.1.99")
            self.assertEqual(res["nueva"], "0.2.0")
            self.assertIn("version = \"0.2.0\"", (root / "NORMA" / "pyproject.toml").read_text(encoding="utf-8"))
            self.assertIn('APP_VERSION: str = "0.2.0"', (root / "NORMA" / "norma" / "dependencias.py").read_text(encoding="utf-8"))

    def test_aplicar_version_respeta_config_limites(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._crear_repo(tmp, "0.1.9", "0.1.9")
            (root / ".norma").mkdir()
            (root / ".norma" / "config.json").write_text(
                json.dumps({"versionado": {"limite_parche": 9}}),
                encoding="utf-8",
            )
            res = aplicar_version(root, "parche")
            self.assertEqual(res["nueva"], "0.2.0")


if __name__ == "__main__":
    unittest.main()
