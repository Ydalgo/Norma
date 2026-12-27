# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas de regresión para Fase C (`AUD-008`, `AUD-009`, `AUD-010`)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from norma.analyzers.arquitectura.auditor import auditar_arquitectura, generar_baseline
from norma.cli import ContextoSalida
from norma.core.output import build_result
from norma.core.roadmap_fuente import reconstruir_fases_si_existe_json
from norma.mcp import server as mcp
from norma.persistence.connection import ProjectDatabase


class TestFaseCRemediacion(unittest.TestCase):
    """Verifica tareas en roadmap.json, validación MCP/CLI y baseline de funciones."""

    def test_aud008_roadmap_json_sincroniza_fases_y_tareas_en_clon_limpio(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".norma").mkdir()
            (root / ".norma" / "roadmap.json").write_text(
                json.dumps(
                    {
                        "version": 1,
                        "fases": [{"id": "F1", "nombre": "Fase 1", "orden": 0, "descripcion": "Base"}],
                        "tareas": [
                            {
                                "id": "TSK-1",
                                "fase_id": "F1",
                                "titulo": "Implementar X",
                                "estado": "COMPLETED",
                                "release_version": "0.1.2",
                                "completada_en": "2026-12-27",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            db = ProjectDatabase(root)
            try:
                db.initialize()
                conn = db.connect()
                res = reconstruir_fases_si_existe_json(root, conn)
                self.assertEqual(res, (1, 0))
                fila = conn.execute(
                    "SELECT id, title, state, phase_id, release_version FROM roadmap_tasks WHERE id = 'TSK-1'"
                ).fetchone()
                self.assertIsNotNone(fila)
                self.assertEqual(fila["state"], "COMPLETED")
                self.assertEqual(fila["release_version"], "0.1.2")
            finally:
                db.close()

    def test_aud009_mcp_valida_tipos_con_32602_y_minimo_sin_resumen_compacto(self):
        resp_bad = mcp._handle(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "norma_resultados", "arguments": {"accion": "listar", "limit": "no_entero"}},
            }
        )
        self.assertEqual(resp_bad["error"]["code"], -32602)

        resp_enum = mcp._handle(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "norma_auditar", "arguments": {"area": "invalida"}},
            }
        )
        self.assertEqual(resp_enum["error"]["code"], -32602)

        muchas = [
            {
                "identificador": f"X-{i}",
                "tipo": "verificacion",
                "severidad": "error",
                "referencia": f"a.py:{i}",
                "detalle": f"fallo {i}",
            }
            for i in range(25)
        ]
        falso = build_result(
            tipo="verificacion",
            estado="incidencias",
            resumen={"verificados": 25, "superados": 0, "fallidos": 25, "advertencias": 0},
            incidencias=muchas,
            evidencia={"pesado": list(range(50))},
        )
        with patch.object(mcp, "_ejecutar_tool", return_value=falso):
            resp_min = mcp._handle(
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {"name": "norma_ejecutar", "arguments": {"flujo": "rapido", "detalle": "minimo"}},
                }
            )
        datos = json.loads(resp_min["result"]["content"][0]["text"])
        self.assertEqual(datos["evidencia"], {})
        self.assertEqual(len(datos["incidencias"]), 20)

        ctx = ContextoSalida(detalle="minimo", inicio_ns=10)
        self.assertEqual(ctx.detalle, "minimo")

    def test_aud010_baseline_congela_funciones_legacy_y_bloquea_crecimiento(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "modulo.py"
            cuerpo = "\n".join(f"    x += {i}" for i in range(65))
            p.write_text(f"def larga():\n    x = 0\n{cuerpo}\n    return x\n", encoding="utf-8")

            gen = generar_baseline(tmp)
            self.assertEqual(gen["estado"], "ok")

            aud1 = auditar_arquitectura(tmp)
            self.assertEqual(aud1["resumen"]["fallidos"], 0)

            # Si la función legacy crece, ahora sí falla (trinquete real)
            cuerpo_mas = "\n".join(f"    x += {i}" for i in range(70))
            p.write_text(f"def larga():\n    x = 0\n{cuerpo_mas}\n    return x\n", encoding="utf-8")
            aud2 = auditar_arquitectura(tmp)
            self.assertGreater(aud2["resumen"]["fallidos"], 0)


if __name__ == "__main__":
    unittest.main()
