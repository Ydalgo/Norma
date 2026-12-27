# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas de regresión para Fase A de remediación (`AUD-001`, `AUD-002`, `AUD-004`)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
import warnings
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from norma.core.actualizador_normativo import (
    _fetcher_stdlib,
    agregar_fuente,
    validar_url_normativa,
)
from norma.core.comandos import _ejecutar_acotado
from norma.core.walker import listar_archivos


class TestFaseARemediacion(unittest.TestCase):
    """Valida cierre de pipes, validación URL/bytes y aislamiento de seguridad.excluir."""

    def test_aud004_ejecutar_acotado_sin_resource_warning(self):
        with warnings.catch_warnings():
            warnings.simplefilter("error", ResourceWarning)
            rc, out_info, err_info = _ejecutar_acotado(
                [sys.executable, "-c", "print('ok')"],
                Path("."),
                10,
            )
        self.assertEqual(rc, 0)
        self.assertIn("ok", out_info["texto"])
        self.assertFalse(err_info["truncado"])

    def test_aud002_rechaza_esquemas_no_http_y_loopback(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "norma.db"
            for mala in ("file:///etc/passwd", "ftp://example.com/a", "http://127.0.0.1/x", "https://localhost/y"):
                ok, _ = validar_url_normativa(mala)
                self.assertFalse(ok, mala)
                res = agregar_fuente("BAD", "Mala", mala, db_path=db)
                self.assertEqual(res["estado"], "error")
                self.assertEqual(res["incidencias"][0]["identificador"], "REG-003")

        ok_pub, _ = validar_url_normativa("https://www.boe.es/buscar/act.php?id=BOE-A-2022-7191")
        self.assertTrue(ok_pub)

    def test_aud002_fetcher_rechaza_payload_excesivo(self):
        class _RespFalsa(BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *args):
                self.close()

        with patch("urllib.request.urlopen", return_value=_RespFalsa(b"x" * 20)):
            with self.assertRaises(ValueError):
                _fetcher_stdlib("https://example.com/norma", timeout=5, max_bytes=10)

    def test_aud001_seguridad_excluir_no_ciega_listar_archivos_global(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".norma").mkdir()
            (root / ".norma" / "config.json").write_text(
                json.dumps({"seguridad": {"excluir": ["oculto.py"]}, "exclude_paths": ["ignorado/**"]}),
                encoding="utf-8",
            )
            (root / "oculto.py").write_text("x = 1\n", encoding="utf-8")
            (root / "ignorado").mkdir()
            (root / "ignorado" / "skip.py").write_text("y = 2\n", encoding="utf-8")
            rels = [p.relative_to(root).as_posix() for p in listar_archivos(root, usar_git=False)]
        self.assertIn("oculto.py", rels)
        self.assertNotIn("ignorado/skip.py", rels)


if __name__ == "__main__":
    unittest.main()
