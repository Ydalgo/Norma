# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas de las 6 capacidades MCP consolidadas (ADR-0007 Fase 3)."""

from __future__ import annotations

import unittest

from norma.mcp.server import _ejecutar_tool


class TestMcpCapacidades(unittest.TestCase):
    """Verifica despacho estricto y rechazo de acciones no soportadas."""

    def test_inspeccionar_preflight_y_accion_invalida(self):
        ok = _ejecutar_tool("norma_inspeccionar", {"accion": "preflight", "tarea": "corregir typo"})
        self.assertEqual(ok["tipo"], "preflight")
        self.assertEqual(ok["estado"], "ok")

        bad = _ejecutar_tool("norma_inspeccionar", {"accion": "shell"})
        self.assertEqual(bad["estado"], "error")
        self.assertEqual(bad["incidencias"][0]["identificador"], "MCP-003")

    def test_auditar_area_invalida_devuelve_mcp_003(self):
        bad = _ejecutar_tool("norma_auditar", {"area": "inexistente"})
        self.assertEqual(bad["estado"], "error")
        self.assertEqual(bad["incidencias"][0]["identificador"], "MCP-003")

    def test_documentar_y_proyecto_y_resultados_rechazan_accion_invalida(self):
        for tool in ("norma_documentar", "norma_proyecto", "norma_resultados"):
            res = _ejecutar_tool(tool, {"accion": "no_existe"})
            self.assertEqual(res["estado"], "error")
            self.assertEqual(res["incidencias"][0]["identificador"], "MCP-003")

    def test_ejecutar_flujo_invalido_devuelve_error(self):
        res = _ejecutar_tool("norma_ejecutar", {"flujo": "no_existe", "detalle": "minimo"})
        self.assertEqual(res["estado"], "error")


if __name__ == "__main__":
    unittest.main()
