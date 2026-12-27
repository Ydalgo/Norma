# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias para `norma.core.normativa_http` y `norma.core.locks`."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from norma.core.locks import bloqueo_archivo
from norma.core.normativa_http import normalizar_contenido_normativo, validar_url_normativa


class TestNormativaHttpYLocks(unittest.TestCase):
    """Cubre normalización HTML, validación URL y bloqueo básico."""

    def test_normalizar_html_elimina_ruido(self):
        crudo = b"<html><script>x=1</script><body><p>Hola   mundo</p></body></html>"
        self.assertEqual(normalizar_contenido_normativo(crudo), b"Hola mundo")

    def test_validar_url_normativa_acepta_https_publica(self):
        ok, _ = validar_url_normativa("https://eur-lex.europa.eu/eli/reg/2024/1689/oj")
        self.assertTrue(ok)

    def test_bloqueo_archivo_crea_y_libera_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "dato.jsonl"
            lock = ruta.with_suffix(".jsonl.lock")
            with bloqueo_archivo(ruta):
                self.assertTrue(lock.exists())
            self.assertFalse(lock.exists())


if __name__ == "__main__":
    unittest.main()
