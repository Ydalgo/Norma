# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias para la detección de herramientas DEV-TOOL."""

from __future__ import annotations

import unittest
from unittest import mock

from norma.core.herramientas_dev import (
    HERRAMIENTAS_POR_LENGUAJE,
    detectar_herramientas_dev,
)


class TestHerramientasDev(unittest.TestCase):
    """Verifica el mapeo y la detección sin ejecutar subprocesos."""

    def test_detecta_disponibles_y_ausentes(self):
        with mock.patch("norma.core.herramientas_dev.shutil.which") as m_which:
            m_which.side_effect = lambda nombre: f"/bin/{nombre}" if nombre == "ruff" else None
            resultado = detectar_herramientas_dev(["python", "rust"])
        self.assertEqual(len(resultado), 2)
        self.assertEqual(resultado[0]["tecnologia"], "python")
        self.assertEqual(resultado[0]["disponibles"], ["ruff"])
        self.assertEqual(resultado[0]["ausentes"], ["mypy", "pytest"])
        self.assertEqual(resultado[1]["tecnologia"], "rust")
        self.assertEqual(resultado[1]["disponibles"], [])
        self.assertEqual(resultado[1]["ausentes"], ["cargo"])

    def test_deduplica_e_ignora_tecnologias_desconocidas(self):
        with mock.patch("norma.core.herramientas_dev.shutil.which", return_value=None):
            resultado = detectar_herramientas_dev(["Python", "python", "desconocida", ""])
        self.assertEqual(len(resultado), 1)
        self.assertEqual(resultado[0]["tecnologia"], "python")

    def test_catalogo_incluye_shell_y_web(self):
        for clave in ("python", "typescript", "javascript", "rust", "sql", "html", "css", "shell"):
            self.assertIn(clave, HERRAMIENTAS_POR_LENGUAJE)
            self.assertTrue(HERRAMIENTAS_POR_LENGUAJE[clave])


if __name__ == "__main__":
    unittest.main()
