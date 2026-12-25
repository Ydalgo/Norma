# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas de preferencias editables en fichero aparte y puertos dinamicos."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from norma.core.preferencias import (
    cargar_preferencias,
    crear_plantilla_preferencias,
    establecer_preferencia,
    restablecer_preferencias,
    ruta_preferencias,
)
from norma.core.puertos import (
    puerto_esta_libre,
    resolver_puerto_servicio,
    seleccionar_puerto_libre,
)

_RAIZ = Path(__file__).resolve().parents[1]


class TestPreferencias(unittest.TestCase):
    def test_valores_defecto_es_y_licencia(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"NORMA_HOME": str(Path(tmp) / "home")}):
                datos = cargar_preferencias(tmp)
        self.assertEqual(datos["idioma"], "es-ES")
        self.assertEqual(datos["pais"], "ES")
        self.assertEqual(datos["licencia_preset"], "dual-eupl-agpl-only")
        self.assertEqual(datos["licencia_spdx"], "EUPL-1.2 OR AGPL-3.0-only")
        self.assertTrue(datos["auto_actualizar"])
        self.assertTrue(datos["auto_integraciones"])
        self.assertIsNone(datos["puerto_preferido"])

    def test_precedencia_global_sobre_defecto_y_proyecto_sobre_global(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            home = base / "home"
            repo = base / "repo"
            repo.mkdir()
            with mock.patch.dict(os.environ, {"NORMA_HOME": str(home)}):
                establecer_preferencia("idioma", "en-US", repo, ambito="global")
                establecer_preferencia("pais", "MX", repo, ambito="global")
                establecer_preferencia("idioma", "es-ES", repo, ambito="proyecto")
                efectivo = cargar_preferencias(repo)
        self.assertEqual(efectivo["idioma"], "es-ES")
        self.assertEqual(efectivo["pais"], "MX")

    def test_init_no_sobrescribe_y_reset_restaura(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            with mock.patch.dict(os.environ, {"NORMA_HOME": str(base / "home")}):
                ruta, creado = crear_plantilla_preferencias(base, ambito="proyecto")
                self.assertTrue(creado)
                self.assertEqual(ruta, ruta_preferencias(base, "proyecto"))
                establecer_preferencia("puerto_preferido", "8765", base, ambito="proyecto")
                _, creado2 = crear_plantilla_preferencias(base, ambito="proyecto")
                self.assertFalse(creado2)
                self.assertEqual(cargar_preferencias(base)["puerto_preferido"], 8765)
                restablecer_preferencias(base, ambito="proyecto")
                self.assertIsNone(cargar_preferencias(base)["puerto_preferido"])

    def test_cli_preferencias_y_puerto(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            env = dict(os.environ, NORMA_HOME=str(base / "home"))
            proc_init = subprocess.run(
                [sys.executable, "-m", "norma", "--repo", str(base), "preferencias", "init"],
                cwd=str(_RAIZ),
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(proc_init.returncode, 0, proc_init.stderr)
            salida = json.loads(proc_init.stdout)
            self.assertTrue(salida["ok"])
            self.assertTrue(salida["evidencia"]["creado"])

            proc_set = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "norma",
                    "--repo",
                    str(base),
                    "preferencias",
                    "fijar",
                    "--clave",
                    "pais",
                    "--valor",
                    "AR",
                ],
                cwd=str(_RAIZ),
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(proc_set.returncode, 0, proc_set.stderr)
            self.assertEqual(json.loads(proc_set.stdout)["evidencia"]["valor"], "AR")

            proc_port = subprocess.run(
                [sys.executable, "-m", "norma", "--repo", str(base), "puerto", "resolver"],
                cwd=str(_RAIZ),
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(proc_port.returncode, 0, proc_port.stderr)
            puerto = json.loads(proc_port.stdout)["evidencia"]["puerto"]
            self.assertIsInstance(puerto, int)
            self.assertGreater(puerto, 0)


class TestPuertosDinamicos(unittest.TestCase):
    def test_si_puerto_ocupado_selecciona_otro_libre(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as ocupado:
            ocupado.bind(("127.0.0.1", 0))
            ocupado.listen(1)
            puerto_ocupado = ocupado.getsockname()[1]
            self.assertFalse(puerto_esta_libre(puerto_ocupado))
            alternativo = seleccionar_puerto_libre(preferido=puerto_ocupado)
            self.assertNotEqual(alternativo, puerto_ocupado)
            self.assertTrue(puerto_esta_libre(alternativo))

    def test_resolver_usa_preferencia_y_marca_reasignado(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            with mock.patch.dict(os.environ, {"NORMA_HOME": str(base / "home")}):
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as ocupado:
                    ocupado.bind(("127.0.0.1", 0))
                    ocupado.listen(1)
                    puerto_ocupado = ocupado.getsockname()[1]
                    establecer_preferencia(
                        "puerto_preferido", puerto_ocupado, base, ambito="proyecto"
                    )
                    res = resolver_puerto_servicio(base)
        self.assertTrue(res["reasignado"])
        self.assertEqual(res["puerto_preferido"], puerto_ocupado)
        self.assertNotEqual(res["puerto"], puerto_ocupado)


if __name__ == "__main__":
    unittest.main()
