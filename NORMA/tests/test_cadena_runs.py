# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas de cadena SHA-256 local en `.norma/runs.jsonl` (ADR-0008)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from norma.core.cadena_runs import GENESIS_HASH, verificar_cadena_runs
from norma.core.output import build_result
from norma.core.runs import registrar_run


class TestCadenaRuns(unittest.TestCase):
    """Verifica encadenado SHA-256 local, compatibilidad legacy y detección de alteración."""

    def test_encadena_dos_runs_y_verifica_ok(self):
        with tempfile.TemporaryDirectory() as tmp:
            ok = build_result(
                tipo="verificacion",
                estado="ok",
                resumen={"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0},
                incidencias=[],
                evidencia={},
            )
            registrar_run(tmp, ok, bytes_salida=40, exit_code=0)
            registrar_run(tmp, ok, bytes_salida=44, exit_code=0)

            ruta = Path(tmp) / ".norma" / "runs.jsonl"
            lineas = [json.loads(ln) for ln in ruta.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(lineas[0]["prev_hash"], GENESIS_HASH)
            self.assertEqual(lineas[1]["prev_hash"], lineas[0]["hash"])

            ver = verificar_cadena_runs(tmp)
            self.assertTrue(ver["evidencia"]["cadena_ok"])
            self.assertEqual(ver["evidencia"]["encadenados"], 2)
            self.assertEqual(ver["resumen"]["fallidos"], 0)

    def test_detecta_manipulacion_de_entrada_encadenada(self):
        with tempfile.TemporaryDirectory() as tmp:
            ok = build_result(
                tipo="verificacion",
                estado="ok",
                resumen={"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0},
                incidencias=[],
                evidencia={},
            )
            registrar_run(tmp, ok, bytes_salida=40, exit_code=0)
            ruta = Path(tmp) / ".norma" / "runs.jsonl"
            obj = json.loads(ruta.read_text(encoding="utf-8").strip())
            obj["estado"] = "error"  # alteración sin recalcular hash
            ruta.write_text(json.dumps(obj) + "\n", encoding="utf-8")

            ver = verificar_cadena_runs(tmp)
            self.assertFalse(ver["evidencia"]["cadena_ok"])
            self.assertEqual(ver["incidencias"][0]["identificador"], "CHAIN-003")

    def test_tolera_entradas_legacy_sin_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / ".norma" / "runs.jsonl"
            ruta.parent.mkdir(parents=True)
            ruta.write_text(json.dumps({"run_id": "old-1", "estado": "ok"}) + "\n", encoding="utf-8")
            ver = verificar_cadena_runs(tmp)
            self.assertTrue(ver["evidencia"]["cadena_ok"])
            self.assertEqual(ver["evidencia"]["legacy"], 1)


if __name__ == "__main__":
    unittest.main()
