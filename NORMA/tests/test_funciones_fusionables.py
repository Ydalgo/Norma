# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas para la detección determinista de funciones fusionables (ARQ-012)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from norma.analyzers.arquitectura.auditor import auditar_arquitectura
from norma.analyzers.arquitectura.metricas import detectar_funciones_fusionables


class TestFuncionesFusionables(unittest.TestCase):
    """Verifica wrappers pasamanos, pares guardia+accion y ausencia de falsos positivos."""

    def test_detecta_wrapper_pasamanos(self):
        lineas = [
            "def _interno(a, b):",
            "    return a + b",
            "",
            "def envoltorio(a, b):",
            '    """Reenvio puro."""',
            "    return _interno(a, b)",
        ]
        hallazgos = detectar_funciones_fusionables({"mod.py": lineas})
        self.assertEqual(len(hallazgos), 1)
        self.assertEqual(hallazgos[0]["patron"], "wrapper_pasamanos")
        self.assertEqual(hallazgos[0]["simbolos"], ["envoltorio", "_interno"])

    def test_no_marca_wrapper_con_transformacion_o_decorador(self):
        lineas = [
            "def _interno(a):",
            "    return a",
            "",
            "def transforma(a):",
            "    return _interno(str(a))",
            "",
            "@staticmethod",
            "def decorada(a):",
            "    return _interno(a)",
        ]
        self.assertEqual(detectar_funciones_fusionables({"mod.py": lineas}), [])

    def test_detecta_par_guardia_y_accion(self):
        lineas = [
            "def validar(item):",
            "    return bool(item)",
            "",
            "def ejecutar(item):",
            "    return {'ok': True, 'item': item}",
            "",
            "def flujo(item):",
            "    if not validar(item):",
            "        return {'ok': False}",
            "    return ejecutar(item)",
        ]
        hallazgos = detectar_funciones_fusionables({"mod.py": lineas})
        self.assertEqual(len(hallazgos), 1)
        self.assertEqual(hallazgos[0]["patron"], "par_secuencial_fusionable")
        self.assertEqual(hallazgos[0]["simbolos"], ["validar", "ejecutar"])

    def test_no_marca_guardia_con_argumentos_distintos(self):
        lineas = [
            "def validar(a):",
            "    return bool(a)",
            "",
            "def ejecutar(b):",
            "    return b",
            "",
            "def flujo(a, b):",
            "    if not validar(a):",
            "        return None",
            "    return ejecutar(b)",
        ]
        self.assertEqual(detectar_funciones_fusionables({"mod.py": lineas}), [])

    def test_auditar_arquitectura_emite_arq_012_como_advertencia(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "servicio.py"
            p.write_text(
                "def _base(x):\n"
                "    return x * 2\n\n"
                "def alias(x):\n"
                "    return _base(x)\n",
                encoding="utf-8",
            )
            res = auditar_arquitectura(tmp)
            arq012 = [i for i in res["incidencias"] if i["identificador"] == "ARQ-012"]
            self.assertEqual(len(arq012), 1)
            self.assertEqual(arq012[0]["severidad"], "advertencia")
            self.assertEqual(len(res["evidencia"]["funciones_fusionables"]), 1)


if __name__ == "__main__":
    unittest.main()
