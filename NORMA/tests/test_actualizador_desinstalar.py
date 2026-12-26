# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias para la lógica modularizada de desinstalación."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from norma.actualizador_desinstalar import (
    desinstalar_integraciones_impl,
    ejecutar_desinstalacion_impl,
)


class TestActualizadorDesinstalar(unittest.TestCase):
    """Comprueba desinstalación en modo simulación sobre rutas temporales."""

    def test_desinstalar_integraciones_check_only_no_borra(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / ".demo"
            destino = base / "skills" / "norma"
            destino.mkdir(parents=True)
            (destino / "SKILL.md").write_text("# skill\n", encoding="utf-8")
            agentes = [{"agente": "demo", "formato": "skill-md"}]

            res = desinstalar_integraciones_impl(
                agentes,
                lambda _spec, _home: base,
                lambda _spec, b: b / "skills" / "norma",
                check_only=True,
            )
            self.assertEqual(res[0]["accion"], "pendiente")
            self.assertTrue(destino.exists())

    def test_ejecutar_desinstalacion_simulacion_conserva_paquete(self):
        res = ejecutar_desinstalacion_impl(
            lambda **_kw: [],
            lambda *_a, **_kw: (0, "", ""),
            check_only=True,
            keep_package=True,
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["modo"], "check")
        self.assertTrue(res["paquete"]["skipped"])


if __name__ == "__main__":
    unittest.main()
