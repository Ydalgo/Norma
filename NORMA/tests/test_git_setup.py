# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas de declaración y automatización de Git (`DEPENDENCIAS.md` y `core/git_setup.py`)."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from norma import dependencias
from norma.core.git_setup import asegurar_git, detectar_git, plan_instalacion_git


class TestGitSetupYDependencias(unittest.TestCase):
    """Verifica declaración obligatoria de Git y planes de instalación multiplataforma."""

    def test_git_declarado_como_dependencia_externa_obligatoria(self):
        self.assertIn("git", dependencias.DEPENDENCIAS_EXTERNAS_OBLIGATORIAS)
        self.assertIn("git", dependencias.as_dict()["dependencias_obligatorias"])

    def test_plan_instalacion_windows_linux_macos(self):
        cmd_win = plan_instalacion_git("Windows", which_fn=lambda x: "winget" if x == "winget" else None)
        self.assertIsNotNone(cmd_win)
        self.assertEqual(cmd_win[0], "winget")

        cmd_choco = plan_instalacion_git("Windows", which_fn=lambda x: "choco" if x == "choco" else None)
        self.assertEqual(cmd_choco, ["choco", "install", "git", "-y"])

        cmd_mac = plan_instalacion_git("Darwin", which_fn=lambda x: "brew" if x == "brew" else None)
        self.assertEqual(cmd_mac, ["brew", "install", "git"])

        cmd_lin = plan_instalacion_git("Linux", which_fn=lambda x: "apt-get" if x == "apt-get" else None)
        self.assertIsNotNone(cmd_lin)
        self.assertIn("apt-get", cmd_lin)

    def test_asegurar_git_dry_run_planifica_instalacion_si_falta(self):
        ausente = {
            "disponible": False, "ruta": None, "version": None,
            "user_name": "", "user_email": "", "default_branch": "",
        }
        with (
            patch("norma.core.git_setup.detectar_git", return_value=ausente),
            patch("norma.core.git_setup.plan_instalacion_git", return_value=["winget", "install", "Git.Git"]),
        ):
            res = asegurar_git(instalar=True, configurar=True, dry_run=True)
        self.assertTrue(res["ok"])
        self.assertFalse(res["disponible"])
        self.assertEqual(res["comando_instalacion"], ["winget", "install", "Git.Git"])

    def test_detectar_git_en_entorno_actual(self):
        info = detectar_git()
        self.assertTrue(info["disponible"])
        self.assertIsNotNone(info["ruta"])


if __name__ == "__main__":
    unittest.main()
