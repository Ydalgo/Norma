# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias para la separación de advertencias aceptadas en arquitectura."""

from __future__ import annotations

import unittest

from norma.analyzers.arquitectura.aceptadas import separar_aceptadas


class TestArquitecturaAceptadas(unittest.TestCase):
    """Verifica que los errores nunca se silencien y la deuda aceptada se separe."""

    def test_errores_nunca_se_aceptan(self):
        incs = [
            {"identificador": "ARQ-004", "severidad": "error", "referencia": "a.py:10", "detalle": "supera max_lineas_funcion"},
            {"identificador": "ARQ-004", "severidad": "advertencia", "referencia": "b.py:10", "detalle": "funcion legacy 'f' congelada en baseline (70 <= 70)"},
        ]
        activas, aceptadas = separar_aceptadas(incs, {"b.py": {"lineas": 320}}, {})
        self.assertEqual(len(activas), 1)
        self.assertEqual(activas[0]["referencia"], "a.py:10")
        self.assertEqual(len(aceptadas), 1)

    def test_arq002_en_baseline_y_declaradas_se_aceptan(self):
        incs = [
            {"identificador": "ARQ-002", "severidad": "advertencia", "referencia": "viejo.py", "detalle": "supera aviso"},
            {"identificador": "ARQ-002", "severidad": "advertencia", "referencia": "nuevo.py", "detalle": "supera aviso"},
            {"identificador": "ARQ-012", "severidad": "advertencia", "referencia": "backup.py:68", "detalle": "to_dict"},
        ]
        cfg = {"aceptadas": [{"regla": "ARQ-012", "referencia": "backup.py:68", "motivo": "contrato dataclass"}]}
        activas, aceptadas = separar_aceptadas(incs, {"viejo.py": {"lineas": 350}}, cfg)
        self.assertEqual([i["referencia"] for i in activas], ["nuevo.py"])
        self.assertEqual(len(aceptadas), 2)


if __name__ == "__main__":
    unittest.main()
