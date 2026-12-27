# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias para ARQ-014 (anidamiento) y ARQ-015 (fan-out)."""

from __future__ import annotations

import unittest

from norma.analyzers.arquitectura.calidad_estructural import (
    detectar_anidamiento_profundo,
    detectar_fan_out_alto,
)


class TestCalidadEstructural(unittest.TestCase):
    """Verifica detección de profundidad de anidamiento y acoplamiento fan-out."""

    def test_detecta_anidamiento_profundo_y_ignora_plano(self):
        profundo = [
            "def f(a, b, c, d, e):",
            "    if a:",
            "        for x in b:",
            "            if c:",
            "                while d:",
            "                    if e:",
            "                        return x",
        ]
        plano = ["def g(a):", "    if not a:", "        return 0", "    return 1"]
        res = detectar_anidamiento_profundo({"p.py": profundo, "q.py": plano}, limite=4)
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["funcion"], "f")
        self.assertGreaterEqual(res[0]["profundidad"], 5)

    def test_cadena_elif_no_cuenta_como_anidamiento_profundo(self):
        cadena = [
            "def mapear(x):",
            "    if x == 1: return 'a'",
            "    elif x == 2: return 'b'",
            "    elif x == 3: return 'c'",
            "    elif x == 4: return 'd'",
            "    elif x == 5: return 'e'",
            "    elif x == 6: return 'f'",
            "    return 'z'",
        ]
        self.assertEqual(detectar_anidamiento_profundo({"e.py": cadena}, limite=4), [])

    def test_detecta_fan_out_alto(self):
        imports = [f"from .m{i} import x{i}" for i in range(14)]
        res = detectar_fan_out_alto({"hub.py": imports, "ok.py": imports[:3]}, limite=12)
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["archivo"], "hub.py")
        self.assertEqual(res[0]["fan_out"], 14)


if __name__ == "__main__":
    unittest.main()
