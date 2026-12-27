# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias e integración CLI para F5.4 (esquema, perfiles y reglas locales)."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from norma.cli import main as cli_main
from norma.core.config_esquema import (
    cargar_reglas_locales,
    evaluar_reglas_locales,
    fijar_clave_config,
    perfil_efectivo,
    validar_config,
)


class TestF54Personalizacion(unittest.TestCase):
    """Verifica validación de esquema, bloqueo inmutable, perfiles y reglas locales."""

    def test_validar_config_vacia_y_perfil_defecto(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = validar_config(tmp)
            self.assertTrue(res["ok"])
            self.assertEqual(res["evidencia"]["perfil"]["nombre"], "estandar")
            self.assertEqual(perfil_efectivo({"perfil": "invalido"})["nombre"], "estandar")

    def test_fijar_clave_anidada_y_bloquear_inmutables(self):
        with tempfile.TemporaryDirectory() as tmp:
            r1 = fijar_clave_config(tmp, "estructura.nivel", "basica")
            self.assertTrue(r1["ok"])
            r2 = fijar_clave_config(tmp, "perfil", "estricto")
            self.assertTrue(r2["ok"])
            self.assertEqual(r2["evidencia"]["perfil"]["nombre"], "estricto")

            r_block = fijar_clave_config(tmp, "desactivar_seguridad", "true")
            self.assertFalse(r_block["ok"])
            self.assertEqual(r_block["incidencias"][0]["identificador"], "CFG-001")

            r_bad_perfil = fijar_clave_config(tmp, "perfil", "ninguno")
            self.assertFalse(r_bad_perfil["ok"])
            self.assertEqual(r_bad_perfil["incidencias"][0]["identificador"], "CFG-005")

    def test_bloquea_comodin_total_en_seguridad_excluir(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / ".norma" / "config.json"
            cfg.parent.mkdir(parents=True)
            cfg.write_text(json.dumps({"seguridad": {"excluir": ["**"]}}), encoding="utf-8")
            res = validar_config(tmp)
            self.assertFalse(res["ok"])
            self.assertEqual(res["incidencias"][0]["identificador"], "CFG-003")

    def test_reglas_locales_requiere_archivo_y_patron_prohibido(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            reglas_dir = root / ".norma" / "reglas"
            reglas_dir.mkdir(parents=True)
            (reglas_dir / "equipo.json").write_text(
                json.dumps([
                    {"id": "PRJ-001", "severidad": "error", "requiere_archivo": "docs/RUNBOOK.md"},
                    {"id": "PRJ-002", "severidad": "advertencia", "archivos": "src/*.py", "patron_prohibido": "TODO:"},
                ]),
                encoding="utf-8",
            )
            (root / "src").mkdir()
            (root / "src" / "app.py").write_text("# TODO: limpiar\n", encoding="utf-8")
            self.assertEqual(len(cargar_reglas_locales(root)), 2)
            incs = evaluar_reglas_locales(root)
            ids = {i["identificador"] for i in incs}
            self.assertEqual(ids, {"PRJ-001", "PRJ-002"})

    def test_cli_config_validar_y_fijar(self):
        with tempfile.TemporaryDirectory() as tmp:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc1 = cli_main(["--repo", tmp, "config", "fijar", "perfil", "legacy"])
                rc2 = cli_main(["--repo", tmp, "config", "validar"])
            self.assertEqual((rc1, rc2), (0, 0))
            lineas = [json.loads(ln) for ln in buf.getvalue().strip().splitlines()]
            self.assertEqual(lineas[1]["evidencia"]["perfil"]["nombre"], "legacy")


if __name__ == "__main__":
    unittest.main()
