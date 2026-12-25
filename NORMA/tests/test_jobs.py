# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas del protocolo de jobs asincronos no bloqueantes e inbox."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from norma.core import jobs

RAIZ = Path(__file__).resolve().parents[1]


class TestJobsAsincronos(unittest.TestCase):
    def test_crear_worker_inbox_y_limpieza(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            with mock.patch.dict(os.environ, {"NORMA_USER_DATA_DIR": str(data_dir)}, clear=False):
                os.environ.pop("NORMA_HOME", None)

                job = jobs.crear_job(["version"], correlacion="mi-etiqueta-1")
                self.assertEqual(job["estado_job"], "pendiente")
                self.assertEqual(job["correlacion"], "mi-etiqueta-1")

                # Simular lanzamiento desacoplado sin crear proceso real en segundo plano
                fake_proc = mock.Mock(pid=12345)
                with mock.patch.object(jobs.subprocess, "Popen", return_value=fake_proc) as popen:
                    res_async = jobs.lanzar_worker_desacoplado(job, python_bin="python")
                self.assertEqual(res_async["tipo"], "job")
                self.assertTrue(res_async["ok"])
                ev = res_async["evidencia"]
                self.assertEqual(ev["http_status"], 202)
                self.assertEqual(ev["accion_agente"], "FINALIZAR_TURNO")
                self.assertIs(ev["polling_permitido"], False)
                self.assertEqual(ev["correlacion"], "mi-etiqueta-1")
                self.assertEqual(popen.call_args[0][0][:4], ["python", "-m", "norma", "--job-worker"])

                # Ejecutar worker de forma sincrona sobre un comando real rapido (`version`)
                rc = jobs.ejecutar_worker_job(job["job_id"], ["--compact", "version"])
                self.assertEqual(rc, 0)

                ver = jobs.resultado_jobs_ver(job["job_id"])
                self.assertTrue(ver["ok"])
                self.assertEqual(ver["evidencia"]["estado_job"], "completado")
                self.assertEqual(ver["evidencia"]["correlacion"], "mi-etiqueta-1")
                self.assertEqual(ver["evidencia"]["resultado"]["tipo"], "version")

                lst = jobs.resultado_jobs_listar()
                self.assertEqual(len(lst["evidencia"]["jobs"]), 1)

                inbox1 = jobs.resultado_jobs_inbox(limpiar=False)
                self.assertEqual(len(inbox1["evidencia"]["avisos"]), 1)
                self.assertEqual(inbox1["evidencia"]["avisos"][0]["job_id"], job["job_id"])

                inbox2 = jobs.resultado_jobs_inbox(limpiar=True)
                self.assertEqual(len(inbox2["evidencia"]["avisos"]), 1)

                inbox3 = jobs.resultado_jobs_inbox(limpiar=False)
                self.assertEqual(len(inbox3["evidencia"]["avisos"]), 0)

    def test_cli_jobs_listar_y_inbox_aislado(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            env = dict(os.environ)
            env["PYTHONPATH"] = str(RAIZ) + os.pathsep + env.get("PYTHONPATH", "")
            env["NORMA_USER_DATA_DIR"] = str(data_dir)
            env.pop("NORMA_HOME", None)
            proc = subprocess.run(
                [sys.executable, "-m", "norma", "--compact", "jobs", "inbox", "--clean"],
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
            self.assertEqual(datos["tipo"], "job")
            self.assertTrue(datos["ok"])
            self.assertEqual(datos["evidencia"]["avisos"], [])


if __name__ == "__main__":
    unittest.main()
