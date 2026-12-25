# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas del contrato unificado de instalacion, rutas, auto-update y ciclo de vida."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from norma import actualizador, dependencias
from norma.ecosistema import diagnosticar_entorno


def _crear_repo_norma_falso(base: Path, nombre: str = "norma_repo") -> Path:
    repo = base / nombre
    (repo / ".git").mkdir(parents=True, exist_ok=True)
    (repo / "NORMA").mkdir(parents=True, exist_ok=True)
    (repo / "NORMA" / "pyproject.toml").write_text(
        '[project]\nname = "norma"\nversion = "0.1.0"\n', encoding="utf-8"
    )
    return repo


class TestContratoUnificadoGlobal(unittest.TestCase):
    def test_puntero_project_root_y_rutas_usuario(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            cfg_dir = base / "cfg"
            data_dir = base / "data"
            repo = _crear_repo_norma_falso(base, "repo_cfg")
            repo_env = _crear_repo_norma_falso(base, "repo_env")

            entorno = {
                "NORMA_CONFIG_DIR": str(cfg_dir),
                "NORMA_USER_DATA_DIR": str(data_dir),
            }
            with mock.patch.dict(os.environ, entorno, clear=False):
                os.environ.pop("NORMA_PROJECT_ROOT", None)
                os.environ.pop("NORMA_HOME", None)

                guardado = dependencias.guardar_repo_origen(repo)
                self.assertEqual(guardado, cfg_dir / "config.json")
                self.assertTrue((cfg_dir / "config.json").is_file())
                cfg = json.loads((cfg_dir / "config.json").read_text(encoding="utf-8"))
                self.assertEqual(cfg["project_root"], str(repo.resolve()))
                self.assertEqual(dependencias.obtener_project_root(), repo.resolve())
                self.assertEqual(dependencias.directorio_datos_usuario(), data_dir)
                self.assertEqual(dependencias.norma_home(), data_dir)

                with mock.patch.dict(
                    os.environ, {"NORMA_PROJECT_ROOT": str(repo_env)}, clear=False
                ):
                    self.assertEqual(dependencias.obtener_project_root(), repo_env.resolve())
                    self.assertEqual(
                        actualizador.resolver_raiz_proyecto(), (repo_env.resolve(), "env")
                    )

    def test_ciclo_vida_global_setup_update_doctor_uninstall(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            cfg_dir = base / "cfg"
            data_dir = base / "data"
            home = base / "home"
            (home / ".codex").mkdir(parents=True)
            data_dir.mkdir(parents=True)
            (data_dir / "backups.txt").write_text("conservar", encoding="utf-8")
            repo = _crear_repo_norma_falso(base)

            entorno = {
                "NORMA_CONFIG_DIR": str(cfg_dir),
                "NORMA_USER_DATA_DIR": str(data_dir),
            }
            with mock.patch.dict(os.environ, entorno, clear=False):
                os.environ.pop("NORMA_PROJECT_ROOT", None)
                os.environ.pop("NORMA_HOME", None)

                # 1. setup: guarda puntero, instala no-editable con flags exactos e integra agente
                with mock.patch.object(
                    actualizador, "_run_cmd", return_value=(0, "ok", "")
                ) as run_cmd:
                    res_setup = actualizador.ejecutar_setup(
                        project_root=repo,
                        install=True,
                        update_integrations=True,
                        home=home,
                        python_bin="python",
                    )
                self.assertTrue(res_setup["ok"])
                self.assertTrue((cfg_dir / "config.json").is_file())
                self.assertTrue((home / ".codex" / "skills" / "norma" / "SKILL.md").is_file())
                pip_setup = run_cmd.call_args[0][0]
                self.assertEqual(
                    pip_setup,
                    [
                        "python",
                        "-m",
                        "pip",
                        "install",
                        str(repo.resolve() / "NORMA"),
                        "--no-build-isolation",
                        "--no-deps",
                    ],
                )
                self.assertNotIn("-e", pip_setup)

                # 2. update: ejecuta git pull y reinstala wheel no-editable
                with mock.patch.object(
                    actualizador,
                    "_run_cmd",
                    side_effect=[(0, "Already up to date.", ""), (0, "ok", "")],
                ) as run_cmd, mock.patch.object(actualizador.shutil, "which", return_value=None):
                    res_upd = actualizador.ejecutar_actualizacion(
                        repo,
                        check_only=False,
                        pull=True,
                        reinstall=True,
                        update_integrations=True,
                        home=home,
                        tools_dir=base / "tools",
                        python_bin="python",
                    )
                self.assertTrue(res_upd["ok"])
                self.assertTrue(res_upd["reinstalacion"]["ok"])
                pip_upd = run_cmd.call_args_list[1][0][0]
                self.assertIn("--no-build-isolation", pip_upd)
                self.assertIn("--no-deps", pip_upd)
                self.assertNotIn("-e", pip_upd)

                # 2b. update --no-reinstall: omite pip
                with mock.patch.object(
                    actualizador, "_run_cmd", return_value=(0, "Already up to date.", "")
                ) as run_cmd, mock.patch.object(actualizador.shutil, "which", return_value=None):
                    res_no_reinst = actualizador.ejecutar_actualizacion(
                        repo,
                        check_only=False,
                        pull=True,
                        reinstall=False,
                        update_integrations=False,
                        home=home,
                        tools_dir=base / "tools",
                        python_bin="python",
                    )
                self.assertTrue(res_no_reinst["reinstalacion"]["skipped"])
                self.assertEqual(run_cmd.call_count, 1)

                # 3. doctor: reporta instalacion y rutas
                doc = diagnosticar_entorno(str(repo))
                inst = doc["evidencia"]["instalacion"]
                self.assertIn(inst["modo"], ("global_no_editable", "editable_o_fuente"))
                self.assertTrue(inst["project_root_valido"])
                self.assertEqual(doc["evidencia"]["rutas"]["datos_usuario"], str(data_dir))

                # 4a. uninstall --dry-run: no borra ni llama a pip
                with mock.patch.object(actualizador, "_run_cmd") as run_cmd:
                    res_dry = actualizador.ejecutar_desinstalacion(
                        dry_run=True,
                        remove_integrations=True,
                        remove_package=True,
                        purge=False,
                        home=home,
                        python_bin="python",
                    )
                self.assertTrue(res_dry["ok"])
                self.assertEqual(run_cmd.call_count, 0)
                self.assertTrue((cfg_dir / "config.json").is_file())
                self.assertTrue((home / ".codex" / "skills" / "norma" / "SKILL.md").is_file())

                # 4b. uninstall normal: borra integracion + config.json + pip uninstall; preserva datos
                with mock.patch.object(
                    actualizador, "_run_cmd", return_value=(0, "uninstalled", "")
                ) as run_cmd:
                    res_uni = actualizador.ejecutar_desinstalacion(
                        dry_run=False,
                        remove_integrations=True,
                        remove_package=True,
                        purge=False,
                        home=home,
                        python_bin="python",
                    )
                self.assertTrue(res_uni["ok"])
                self.assertEqual(run_cmd.call_args[0][0], ["python", "-m", "pip", "uninstall", "-y", "norma"])
                self.assertFalse((cfg_dir / "config.json").exists())
                self.assertFalse((home / ".codex" / "skills" / "norma").exists())
                self.assertTrue((data_dir / "backups.txt").is_file())

                # 4c. uninstall --purge: borra tambien la carpeta de datos
                res_purge = actualizador.ejecutar_desinstalacion(
                    dry_run=False,
                    remove_integrations=False,
                    keep_package=True,
                    purge=True,
                    home=home,
                    python_bin="python",
                )
                self.assertTrue(res_purge["ok"])
                self.assertFalse(data_dir.exists())

    def test_auto_update_ttl_24h(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            cfg_dir = base / "cfg"
            data_dir = base / "data"
            repo = _crear_repo_norma_falso(base)
            t0 = datetime(2026, 12, 25, 10, 0, 0, tzinfo=timezone.utc)

            entorno = {
                "NORMA_CONFIG_DIR": str(cfg_dir),
                "NORMA_USER_DATA_DIR": str(data_dir),
            }
            with mock.patch.dict(os.environ, entorno, clear=False):
                os.environ.pop("NORMA_NO_AUTO_UPDATE", None)
                os.environ.pop("NORMA_AUTO_UPDATE_TTL_S", None)

                # 1. Sin timestamp previo -> comprueba remoto y sella ultimo_auto_update
                with mock.patch.object(
                    actualizador,
                    "_run_cmd",
                    side_effect=[(0, "", ""), (0, "0", "")],
                ) as run_cmd:
                    r1 = actualizador.ejecutar_auto_update_ttl(repo, ahora=t0, python_bin="python")
                self.assertEqual(r1["accion"], "sin_cambios")
                self.assertEqual(run_cmd.call_count, 2)
                cfg = dependencias.leer_config_usuario()
                self.assertIn("ultimo_auto_update", cfg)

                # 2. Llamada inmediata -> omitido_ttl con 0 llamadas
                with mock.patch.object(actualizador, "_run_cmd") as run_cmd:
                    r2 = actualizador.ejecutar_auto_update_ttl(
                        repo, ahora=t0 + timedelta(minutes=5), python_bin="python"
                    )
                self.assertEqual(r2["accion"], "omitido_ttl")
                self.assertEqual(run_cmd.call_count, 0)

                # 3. >24h + commits pendientes -> git pull + pip install no-editable
                with mock.patch.object(
                    actualizador,
                    "_run_cmd",
                    side_effect=[(0, "", ""), (0, "2", ""), (0, "updated", ""), (0, "ok", "")],
                ) as run_cmd:
                    r3 = actualizador.ejecutar_auto_update_ttl(
                        repo, ahora=t0 + timedelta(hours=25), python_bin="python"
                    )
                self.assertEqual(r3["accion"], "actualizado")
                pip_cmd = run_cmd.call_args_list[3][0][0]
                self.assertIn("--no-build-isolation", pip_cmd)
                self.assertIn("--no-deps", pip_cmd)
                self.assertNotIn("-e", pip_cmd)

                # 4. NORMA_NO_AUTO_UPDATE=1 -> desactivado con 0 llamadas
                with mock.patch.dict(os.environ, {"NORMA_NO_AUTO_UPDATE": "1"}, clear=False):
                    with mock.patch.object(actualizador, "_run_cmd") as run_cmd:
                        r4 = actualizador.ejecutar_auto_update_ttl(
                            repo, ahora=t0 + timedelta(days=5), python_bin="python"
                        )
                self.assertEqual(r4["accion"], "desactivado")
                self.assertEqual(run_cmd.call_count, 0)

    def test_independencia_y_plantillas_idempotentes(self):
        base_plantillas = Path(__file__).resolve().parents[1] / "norma" / "plantillas" / "integraciones"
        archivos = list(base_plantillas.rglob("*"))
        self.assertGreater(len(archivos), 0)
        for p in archivos:
            if p.is_file():
                texto = p.read_text(encoding="utf-8")
                self.assertNotIn("install-missing", texto)
                self.assertNotIn("pip install -e", texto)

        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            (home / ".codex").mkdir(parents=True)
            with mock.patch.dict(os.environ, {"NORMA_NO_AUTO_INTEGRATIONS": "1"}, clear=False):
                r_off = actualizador.auto_sincronizar_integraciones_si_procede(home=home)
                self.assertEqual(r_off["accion"], "desactivado")
                self.assertFalse((home / ".codex" / "skills" / "norma" / "SKILL.md").exists())

            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("NORMA_NO_AUTO_INTEGRATIONS", None)
                r1 = actualizador.auto_sincronizar_integraciones_si_procede(home=home)
                r2 = actualizador.auto_sincronizar_integraciones_si_procede(home=home)
                self.assertEqual(r1["accion"], "sincronizado")
                self.assertEqual(r2["accion"], "sincronizado")
                codex_r2 = next(i for i in r2["integraciones"] if i["agente"] == "codex")
                self.assertEqual(codex_r2["accion"], "sin_cambios")


if __name__ == "__main__":
    unittest.main()
