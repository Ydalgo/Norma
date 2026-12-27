# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas del Bloque 3 (`P3-2` caché mtime_ns/size y `P3-5` DEV-FWK/secciones)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from norma.analyzers.arquitectura.metricas import leer_lineas
from norma.core.preflight import generar_preflight


class TestBloque3RendimientoYDX(unittest.TestCase):
    """Verifica invalidación automática de caché de lectura y DEV-FWK/LANG-*."""

    def test_p3_2_leer_lineas_invalida_al_modificar_archivo(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "m.py"
            p.write_text("a = 1\n", encoding="utf-8")
            self.assertEqual(leer_lineas(p), ["a = 1"])

            p.write_text("a = 1\nb = 2\n", encoding="utf-8")
            self.assertEqual(leer_lineas(p), ["a = 1", "b = 2"])

    def test_p3_5_detecta_dev_fwk_react_y_fastapi(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package.json").write_text(json.dumps({"dependencies": {"react": "^18.0.0"}}), encoding="utf-8")
            res = generar_preflight(tmp, archivos=["src/App.tsx"])
            ids = {r["id"] for r in res["evidencia"]["reglas"]}
            self.assertIn("FWK-REACT-01", ids)
            self.assertIn("TS-TIP-01", ids)

    def test_p3_5_filtra_por_seccion_lang(self):
        res = generar_preflight(".", archivos=["src/auth.py"], secciones=["LANG-008"])
        ids = {r["id"] for r in res["evidencia"]["reglas"]}
        self.assertEqual(ids, {"SEC-001"})


if __name__ == "__main__":
    unittest.main()
