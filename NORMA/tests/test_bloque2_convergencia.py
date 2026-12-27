# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas del Bloque 2 (`P2-4`, `P2-5`, `P2-6`, `calidad_ast`, `security_excepciones`)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from norma.analyzers.arquitectura.calidad_ast import (
    detectar_complejidad_alta,
    detectar_funciones_fusionables,
    detectar_sobrefragmentacion,
)
from norma.analyzers.security_excepciones import (
    REGLAS_NO_EXCEPCIONABLES,
    cargar_excepciones_cripto,
)
from norma.mcp.server import _ejecutar_tool


class TestBloque2Convergencia(unittest.TestCase):
    """Verifica módulos extraídos y nuevas acciones seguras en capacidades MCP."""

    def test_security_excepciones_rechaza_reglas_no_excepcionables(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".norma").mkdir()
            (root / ".norma" / "config.json").write_text(
                json.dumps(
                    {
                        "seguridad": {
                            "excepciones_cripto": [
                                {"ruta": "a.py", "regla": "secretos", "algoritmo": "sha1", "motivo": "no valido"},
                                {"ruta": "b.py", "algoritmo": "sha1", "motivo": "legacy", "responsable": "sec"},
                            ]
                        }
                    }
                ),
                encoding="utf-8",
            )
            excs = cargar_excepciones_cripto(root)
        self.assertIn("secretos", REGLAS_NO_EXCEPCIONABLES)
        self.assertEqual(len(excs), 1)
        self.assertEqual(excs[0]["ruta"], "b.py")

    def test_calidad_ast_exporta_los_tres_detectores(self):
        self.assertEqual(detectar_sobrefragmentacion({"a.py": ["x = 1"] * 25}), [])
        self.assertEqual(detectar_funciones_fusionables({"a.py": ["def f(x):\n    return x + 1"]}), [])
        self.assertEqual(detectar_complejidad_alta({"a.py": ["def f(x):\n    return x"]}), [])

    def test_mcp_acciones_extendidas_doctor_y_beneficios(self):
        from unittest.mock import patch

        res_ben = _ejecutar_tool("norma_resultados", {"accion": "beneficios", "repo": "."})
        self.assertEqual(res_ben["tipo"], "beneficios")
        with tempfile.TemporaryDirectory() as tmp:
            db_tmp = Path(tmp) / "norma_global.db"
            with patch("norma.core.actualizador_normativo.ruta_db_normativa", return_value=db_tmp):
                res_norm = _ejecutar_tool("norma_inspeccionar", {"accion": "normativa"})
        self.assertEqual(res_norm["tipo"], "normativa")


if __name__ == "__main__":
    unittest.main()
