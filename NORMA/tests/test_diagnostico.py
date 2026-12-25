# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas del analizador de logs en streaming con agrupacion por tipo (O4)."""

import tempfile
import unittest
from pathlib import Path

from norma.analyzers.diagnostico import diagnosticar


class TestDiagnosticoStreaming(unittest.TestCase):
    def test_agrupa_por_tipo_y_deduplica_en_streaming(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "app.log"
            log.write_text(
                "INFO inicio\n"
                "app.py:10: ValueError: dato invalido\n"
                "app.py:10: ValueError: dato invalido\n"
                "app.py:25: ValueError: rango fuera\n"
                "db.py:99: TimeoutError: conexion agotada\n"
                "INFO fin\n",
                encoding="utf-8",
            )
            res = diagnosticar(str(log))
            self.assertEqual(res["tipo"], "diagnostico")
            self.assertEqual(res["estado"], "incidencias")
            self.assertEqual(res["resumen"]["fallidos"], 3)
            ev = res["evidencia"]
            self.assertEqual(ev["lineas_procesadas"], 6)
            self.assertEqual(
                ev["grupos_por_tipo"],
                [
                    {"tipo": "ValueError", "cantidad": 3},
                    {"tipo": "TimeoutError", "cantidad": 1},
                ],
            )

    def test_log_limpio_devuelve_ok(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "ok.log"
            log.write_text("INFO todo correcto\n", encoding="utf-8")
            res = diagnosticar(str(log))
            self.assertEqual(res["estado"], "ok")
            self.assertEqual(res["resumen"]["fallidos"], 0)
            self.assertEqual(res["evidencia"]["grupos_por_tipo"], [])


if __name__ == "__main__":
    unittest.main()
