# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas del ciclo de vida de excepciones criptográficas (`NOR-014`)."""

from __future__ import annotations

import unittest
from datetime import date

from norma.analyzers.security import _excepcion_cripto_aplicable, _excepcion_vigente


class TestExcepcionesCripto(unittest.TestCase):
    """Verifica caducidad, fecha inválida y compatibilidad sin caducidad."""

    def test_excepcion_vigente_se_aplica(self):
        exc = {
            "ruta": "src/legacy.py",
            "algoritmo": "sha1",
            "motivo": "compatibilidad",
            "responsable": "equipo-seg",
            "caduca_en": "2027-01-31",
        }
        vigente, estado = _excepcion_vigente(exc, hoy=date(2026, 12, 27))
        self.assertTrue(vigente)
        self.assertEqual(estado, "vigente")
        self.assertIsNotNone(
            _excepcion_cripto_aplicable("src/legacy.py", "hashlib.sha1", [exc], hoy=date(2026, 12, 27))
        )

    def test_excepcion_caducada_deja_de_aplicar(self):
        exc = {
            "ruta": "src/legacy.py",
            "algoritmo": "sha1",
            "motivo": "compatibilidad",
            "caduca_en": "2026-01-01",
        }
        vigente, estado = _excepcion_vigente(exc, hoy=date(2026, 12, 27))
        self.assertFalse(vigente)
        self.assertEqual(estado, "caducada")
        self.assertIsNone(
            _excepcion_cripto_aplicable("src/legacy.py", "hashlib.sha1", [exc], hoy=date(2026, 12, 27))
        )

    def test_fecha_invalida_no_aplica_excepcion(self):
        exc = {
            "ruta": "src/legacy.py",
            "algoritmo": "md5",
            "motivo": "temporal",
            "caduca_en": "no-es-fecha",
        }
        vigente, estado = _excepcion_vigente(exc, hoy=date(2026, 12, 27))
        self.assertFalse(vigente)
        self.assertEqual(estado, "fecha_invalida")


if __name__ == "__main__":
    unittest.main()
