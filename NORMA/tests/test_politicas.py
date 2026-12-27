# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas de política de acciones solo humanas (`core/politicas.py`, ADR-0008)."""

from __future__ import annotations

import unittest

from norma.core.politicas import (
    ACCIONES_SOLO_HUMANO,
    es_accion_solo_humano,
    validar_autorizacion_actor,
)
from norma.mcp.server import _ejecutar_tool


class TestPoliticasAutorizacion(unittest.TestCase):
    """Verifica bloqueo de acciones solo_humano para agentes y permiso para humanos."""

    def test_bloquea_agente_en_acciones_solo_humano(self):
        for accion in ACCIONES_SOLO_HUMANO:
            self.assertTrue(es_accion_solo_humano(accion))
            res = validar_autorizacion_actor(accion, actor="agente")
            self.assertIsNotNone(res)
            self.assertEqual(res["incidencias"][0]["identificador"], "POL-001")

    def test_permite_humano_y_acciones_ordinarias(self):
        self.assertIsNone(validar_autorizacion_actor("aprobar_excepcion_critica", actor="humano"))
        self.assertIsNone(validar_autorizacion_actor("preflight", actor="agente"))

    def test_mcp_bloquea_accion_solo_humano_con_pol_001(self):
        res = _ejecutar_tool("aprobar_excepcion_critica", {})
        self.assertEqual(res["estado"], "error")
        self.assertEqual(res["incidencias"][0]["identificador"], "POL-001")


if __name__ == "__main__":
    unittest.main()
