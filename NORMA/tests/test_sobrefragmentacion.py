# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias para la deteccion de posible sobre-fragmentacion."""

from __future__ import annotations

import unittest

from norma.analyzers.arquitectura.metricas import detectar_sobrefragmentacion


class TestSobrefragmentacion(unittest.TestCase):
    """Verifica que solo se marcan micro-archivos pasamanos (no __init__.py)."""

    def test_detecta_micro_archivo_pasamanos(self):
        archivos = {
            "pkg/pasamanos.py": [
                "from .core import ejecutar",
                "def run(x):",
                "    return ejecutar(x)",
            ],
            "pkg/__init__.py": ["from .core import ejecutar"],
            "pkg/cohesivo.py": [f"x_{i} = {i}" for i in range(30)],
        }
        hallazgos = detectar_sobrefragmentacion(archivos)
        rutas = [h["archivo"] for h in hallazgos]
        self.assertEqual(rutas, ["pkg/pasamanos.py"])


if __name__ == "__main__":
    unittest.main()
