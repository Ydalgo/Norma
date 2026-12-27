# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias para `norma preflight` (contrato previo shift-left)."""

from __future__ import annotations

import unittest

from norma.core.preflight import generar_preflight


class TestPreflight(unittest.TestCase):
    """Verifica filtrado compacto, modo trivial y limites de reglas."""

    def test_tarea_trivial_devuelve_cero_reglas(self):
        res = generar_preflight(".", tarea="Corregir typo en un comentario")
        self.assertEqual(res["estado"], "ok")
        self.assertEqual(res["tipo"], "preflight")
        self.assertTrue(res["evidencia"]["trivial"])
        self.assertTrue(res["evidencia"]["fast_path"])
        self.assertEqual(res["evidencia"]["flujo"], "unico")
        self.assertEqual(res["evidencia"]["reglas"], [])

    def test_tarea_python_auth_filtra_reglas_relevantes(self):
        res = generar_preflight(".", archivos=["src/auth_token.py"])
        ids = {r["id"] for r in res["evidencia"]["reglas"]}
        self.assertIn("PY-ARQ-02", ids)
        self.assertIn("PY-ERR-01", ids)
        self.assertIn("SEC-001", ids)
        self.assertEqual(res["evidencia"]["nivel_sugerido"], "critico")
        self.assertFalse(res["evidencia"]["fast_path"])
        self.assertEqual(res["evidencia"]["flujo"], "separado")

    def test_tarea_acotada_sin_seguridad_habilita_fast_path(self):
        res = generar_preflight(".", archivos=["utilidades.py"])
        self.assertTrue(res["evidencia"]["fast_path"])
        self.assertEqual(res["evidencia"]["flujo"], "unico")

    def test_respeta_max_reglas(self):
        res = generar_preflight(
            ".",
            archivos=["a.py", "b.ts", "c.sql", "d.sh", "auth.py"],
            max_reglas=3,
        )
        self.assertLessEqual(len(res["evidencia"]["reglas"]), 3)
        self.assertFalse(res["evidencia"]["fast_path"])


if __name__ == "__main__":
    unittest.main()
