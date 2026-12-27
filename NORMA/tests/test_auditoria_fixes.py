# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas de regresion para los hallazgos NOR-001, NOR-002, NOR-006 y NOR-013."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from norma.mcp.server import _handle
from norma.mcp.tools import TOOLS
from norma.reporting.roadmap_sync import (
    CHANGELOG_AUTO_END,
    CHANGELOG_AUTO_START,
    check_sync,
    sync_changelog_md,
)
from norma.runners.baterias import ejecutar_bateria


class TestAuditoriaHallazgos(unittest.TestCase):
    """Regresiones verificadas de la auditoria tecnica externa."""

    def test_nor001_bateria_vacia_o_invalida_no_es_ok(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = root / ".norma" / "config.json"
            cfg.parent.mkdir(parents=True)
            cfg.write_text(json.dumps({"baterias": {"DATOS": {"comandos": []}}}), encoding="utf-8")
            res_vacia = ejecutar_bateria("DATOS", str(root))
            self.assertEqual(res_vacia["estado"], "error")
            self.assertEqual(res_vacia["resumen"]["fallidos"], 1)

            cfg.write_text(json.dumps({"baterias": {"DATOS": {"comandos": "pytest"}}}), encoding="utf-8")
            res_tipo = ejecutar_bateria("DATOS", str(root))
            self.assertEqual(res_tipo["estado"], "error")
            self.assertEqual(res_tipo["incidencias"][0]["identificador"], "BAT-011")

    def test_nor002_changelog_obsoleto_se_detecta_y_limpia(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cl = root / "CHANGELOG.md"
            cl.write_text(
                f"# Changelog\n\n## [Unreleased]\n\n{CHANGELOG_AUTO_START}\n## [0.0.1]\n- obsoleto\n{CHANGELOG_AUTO_END}\n",
                encoding="utf-8",
            )
            _, cl_ok = check_sync(root)
            self.assertFalse(cl_ok)
            changed = sync_changelog_md(root, changelog_path=cl, repo_root=root)
            self.assertTrue(changed)
            self.assertNotIn(CHANGELOG_AUTO_START, cl.read_text(encoding="utf-8"))

    def test_nor006_mcp_valida_params_y_arguments(self):
        r1 = _handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": ["invalido"]})
        self.assertEqual(r1["error"]["code"], -32602)

        r2 = _handle(
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "contexto", "arguments": "mal"}}
        )
        self.assertEqual(r2["error"]["code"], -32602)

    def test_nor013_repo_con_default_no_es_required(self):
        for tool in TOOLS:
            schema = tool.get("inputSchema") or {}
            props = schema.get("properties") or {}
            req = schema.get("required") or []
            if "repo" in props and "default" in props["repo"]:
                self.assertNotIn("repo", req, f"{tool['name']} contradice default y required en 'repo'")


if __name__ == "__main__":
    unittest.main()
