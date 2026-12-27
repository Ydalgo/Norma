# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias para `norma resultados` (ADR-0007 Fase 2)."""

from __future__ import annotations

import tempfile
import unittest

from norma.core.output import build_result
from norma.core.runs import consultar_run, listar_runs, registrar_run


class TestResultadosCLI(unittest.TestCase):
    """Verifica listado, consulta por ID/prefijo y filtro por incidencia."""

    def test_listar_y_consultar_por_id_y_prefijo(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = build_result(
                tipo="verificacion",
                estado="incidencias",
                resumen={"verificados": 2, "superados": 1, "fallidos": 1, "advertencias": 0},
                incidencias=[
                    {
                        "identificador": "SEC-001",
                        "tipo": "seguridad",
                        "severidad": "error",
                        "referencia": "auth.py:10",
                        "detalle": "secreto detectado",
                    },
                    {
                        "identificador": "ARQ-012",
                        "tipo": "arquitectura",
                        "severidad": "advertencia",
                        "referencia": "util.py:4",
                        "detalle": "wrapper pasamanos",
                    },
                ],
                evidencia={},
            )
            run_id = registrar_run(tmp, res, bytes_salida=120, exit_code=1)
            self.assertIsInstance(run_id, str)
            assert run_id is not None

            lista = listar_runs(tmp, limit=5)
            self.assertEqual(lista["estado"], "ok")
            self.assertEqual(lista["evidencia"]["total"], 1)

            exacto = consultar_run(tmp, run_id)
            self.assertEqual(exacto["evidencia"]["run_id"], run_id)
            self.assertEqual(len(exacto["incidencias"]), 2)

            prefijo = consultar_run(tmp, run_id[:8], incidencia_id="SEC-001")
            self.assertEqual(len(prefijo["incidencias"]), 1)
            self.assertEqual(prefijo["incidencias"][0]["identificador"], "SEC-001")

    def test_run_inexistente_devuelve_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = consultar_run(tmp, "noexiste")
            self.assertEqual(res["estado"], "error")
            self.assertEqual(res["incidencias"][0]["identificador"], "RUN-001")


if __name__ == "__main__":
    unittest.main()
