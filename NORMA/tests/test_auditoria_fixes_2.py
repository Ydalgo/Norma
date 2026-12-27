# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas de regresion para NOR-005, NOR-007, NOR-008 y NOR-009."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
import unittest

from norma.core.comandos import MAX_SALIDA_BYTES, _ejecutar_acotado
from norma.core.jobs import leer_inbox, registrar_aviso_inbox
from norma.persistence.migrations import (
    PERSISTENCE_SCHEMA_VERSION,
    PROJECT_MIGRATIONS,
    MigrationManager,
)


class TestAuditoriaHallazgos2(unittest.TestCase):
    """Verifica migraciones irreversibles, inbox bloqueado y captura acotada."""

    def test_nor005_version_sincronizada_y_rollback_prohibido(self):
        self.assertEqual(PERSISTENCE_SCHEMA_VERSION, max(m.version for m in PROJECT_MIGRATIONS))
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("CREATE TABLE roadmap_tasks (id TEXT PRIMARY KEY)")
            conn.execute("CREATE TABLE project (id TEXT PRIMARY KEY)")
            mgr = MigrationManager(conn, "project")
            self.assertEqual(mgr.migrate(PROJECT_MIGRATIONS), 3)
            with self.assertRaises(RuntimeError):
                mgr.rollback(PROJECT_MIGRATIONS, 1)
        finally:
            conn.close()

    def test_nor007_inbox_lock_escribe_y_limpia(self):
        import os
        from unittest import mock

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"NORMA_USER_DATA_DIR": tmp}, clear=False):
                os.environ.pop("NORMA_HOME", None)
                registrar_aviso_inbox({"job_id": "j1", "correlacion": "c1", "estado_job": "ok", "exit_code": 0})
                avisos = leer_inbox(limpiar=True)
                self.assertEqual(len(avisos), 1)
                self.assertEqual(avisos[0]["job_id"], "j1")
                self.assertEqual(leer_inbox(limpiar=False), [])

    def test_nor009_captura_acotada_marca_truncado(self):
        with tempfile.TemporaryDirectory() as tmp:
            cmd = [sys.executable, "-c", f"import sys; sys.stdout.write('A' * {MAX_SALIDA_BYTES + 2048})"]
            rc, out_info, err_info = _ejecutar_acotado(cmd, tmp, timeout=10)
            self.assertEqual(rc, 0)
            self.assertTrue(out_info["truncado"])
            self.assertEqual(len(out_info["texto"]), MAX_SALIDA_BYTES)
            self.assertFalse(err_info["truncado"])


if __name__ == "__main__":
    unittest.main()
