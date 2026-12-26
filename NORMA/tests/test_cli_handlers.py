# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias para el despacho de subcomandos de la CLI."""

from __future__ import annotations

import unittest
from types import SimpleNamespace

from norma.cli_handlers import despachar_comando


class TestCliHandlers(unittest.TestCase):
    """Comprueba que el despachador delega correctamente y devuelve None ante desconocidos."""

    def test_comando_desconocido_devuelve_none(self):
        args = SimpleNamespace(comando="no_existe", modo="vibecoding")
        res = despachar_comando(args, ".", False, False, lambda *a, **kw: 0)
        self.assertIsNone(res)

    def test_comando_version_llama_salida(self):
        capturado = {}

        def fake_salida(resultado, modo, repo_arg, compact=False, pretty=False):
            capturado["resultado"] = resultado
            capturado["modo"] = modo
            return 0

        args = SimpleNamespace(comando="version", modo="vibecoding")
        code = despachar_comando(args, ".", False, False, fake_salida)
        self.assertEqual(code, 0)
        self.assertEqual(capturado["modo"], "vibecoding")
        self.assertEqual(capturado["resultado"]["version"], 1)


if __name__ == "__main__":
    unittest.main()
