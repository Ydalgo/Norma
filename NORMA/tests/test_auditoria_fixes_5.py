# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas de regresión para Fase B (`AUD-003`, `AUD-005`, `AUD-006`)."""

from __future__ import annotations

import contextvars
import os
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from norma.core.flujos import ejecutar_flujo
from norma.core.locks import bloqueo_archivo
from norma.core.walker import listar_archivos, sesion_cache_archivos
from norma.persistence.connection import DatabaseConnection


class TestFaseBRemediacion(unittest.TestCase):
    """Verifica caché compartida entre hilos, stale-lock y SQLite URI/readonly."""

    def test_aud003_cache_se_comparte_con_hilos_en_threadpool(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "a.py").write_text("x = 1\n", encoding="utf-8")
            with patch("norma.core.walker._archivos_git", return_value=["a.py"]) as mock_git:
                with sesion_cache_archivos():
                    with ThreadPoolExecutor(max_workers=3) as pool:
                        futs = [
                            pool.submit(contextvars.copy_context().run, listar_archivos, tmp)
                            for _ in range(3)
                        ]
                        for f in futs:
                            self.assertEqual(len(f.result()), 1)
            # Debe compartir la caché en vez de disparar 3 llamadas a git ls-files
            self.assertLessEqual(mock_git.call_count, 2)

    def test_aud003_flujo_aisla_excepcion_en_paso_paralelo(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "a.py").write_text("x = 1\n", encoding="utf-8")
            with (
                patch("norma.core.flujos.auditar_seguridad", side_effect=RuntimeError("boom")),
                patch("norma.core.flujos.auditar_codigo", return_value={
                    "estado": "ok",
                    "resumen": {"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0},
                    "incidencias": [],
                    "evidencia": {},
                }),
            ):
                res = ejecutar_flujo(tmp, flujo="cambios")
            self.assertEqual(res["estado"], "error")
            self.assertTrue(any(i["identificador"] == "FLUJO-002" for i in res["incidencias"]))

    def test_aud005_bloqueo_recupera_stale_lock_y_lanza_timeout_si_activo(self):
        with tempfile.TemporaryDirectory() as tmp:
            objetivo = Path(tmp) / "inbox.jsonl"
            lock = objetivo.with_suffix(".jsonl.lock")
            lock.write_text("", encoding="utf-8")
            viejo = time.time() - 120
            os.utime(lock, (viejo, viejo))

            # Stale lock (>60s) se limpia automáticamente
            with bloqueo_archivo(objetivo, timeout_s=0.5, stale_s=60.0):
                self.assertTrue(lock.exists())
            self.assertFalse(lock.exists())

            # Lock reciente provoca TimeoutError (nunca entra sin exclusión)
            lock.write_text("", encoding="utf-8")
            with self.assertRaises(TimeoutError):
                with bloqueo_archivo(objetivo, timeout_s=0.06, stale_s=60.0):
                    pass

    def test_aud006_uri_con_almohadilla_y_readonly_con_wal_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            carpeta = Path(tmp) / "dir#con_hash"
            carpeta.mkdir()
            db_path = carpeta / "test.db"

            db_rw = DatabaseConnection(db_path, readonly=False, wal=True)
            try:
                with db_rw.transaction() as conn:
                    conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY)")
                    conn.execute("INSERT INTO t (id) VALUES (1)")
            finally:
                db_rw.close()

            db_ro = DatabaseConnection(db_path, readonly=True, wal=True)
            try:
                fila = db_ro.execute("SELECT id FROM t").fetchone()
                self.assertEqual(fila["id"], 1)
            finally:
                db_ro.close()


if __name__ == "__main__":
    unittest.main()
