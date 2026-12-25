# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas del registro de metricas en crudo e informe de beneficios vs. coste."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from norma.core import metricas
from norma.core.output import build_result

RAIZ = Path(__file__).resolve().parents[1]


class TestMetricasRawYBeneficios(unittest.TestCase):
    def test_registrar_y_resumir_beneficios_vs_coste(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            with mock.patch.dict(os.environ, {"NORMA_USER_DATA_DIR": str(data_dir)}, clear=False):
                os.environ.pop("NORMA_HOME", None)

                res_seg = build_result(
                    tipo="seguridad",
                    estado="error",
                    resumen={"verificados": 8, "superados": 7, "fallidos": 1, "advertencias": 1},
                    incidencias=[
                        {
                            "identificador": "SEC-001",
                            "tipo": "seguridad",
                            "severidad": "error",
                            "referencia": "app.py",
                            "detalle": "secreto detectado",
                        },
                        {
                            "identificador": "SEC-002",
                            "tipo": "seguridad",
                            "severidad": "advertencia",
                            "referencia": "cfg.py",
                            "detalle": "http plano",
                        },
                    ],
                    evidencia="ok",
                )
                res_ver = build_result(
                    tipo="verificacion",
                    estado="ok",
                    resumen={"verificados": 10, "superados": 10, "fallidos": 0, "advertencias": 0},
                    incidencias=[],
                    evidencia="ok",
                )

                e1 = metricas.registrar_metrica_raw(
                    res_seg, repo=Path(tmp) / "mi_app", modo="vibecoding", bytes_salida=800, duracion_ms=120
                )
                e2 = metricas.registrar_metrica_raw(
                    res_ver, repo=Path(tmp) / "mi_app", modo="vibecoding", bytes_salida=400, duracion_ms=80
                )
                self.assertIsNotNone(e1)
                self.assertIsNotNone(e2)
                # Nunca guarda el detalle/contenido de la incidencia, solo IDs
                self.assertNotIn("secreto detectado", json.dumps(e1))
                self.assertEqual(e1["reglas_ids"], ["SEC-001", "SEC-002"])

                informe = metricas.generar_informe_beneficios(proyecto="mi_app")
                self.assertEqual(informe["schema"], "norma/v1")
                self.assertEqual(informe["tipo"], "beneficios")
                ben = informe["evidencia"]["beneficios"]
                coste = informe["evidencia"]["coste"]
                comp = informe["evidencia"]["comparativa"]

                self.assertEqual(ben["ejecuciones"], 2)
                self.assertEqual(ben["comprobaciones_verificadas"], 18)
                self.assertEqual(ben["fallos_detectados"], 1)
                self.assertEqual(ben["ejecuciones_con_bloqueo"], 1)
                self.assertEqual(ben["advertencias_detectadas"], 1)
                self.assertEqual(ben["reglas_frecuentes"][0], {"id": "SEC-001", "veces": 1})

                self.assertEqual(coste["bytes_salida_total"], 1200)
                self.assertEqual(coste["tokens_est_total"], 300)
                self.assertEqual(coste["duracion_ms_total"], 200)
                self.assertEqual(coste["duracion_ms_media"], 100.0)
                self.assertGreater(comp["fallos_detectados_por_1k_tokens"], 0)
                self.assertEqual(informe["evidencia"]["donde"]["proyectos"]["mi_app"]["ejecuciones"], 2)

    def test_cli_beneficios_json_aislado(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            env = dict(os.environ)
            env["PYTHONPATH"] = str(RAIZ) + os.pathsep + env.get("PYTHONPATH", "")
            env["NORMA_USER_DATA_DIR"] = str(data_dir)
            env.pop("NORMA_HOME", None)
            proc = subprocess.run(
                [sys.executable, "-m", "norma", "--compact", "beneficios", "--global"],
                cwd=str(RAIZ),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=env,
                timeout=30,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            datos = json.loads(proc.stdout)
            self.assertEqual(datos["tipo"], "beneficios")
            self.assertIn("beneficios", datos["evidencia"])
            self.assertIn("coste", datos["evidencia"])
            self.assertIn("comparativa", datos["evidencia"])


if __name__ == "__main__":
    unittest.main()
