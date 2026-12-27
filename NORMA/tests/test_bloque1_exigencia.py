# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas del Bloque 1 (`P1-3`, `P1-5`, `P1-6`, `P1-7`)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from norma.analyzers.arquitectura.metricas import (
    detectar_bloques_duplicados,
    detectar_complejidad_alta,
)
from norma.core.herramientas_dev import ejecutar_herramientas_dev
from norma.runners.baterias import ejecutar_bateria


class TestBloque1Exigencia(unittest.TestCase):
    """Valida fusión de ventanas ARQ-006, complejidad ARQ-013, DEV-TOOL opt-in y baterías."""

    def test_p1_5_fusiona_ventanas_solapadas_en_duplicacion(self):
        bloque = [f"x_{i} = {i} + 1" for i in range(12)]
        dups = detectar_bloques_duplicados({"a.py": bloque, "b.py": bloque}, min_lineas=8)
        # Antes emitía 5 ventanas solapadas; ahora fusiona en 1 solo bloque
        self.assertEqual(len(dups), 1)

    def test_p1_5_detecta_complejidad_ciclomatica_alta(self):
        ramas = "\n".join(f"    if x == {i}:\n        return {i}" for i in range(16))
        src = f"def compleja(x):\n{ramas}\n    return -1\n"
        hallazgos = detectar_complejidad_alta({"m.py": src.splitlines()}, max_complejidad=15)
        self.assertEqual(len(hallazgos), 1)
        self.assertEqual(hallazgos[0]["funcion"], "compleja")
        self.assertGreater(hallazgos[0]["complejidad"], 15)

    def test_p1_6_dev_tools_opt_in_desactivado_por_defecto(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = ejecutar_herramientas_dev(Path(tmp), ["python"], None)
        self.assertEqual(res, ([], [], 0, 0))

    def test_p1_6_dev_tools_ejecuta_cuando_se_habilita(self):
        with tempfile.TemporaryDirectory() as tmp:
            with (
                patch("shutil.which", return_value="/usr/bin/ruff"),
                patch(
                    "norma.core.herramientas_dev.ejecutar_comandos",
                    return_value=([{"comando": ["ruff", "check", "."], "exit": 0}], [], 0, 1),
                ) as mock_run,
            ):
                ejec, incs, fallos, sup = ejecutar_herramientas_dev(Path(tmp), ["python"], ["ruff"])
        mock_run.assert_called_once()
        self.assertEqual((len(ejec), len(incs), fallos, sup), (1, 0, 0, 1))

    def test_p1_7_baterias_diferenciadas_y_regresion_sin_config_es_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "a.py").write_text("x = 1\n", encoding="utf-8")
            cod = ejecutar_bateria("CODIGO", tmp)
            self.assertEqual(cod["tipo"], "pruebas")
            checks = [c["check"] for c in cod["evidencia"]["checks"]]
            self.assertEqual(checks, ["auditar_codigo", "auditar_arquitectura"])

            reg = ejecutar_bateria("REGRESION", tmp)
            self.assertEqual(reg["estado"], "error")
            self.assertEqual(reg["incidencias"][0]["identificador"], "BAT-001")


if __name__ == "__main__":
    unittest.main()
