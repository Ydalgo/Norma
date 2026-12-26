# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas de contrato entre los esquemas TOOLS y el registro MCP."""

from __future__ import annotations

import unittest

from norma.mcp.server import _TOOL_HANDLERS
from norma.mcp.tools import TOOLS


class TestMcpTools(unittest.TestCase):
    """Garantiza coherencia 1:1 entre esquemas declarativos y handlers."""

    def test_nombres_unicos_y_esquema_valido(self):
        nombres = [t["name"] for t in TOOLS]
        self.assertEqual(len(nombres), len(set(nombres)))
        for tool in TOOLS:
            self.assertIn("description", tool)
            self.assertEqual(tool["inputSchema"]["type"], "object")

    def test_coherencia_tools_y_handlers(self):
        nombres_tools = {t["name"] for t in TOOLS}
        nombres_handlers = set(_TOOL_HANDLERS.keys())
        self.assertEqual(nombres_tools, nombres_handlers)


if __name__ == "__main__":
    unittest.main()
