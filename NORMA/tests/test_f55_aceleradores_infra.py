# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias para F5.5: aceleradores opcionales e infraestructura."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from norma.analyzers.infraestructura import auditar_infraestructura
from norma.core.aceleradores import (
    cargar_json_rapido,
    disponibilidad_aceleradores,
    informe_aceleradores,
    serializar_json_rapido,
)


class TestF55AceleradoresEInfraestructura(unittest.TestCase):
    """Verifica fallbacks stdlib y analizadores Docker/Shell/SQL/CORS/Licencias."""

    def test_aceleradores_fallback_stdlib_funciona(self):
        datos = {"clave": "valor", "lista": [1, 2, 3]}
        raw = serializar_json_rapido(datos)
        self.assertEqual(cargar_json_rapido(raw), datos)
        disp = disponibilidad_aceleradores()
        self.assertTrue(disp["nucleo_stdlib_ok"])
        self.assertGreaterEqual(disp["total"], 6)
        inf = informe_aceleradores()
        self.assertTrue(inf["ok"])

    def test_infraestructura_detecta_docker_shell_sql_cors_y_licencia(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Dockerfile").write_text("FROM python:latest\nUSER root\n", encoding="utf-8")
            (root / "deploy.sh").write_text("#!/bin/sh\necho ok\n", encoding="utf-8")
            (root / "api.py").write_text(
                'headers = {"Access-Control-Allow-' + 'Origin": "*"}\n'
                'q = f"SEL' + 'ECT * FROM users WHERE id={uid}"\n',
                encoding="utf-8",
            )
            (root / "LICENSE").write_text("MIT\n", encoding="utf-8")
            res = auditar_infraestructura(root)
            ids = {i["identificador"] for i in res["incidencias"]}
            self.assertEqual(ids, {"DKR-001", "DKR-002", "SHL-001", "CORS-001", "SQL-001", "LIC-COH-001"})
            self.assertFalse(res["ok"])  # DKR-001 (USER root) sigue siendo error bloqueante

    def test_infraestructura_limpia_da_ok(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Dockerfile").write_text("FROM python:3.12-slim\nUSER appuser\n", encoding="utf-8")
            (root / "deploy.sh").write_text("#!/bin/sh\nset -euo pipefail\necho ok\n", encoding="utf-8")
            (root / "LICENSE").write_text("EUPL-1.2\n", encoding="utf-8")
            (root / "NOTICE").write_text("Ydalgo\n", encoding="utf-8")
            res = auditar_infraestructura(root)
            self.assertTrue(res["ok"])
            self.assertEqual(res["incidencias"], [])


if __name__ == "__main__":
    unittest.main()
