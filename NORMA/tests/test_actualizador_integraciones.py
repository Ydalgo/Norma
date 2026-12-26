# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias para la detección y sincronización de integraciones."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from norma.actualizador_integraciones import (
    _AGENTES,
    detectar_integraciones_locales,
    sincronizar_integraciones,
)


class TestActualizadorIntegraciones(unittest.TestCase):
    """Comprueba que las integraciones solo actúan sobre agentes detectados."""

    def test_catalogo_agentes_no_vacio(self):
        nombres = {a["agente"] for a in _AGENTES}
        self.assertIn("antigravity", nombres)
        self.assertIn("codex", nombres)

    def test_detectar_en_home_vacio_no_crea_nada(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            res = detectar_integraciones_locales(home=home)
            self.assertEqual(len(res), len(_AGENTES))
            self.assertTrue(all(not r["detectado"] for r in res))
            self.assertEqual(list(home.iterdir()), [])

    def test_sincronizar_check_only_en_home_vacio(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            res = sincronizar_integraciones(home=home, check_only=True)
            self.assertTrue(all(r["accion"] == "omitido" for r in res))


if __name__ == "__main__":
    unittest.main()
