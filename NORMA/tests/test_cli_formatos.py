# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias para los formateadores de ciclo de vida de la CLI."""

from __future__ import annotations

import unittest

from norma.cli_formatos import (
    _resultado_actualizacion,
    _resultado_desinstalacion,
    _resultado_integracion,
    _resultado_setup,
)


class TestCliFormatos(unittest.TestCase):
    """Comprueba que los formateadores emiten esquema v1 válido."""

    def test_resultado_actualizacion_ok(self):
        res = _resultado_actualizacion({"ok": True, "estado": "actualizado"})
        self.assertEqual(res["version"], 1)
        self.assertEqual(res["tipo"], "actualizacion")
        self.assertEqual(res["estado"], "ok")

    def test_resultado_setup_error(self):
        res = _resultado_setup({"instalacion": {"ok": False, "error": "fallo de prueba"}})
        self.assertEqual(res["version"], 1)
        self.assertEqual(res["estado"], "error")
        self.assertEqual(res["incidencias"][0]["identificador"], "SET-001")

    def test_resultado_desinstalacion_ok(self):
        res = _resultado_desinstalacion({"ok": True, "eliminados": []})
        self.assertEqual(res["version"], 1)
        self.assertEqual(res["tipo"], "desinstalacion")

    def test_resultado_integracion_ok(self):
        res = _resultado_integracion(
            [{"agente": "antigravity", "detectado": True, "al_dia": True}],
            check_only=True,
        )
        self.assertEqual(res["version"], 1)
        self.assertEqual(res["tipo"], "integracion")
        self.assertEqual(res["estado"], "ok")
        self.assertEqual(res["resumen"]["superados"], 1)


if __name__ == "__main__":
    unittest.main()
