# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias para el motor de flujos (ADR-0007) y `--detalle`."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from norma.core.flujos import ejecutar_flujo, evaluar_condicion
from norma.core.output import aplicar_detalle, build_result


def _res_ok(evidencia: dict | None = None) -> dict:
    return build_result(
        tipo="verificacion",
        estado="ok",
        resumen={"verificados": 2, "superados": 2, "fallidos": 0, "advertencias": 0},
        incidencias=[],
        evidencia=evidencia or {"pasos": ["a", "b", "c", "d", "e", "f", "g"], "run_id": "RUN-1"},
    )


def _res_fail(ident: str = "SEC-001") -> dict:
    return build_result(
        tipo="seguridad",
        estado="incidencias",
        resumen={"verificados": 1, "superados": 0, "fallidos": 1, "advertencias": 0},
        incidencias=[
            {
                "identificador": ident,
                "tipo": "seguridad",
                "severidad": "error",
                "referencia": "a.py:1",
                "detalle": "fallo de prueba",
            }
        ],
        evidencia={"detalle_largo": [1, 2, 3, 4, 5, 6]},
    )


class TestAplicarDetalle(unittest.TestCase):
    """Verifica el recorte real de contenido por nivel de detalle."""

    def test_completo_preserva_todo(self):
        r = _res_ok()
        self.assertEqual(aplicar_detalle(r, "completo"), r)

    def test_minimo_recorta_evidencia_y_conserva_run_id_e_incidencias(self):
        r = _res_ok()
        minimo = aplicar_detalle(r, "minimo")
        self.assertEqual(minimo["evidencia"], {"run_id": "RUN-1"})
        self.assertEqual(minimo["resumen"], r["resumen"])

        rf = _res_fail()
        min_f = aplicar_detalle(rf, "minimo")
        self.assertEqual(len(min_f["incidencias"]), 1)
        self.assertEqual(min_f["evidencia"], {})

    def test_resumen_compacta_listas_cuando_no_hay_fallos(self):
        r = aplicar_detalle(_res_ok(), "resumen")
        self.assertEqual(r["evidencia"]["pasos_total"], 7)
        self.assertNotIn("pasos", r["evidencia"])

    def test_detalle_invalido_lanza_value_error(self):
        with self.assertRaises(ValueError):
            aplicar_detalle(_res_ok(), "inexistente")


class TestFlujosDAG(unittest.TestCase):
    """Verifica operadores cerrados, omisiones honestas y flujos validos."""

    def test_operador_desconocido_rechazado(self):
        with self.assertRaises(ValueError):
            evaluar_condicion("eval('1==1')", (), {})

    def test_condiciones_basicas(self):
        resultados = {"preflight": _res_ok(), "seguridad": _res_fail()}
        self.assertTrue(evaluar_condicion("preflight_superado", ("preflight",), resultados))
        self.assertFalse(evaluar_condicion("todos_superados", ("preflight", "seguridad"), resultados))
        self.assertTrue(evaluar_condicion("alguno_fallido", ("preflight", "seguridad"), resultados))
        self.assertTrue(evaluar_condicion("tiene_incidencias_error", (), resultados))

    def test_flujo_invalido_devuelve_error(self):
        res = ejecutar_flujo(".", flujo="no_existe")
        self.assertEqual(res["estado"], "error")
        self.assertEqual(res["incidencias"][0]["identificador"], "FLUJO-001")

    def test_paso_omitido_no_se_cuenta_como_superado(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "a.py").write_text("x = 1\n", encoding="utf-8")
            with (
                patch("norma.core.flujos.analizar_cambios", return_value=_res_ok()),
                patch("norma.core.flujos.generar_preflight", return_value=_res_fail("PRE-X")),
                patch("norma.core.flujos.verificar", return_value=_res_ok()) as mock_ver,
            ):
                res = ejecutar_flujo(tmp, flujo="rapido")
            mock_ver.assert_not_called()
            self.assertEqual(res["estado"], "incidencias")
            self.assertEqual(res["evidencia"]["omitidos"][0]["id"], "verificar")


if __name__ == "__main__":
    unittest.main()
