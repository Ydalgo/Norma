# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas del actualizador normativo 24 h respaldado por SQLite."""

import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from norma.core.actualizador_normativo import (
    agregar_fuente,
    comprobar_normativa,
    establecer_activa,
    listar_fuentes,
    marcar_adaptada,
)


class TestActualizadorNormativo(unittest.TestCase):
    def _db_tmp(self, tmp: str) -> Path:
        return Path(tmp) / "norma_global.db"

    def test_siembra_fuentes_base_y_crud(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = self._db_tmp(tmp)
            res = listar_fuentes(db)
            self.assertEqual(res["estado"], "ok")
            ids = {f["id"] for f in res["evidencia"]["fuentes"]}
            self.assertIn("RD-311-2022", ids)
            self.assertIn("REG-2024-1689", ids)

            add = agregar_fuente(
                "CUSTOM-01",
                "Norma Interna",
                "https://ejemplo.local/norma",
                jurisdiccion="ES",
                notas="Prueba",
                db_path=db,
            )
            self.assertEqual(add["estado"], "ok")

            off = establecer_activa("CUSTOM-01", False, db_path=db)
            self.assertFalse(off["evidencia"]["fuente"]["activo"])
            self.assertEqual(off["evidencia"]["fuente"]["ultimo_estado"], "desactivada")

            on = establecer_activa("CUSTOM-01", True, db_path=db)
            self.assertTrue(on["evidencia"]["fuente"]["activo"])

    def test_comprobacion_24h_cambio_y_marcar_adaptada(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = self._db_tmp(tmp)
            t0 = datetime(2026, 12, 25, 10, 0, 0, tzinfo=timezone.utc)
            version_actual = {"texto": b"v1"}

            def fetcher(_url: str, _timeout: int) -> bytes:
                return version_actual["texto"]

            # 1) Primera pasada: registra linea base
            r1 = comprobar_normativa(db, ahora=t0, fetcher=fetcher)
            self.assertEqual(r1["estado"], "ok")
            self.assertEqual(r1["evidencia"]["consultadas"], 5)

            # 2) Dentro de las 24 h: no vuelve a consultar red
            r2 = comprobar_normativa(
                db, ahora=t0 + timedelta(hours=2), fetcher=fetcher
            )
            self.assertEqual(r2["evidencia"]["consultadas"], 0)
            self.assertEqual(r2["evidencia"]["omitidas_por_ttl_24h"], 5)

            # 3) Pasadas 24 h con cambio: avisa REG-002 (no adaptada)
            version_actual["texto"] = b"v2-actualizada"
            r3 = comprobar_normativa(
                db, ahora=t0 + timedelta(hours=25), fetcher=fetcher
            )
            self.assertEqual(r3["estado"], "incidencias")
            self.assertTrue(all(i["identificador"] == "REG-002" for i in r3["incidencias"]))
            self.assertEqual(r3["resumen"]["fallidos"], 0)
            self.assertEqual(r3["resumen"]["advertencias"], 5)

            # 4) Al marcar como adaptada, vuelve a estar al dia
            marcar_adaptada("RD-311-2022", db_path=db)
            r4 = comprobar_normativa(
                db, ahora=t0 + timedelta(hours=26), fetcher=fetcher
            )
            self.assertEqual(r4["resumen"]["advertencias"], 4)

    def test_sin_conexion_emite_reg_001(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = self._db_tmp(tmp)
            t0 = datetime(2026, 12, 25, 10, 0, 0, tzinfo=timezone.utc)

            def fetcher_roto(_url: str, _timeout: int) -> bytes:
                raise OSError("sin conexion")

            res = comprobar_normativa(db, ahora=t0, fetcher=fetcher_roto)
            self.assertEqual(res["estado"], "incidencias")
            self.assertEqual(res["resumen"]["fallidos"], 0)
            self.assertEqual(res["resumen"]["advertencias"], 5)
            self.assertTrue(all(i["identificador"] == "REG-001" for i in res["incidencias"]))

    def test_ignora_ruido_html_cosmetico_y_detecta_cambio_texto(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = self._db_tmp(tmp)
            t0 = datetime(2026, 12, 25, 10, 0, 0, tzinfo=timezone.utc)
            html_actual = {
                "data": (
                    b"<!doctype html><html><head><script>var t=1;</script></head>"
                    b"<body><!-- v1 --><p>Articulo 1. Texto legal.</p></body></html>"
                )
            }

            def fetcher(_url: str, _timeout: int) -> bytes:
                return html_actual["data"]

            r1 = comprobar_normativa(db, ahora=t0, fetcher=fetcher)
            self.assertEqual(r1["estado"], "ok")

            # Cambio puramente cosmetico: comentario, script y espacios
            html_actual["data"] = (
                b"<!doctype html><html><head><script>var t=999;</script></head>"
                b"<body><!-- timestamp 2026-12-26 -->   <p>Articulo 1.   Texto legal.</p>\n</body></html>"
            )
            r2 = comprobar_normativa(
                db, ahora=t0 + timedelta(hours=25), fetcher=fetcher
            )
            self.assertEqual(r2["estado"], "ok")
            self.assertEqual(r2["resumen"]["advertencias"], 0)

            # Cambio real de texto legal: si avisa REG-002
            html_actual["data"] = (
                b"<!doctype html><html><body><p>Articulo 1. Texto legal modificado.</p></body></html>"
            )
            r3 = comprobar_normativa(
                db, ahora=t0 + timedelta(hours=50), fetcher=fetcher
            )
            self.assertEqual(r3["estado"], "incidencias")
            self.assertTrue(all(i["identificador"] == "REG-002" for i in r3["incidencias"]))


if __name__ == "__main__":
    unittest.main()
