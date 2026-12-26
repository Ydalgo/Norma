# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias para la construcción de parsers CLI."""

from __future__ import annotations

import argparse
import unittest

from norma.cli_parsers import MODOS, construir_parser


class TestCliParsers(unittest.TestCase):
    """Verifica que el parser principal registra subcomandos clave."""

    def test_construir_parser_devuelve_argument_parser(self):
        parser = construir_parser()
        self.assertIsInstance(parser, argparse.ArgumentParser)
        self.assertEqual(parser.prog, "norma")

    def test_subcomandos_principales_parsean(self):
        parser = construir_parser()
        args = parser.parse_args(["--modo", "vibecoding", "contexto", "--repo", "."])
        self.assertEqual(args.modo, "vibecoding")
        self.assertEqual(args.comando, "contexto")
        self.assertEqual(args.repo, ".")
        self.assertIn("governance", MODOS)

    def test_auditar_arquitectura_parsea(self):
        parser = construir_parser()
        args = parser.parse_args(["auditar", "arquitectura", "--repo", "."])
        self.assertEqual(args.comando, "auditar")
        self.assertEqual(args.area, "arquitectura")


if __name__ == "__main__":
    unittest.main()
