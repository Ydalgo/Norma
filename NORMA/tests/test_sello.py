# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias de Sello (Fase 1, integrado en NORMA)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from norma.core.sello import generar_sello, verificar_sello

_RAIZ = Path(__file__).resolve().parents[1]


class TestSello(unittest.TestCase):
    def test_generar_y_verificar_limpio(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text("print('hola')\n", encoding="utf-8")
            (root / "README.md").write_text("# Demo\n", encoding="utf-8")

            sellado = generar_sello(str(root))
            self.assertTrue(sellado["ok"])
            self.assertEqual(sellado["evidencia"]["schema"], "sello/v1")
            self.assertEqual(sellado["evidencia"]["total_artefactos"], 2)
            self.assertFalse(sellado["evidencia"]["firmado"])

            verificado = verificar_sello(str(root))
            self.assertTrue(verificado["ok"])
            self.assertEqual(verificado["resumen"]["fallidos"], 0)
            self.assertTrue(verificado["evidencia"]["digest_ok"])
            self.assertEqual(verificado["evidencia"]["firma_estado"], "no_firmado")

    def test_detecta_modificado_ausente_y_nuevo(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.txt").write_text("original\n", encoding="utf-8")
            (root / "b.txt").write_text("borrar\n", encoding="utf-8")

            generar_sello(str(root))

            (root / "a.txt").write_text("alterado\n", encoding="utf-8")
            (root / "b.txt").unlink()
            (root / "c.txt").write_text("nuevo\n", encoding="utf-8")

            verificado = verificar_sello(str(root))
            self.assertFalse(verificado["ok"])
            self.assertEqual(verificado["resumen"]["fallidos"], 2)
            self.assertEqual(verificado["resumen"]["advertencias"], 1)
            self.assertFalse(verificado["evidencia"]["digest_ok"])
            self.assertEqual(verificado["evidencia"]["modificados"], ["a.txt"])
            self.assertEqual(verificado["evidencia"]["ausentes"], ["b.txt"])
            self.assertEqual(verificado["evidencia"]["nuevos"], ["c.txt"])

    def test_firma_hmac_valida_invalida_y_sin_clave(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "dato.txt").write_text("seguro\n", encoding="utf-8")

            sellado = generar_sello(str(root), clave_firma="clave-prueba-123")
            self.assertTrue(sellado["evidencia"]["firmado"])

            ok = verificar_sello(str(root), clave_firma="clave-prueba-123")
            self.assertTrue(ok["ok"])
            self.assertEqual(ok["evidencia"]["firma_estado"], "valida")

            sin_clave = verificar_sello(str(root))
            self.assertTrue(sin_clave["ok"])
            self.assertEqual(sin_clave["resumen"]["advertencias"], 1)
            self.assertEqual(sin_clave["evidencia"]["firma_estado"], "no_verificada_sin_clave")

            mala = verificar_sello(str(root), clave_firma="clave-incorrecta")
            self.assertFalse(mala["ok"])
            self.assertEqual(mala["evidencia"]["firma_estado"], "invalida")

    def test_respeta_exclusiones_de_walker(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "propio.py").write_text("X = 1\n", encoding="utf-8")
            (root / "runtime").mkdir()
            (root / "runtime" / "tercero.py").write_text("Y = 2\n", encoding="utf-8")

            res = generar_sello(str(root))
            self.assertEqual(res["evidencia"]["total_artefactos"], 1)

    def test_cli_sello_generar_y_verificar(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "main.py").write_text("print(1)\n", encoding="utf-8")
            env = dict(os.environ, NORMA_SELLO_KEY="clave-cli-demo")

            p1 = subprocess.run(
                [sys.executable, "-m", "norma", "--repo", str(root), "sello", "generar"],
                cwd=str(_RAIZ),
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(p1.returncode, 0, p1.stderr)
            d1 = json.loads(p1.stdout)
            self.assertTrue(d1["ok"])
            self.assertEqual(d1["tipo"], "sello")
            self.assertTrue(d1["evidencia"]["firmado"])

            p2 = subprocess.run(
                [sys.executable, "-m", "norma", "--repo", str(root), "sello", "verificar"],
                cwd=str(_RAIZ),
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(p2.returncode, 0, p2.stderr)
            d2 = json.loads(p2.stdout)
            self.assertTrue(d2["ok"])
            self.assertEqual(d2["evidencia"]["firma_estado"], "valida")


if __name__ == "__main__":
    unittest.main()
