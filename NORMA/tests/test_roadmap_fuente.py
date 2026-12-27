# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias para la fuente declarativa JSON del roadmap."""

from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from norma.core.roadmap_fuente import (
    cargar_roadmap_json,
    reconstruir_fases_si_existe_json,
    sincronizar_fases_desde_json,
)


class TestRoadmapFuente(unittest.TestCase):
    """Verifica altas y bajas automaticas de fases desde `.norma/roadmap.json`."""

    def _crear_bd(self) -> sqlite3.Connection:
        conn = sqlite3.connect(":memory:")
        conn.execute(
            """
            CREATE TABLE roadmap_phases (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                display_order INTEGER NOT NULL,
                description TEXT DEFAULT ''
            )
            """
        )
        return conn

    def test_alta_y_baja_automatica_de_fases(self):
        conn = self._crear_bd()
        try:
            activas, borradas = sincronizar_fases_desde_json(
                conn,
                {
                    "fases": [
                        {"id": "F0", "nombre": "Fundacion", "orden": 0},
                        {"id": "F1", "nombre": "Nucleo", "orden": 1},
                    ]
                },
            )
            self.assertEqual((activas, borradas), (2, 0))

            # Al quitar F1 del JSON se elimina automaticamente de SQLite.
            activas2, borradas2 = sincronizar_fases_desde_json(
                conn,
                {"fases": [{"id": "F0", "nombre": "Fundacion", "orden": 0}]},
            )
            self.assertEqual((activas2, borradas2), (1, 1))
            restantes = [r[0] for r in conn.execute("SELECT id FROM roadmap_phases").fetchall()]
            self.assertEqual(restantes, ["F0"])
        finally:
            conn.close()

    def test_reconstruir_sin_json_devuelve_none(self):
        conn = self._crear_bd()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                self.assertIsNone(cargar_roadmap_json(Path(tmp)))
                self.assertIsNone(reconstruir_fases_si_existe_json(Path(tmp), conn))
        finally:
            conn.close()

    def test_reconstruir_desde_archivo_json(self):
        conn = self._crear_bd()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                cfg = root / ".norma" / "roadmap.json"
                cfg.parent.mkdir(parents=True)
                cfg.write_text(
                    json.dumps({"fases": [{"id": "F0", "nombre": "Inicio", "orden": 0}]}),
                    encoding="utf-8",
                )
                self.assertEqual(reconstruir_fases_si_existe_json(root, conn), (1, 0))
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
