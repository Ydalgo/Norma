# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias para los módulos de despacho CLI por dominio."""

from __future__ import annotations

import unittest
from types import SimpleNamespace

from norma.cli_handlers_gobernanza import despachar_gobernanza
from norma.cli_handlers_sistema import despachar_sistema


class TestCliHandlersModulos(unittest.TestCase):
    """Comprueba que cada subdespachador devuelve None para comandos ajenos."""

    def test_despachar_sistema_ajeno_devuelve_none(self):
        args = SimpleNamespace(comando="contexto", modo="vibecoding")
        self.assertIsNone(despachar_sistema(args, ".", False, False, lambda *a, **kw: 0))

    def test_despachar_gobernanza_ajeno_devuelve_none(self):
        args = SimpleNamespace(comando="contexto", modo="vibecoding")
        self.assertIsNone(despachar_gobernanza(args, ".", False, False, lambda *a, **kw: 0))


if __name__ == "__main__":
    unittest.main()
