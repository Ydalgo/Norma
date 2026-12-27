# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias para F5.1: salidas precisas y concisas, run_id y MCP compacto."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from norma.cli import ContextoSalida, _salida
from norma.core.output import aplicar_detalle, build_result, compactar, inyectar_run_id
from norma.core.output_detalle import ordenar_por_severidad
from norma.mcp.server import _handle
from norma.mcp.tools import CAPACIDADES_COMPACTAS, TOOLS, seleccionar_tools_mcp


def _inc(ident: str, sev: str, detalle: str = "d") -> dict:
    return {"identificador": ident, "tipo": "arquitectura", "severidad": sev, "referencia": f"a.py:{ident}", "detalle": detalle}


class TestOutputDetalleF51(unittest.TestCase):
    """Garantiza precisión antes que concisión, run_id y modo MCP compacto."""

    def test_ordenar_por_severidad_prioriza_errores(self):
        lista = [_inc("W1", "advertencia"), _inc("I1", "info"), _inc("E1", "error"), _inc("W2", "advertencia"), _inc("E2", "error")]
        ordenada = ordenar_por_severidad(lista)
        self.assertEqual([i["identificador"] for i in ordenada], ["E1", "E2", "W1", "W2", "I1"])

    def test_error_tras_25_advertencias_no_se_oculta_en_compactar_ni_minimo(self):
        incs = [_inc(f"W{n}", "advertencia") for n in range(25)] + [_inc("ERR-REAL", "error", "fallo real")]
        res = build_result(
            tipo="arquitectura",
            estado="incidencias",
            resumen={"verificados": 26, "superados": 25, "fallidos": 1, "advertencias": 25},
            incidencias=incs,
            evidencia={"run_id": "run-123"},
        )
        comp = compactar(res, limite=20)
        self.assertEqual(comp["incidencias"][0]["identificador"], "ERR-REAL")

        minimo = aplicar_detalle(comp, "minimo")
        self.assertEqual([i["identificador"] for i in minimo["incidencias"]], ["ERR-REAL"])
        self.assertEqual(minimo["evidencia"]["run_id"], "run-123")

    def test_minimo_en_ok_omite_advertencias_individuales(self):
        res = build_result(
            tipo="arquitectura",
            estado="incidencias",
            resumen={"verificados": 10, "superados": 10, "fallidos": 0, "advertencias": 5},
            incidencias=[_inc(f"W{n}", "advertencia") for n in range(5)],
            evidencia={"run_id": "run-ok", "lista_larga": [1, 2, 3, 4, 5, 6]},
        )
        minimo = aplicar_detalle(res, "minimo")
        self.assertTrue(minimo["ok"])
        self.assertEqual(minimo["incidencias"], [])
        self.assertEqual(minimo["resumen"]["advertencias"], 5)
        self.assertEqual(minimo["evidencia"], {"run_id": "run-ok"})

    def test_minimo_informa_errores_omitidos_si_excede_tope(self):
        incs = [_inc(f"E{n}", "error") for n in range(25)]
        res = build_result(
            tipo="verificacion",
            estado="incidencias",
            resumen={"verificados": 25, "superados": 0, "fallidos": 25, "advertencias": 0},
            incidencias=incs,
            evidencia={"run_id": "run-many"},
        )
        minimo = aplicar_detalle(res, "minimo")
        self.assertEqual(len(minimo["incidencias"]), 20)
        self.assertEqual(minimo["evidencia"]["errores_omitidos"], 5)
        self.assertEqual(minimo["evidencia"]["run_id"], "run-many")

    def test_minimo_preserva_campos_clave_en_preflight_y_contexto(self):
        pre = build_result(
            tipo="preflight",
            estado="ok",
            resumen={"verificados": 2, "superados": 2, "fallidos": 0, "advertencias": 0},
            incidencias=[],
            evidencia={
                "run_id": "run-pre",
                "fast_path": True,
                "flujo": "unico",
                "nivel_sugerido": "minimo",
                "normas_relevantes": ["VER-014"],
                "extra_ruido": "x" * 500,
            },
        )
        min_pre = aplicar_detalle(pre, "minimo")
        self.assertEqual(min_pre["evidencia"]["fast_path"], True)
        self.assertEqual(min_pre["evidencia"]["normas_relevantes"], ["VER-014"])
        self.assertEqual(min_pre["evidencia"]["run_id"], "run-pre")
        self.assertNotIn("extra_ruido", min_pre["evidencia"])

    def test_inyectar_run_id_no_muta_original(self):
        orig = build_result(
            tipo="codigo",
            estado="ok",
            resumen={"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0},
            incidencias=[],
            evidencia="texto",
        )
        con_id = inyectar_run_id(orig, "abc123")
        self.assertEqual(orig["evidencia"], "texto")
        self.assertEqual(con_id["evidencia"], {"run_id": "abc123"})

    def test_cli_salida_inyecta_run_id_antes_de_minimo(self):
        res = build_result(
            tipo="arquitectura",
            estado="incidencias",
            resumen={"verificados": 10, "superados": 10, "fallidos": 0, "advertencias": 2},
            incidencias=[_inc("W1", "advertencia"), _inc("W2", "advertencia")],
            evidencia={"detalle_interno": [1, 2, 3]},
        )
        buf = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            with patch("norma.cli.registrar_run", return_value="run-cli-42"), patch("norma.cli.registrar_metrica_raw"), redirect_stdout(buf):
                rc = _salida(res, "vibecoding", repo=tmp, contexto=ContextoSalida(detalle="minimo"))
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["incidencias"], [])
        self.assertEqual(data["evidencia"]["run_id"], "run-cli-42")

    def test_mcp_perfil_compacto_devuelve_6_capacidades(self):
        self.assertEqual(len(TOOLS), 26)
        compactas = seleccionar_tools_mcp("compacto")
        self.assertEqual(len(compactas), 6)
        self.assertEqual({t["name"] for t in compactas}, set(CAPACIDADES_COMPACTAS))
        with patch.dict(os.environ, {"NORMA_MCP_PERFIL": "compacto"}):
            resp = _handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        self.assertEqual(len(resp["result"]["tools"]), 6)


if __name__ == "__main__":
    unittest.main()
