# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas aisladas del contrato norma/v1, ecosistema, update e integraciones."""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from norma import actualizador, dependencias, tokens as modulo_tokens
from norma import __version__
from norma.core.output import SCHEMA, build_result, compactar, emit
from norma.ecosistema import diagnosticar_entorno, obtener_version_info

RAIZ = Path(__file__).resolve().parents[1]


def _ejecutar_cli(args: list[str], *, cwd: Path | None = None) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(RAIZ) + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run(
        [sys.executable, "-m", "norma", *args],
        cwd=str(cwd or RAIZ),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=120,
    )


def _repo_git_temporal(raiz: Path) -> Path:
    repo = raiz / "repo"
    repo.mkdir()
    (repo / "README.md").write_text("# demo\n", encoding="utf-8")
    git = shutil.which("git")
    if not git:
        return repo
    subprocess.run([git, "init", "-q"], cwd=repo, check=True, timeout=30)
    subprocess.run([git, "config", "user.email", "t@example.com"], cwd=repo, check=True, timeout=30)
    subprocess.run([git, "config", "user.name", "Test"], cwd=repo, check=True, timeout=30)
    subprocess.run([git, "add", "-A"], cwd=repo, check=True, timeout=30)
    subprocess.run([git, "commit", "-q", "-m", "init"], cwd=repo, check=True, timeout=30)
    return repo


class TestEnvelopeV1(unittest.TestCase):
    def test_campos_nuevos_schema_ok_y_evidencia_estructurada(self):
        resultado = build_result(
            tipo="estado",
            estado="ok",
            resumen={"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0},
            incidencias=[],
            evidencia={"rama": "main", "cambios": []},
        )
        self.assertEqual(resultado["schema"], SCHEMA)
        self.assertEqual(SCHEMA, "norma/v1")
        self.assertIs(resultado["ok"], True)
        self.assertEqual(resultado["version"], 1)
        self.assertIsInstance(resultado["evidencia"], dict)
        self.assertEqual(resultado["evidencia"]["rama"], "main")

    def test_ok_falso_con_error_o_fallidos(self):
        error = build_result(
            tipo="error",
            estado="error",
            resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
            incidencias=[],
            evidencia="error",
        )
        self.assertFalse(error["ok"])
        fallo = build_result(
            tipo="verificacion",
            estado="ok",
            resumen={"verificados": 1, "superados": 0, "fallidos": 1, "advertencias": 0},
            incidencias=[],
            evidencia="fallo",
        )
        self.assertFalse(fallo["ok"])

    def test_evidencia_json_no_se_doble_serializa(self):
        lista = build_result(
            tipo="estado",
            estado="ok",
            resumen={"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0},
            incidencias=[],
            evidencia='[{"a": 1}]',
        )
        self.assertEqual(lista["evidencia"], [{"a": 1}])
        texto = build_result(
            tipo="estado",
            estado="ok",
            resumen={"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0},
            incidencias=[],
            evidencia="texto plano",
        )
        self.assertEqual(texto["evidencia"], "texto plano")

    def test_emit_compact_y_pretty(self):
        resultado = build_result(
            tipo="estado",
            estado="ok",
            resumen={"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0},
            incidencias=[],
            evidencia={"x": 1},
        )
        compacto = emit(resultado, compact=True)
        self.assertNotIn("\n", compacto)
        self.assertNotIn(": ", compacto)
        self.assertIsInstance(json.loads(compacto)["evidencia"], dict)
        bonito = emit(resultado, pretty=True)
        self.assertIn("\n  ", bonito)
        self.assertEqual(json.loads(bonito)["evidencia"]["x"], 1)

    def test_compactar_conserva_evidencia_estructurada(self):
        incidencias = [
            {
                "identificador": f"X-{i}",
                "tipo": "seguridad",
                "severidad": "error",
                "referencia": f"f{i}.py",
                "detalle": "clave hardcodeada",
            }
            for i in range(30)
        ]
        resultado = build_result(
            tipo="seguridad",
            estado="error",
            resumen={"verificados": 30, "superados": 0, "fallidos": 30, "advertencias": 0},
            incidencias=incidencias,
            evidencia={"ok": 1},
        )
        compacto = compactar(resultado)
        self.assertEqual(len(compacto["incidencias"]), 20)
        self.assertIsInstance(compacto["evidencia"], dict)
        self.assertEqual(compacto["evidencia"]["resumen_compacto"]["total_incidencias"], 30)
        self.assertEqual(compacto["evidencia"]["evidencia_original"], {"ok": 1})


class TestFlagsYSubcomandos(unittest.TestCase):
    def test_flag_version_corto(self):
        salida = _ejecutar_cli(["-V"])
        self.assertEqual(salida.returncode, 0)
        self.assertEqual(salida.stdout.strip(), f"norma {__version__}")

    def test_subcomando_version_json_limpio(self):
        salida = _ejecutar_cli(["version"])
        self.assertEqual(salida.returncode, 0, salida.stderr)
        self.assertEqual(salida.stderr.strip(), "")
        datos = json.loads(salida.stdout)
        self.assertEqual(datos["schema"], "norma/v1")
        self.assertIs(datos["ok"], True)
        self.assertEqual(datos["tipo"], "version")
        self.assertIsInstance(datos["evidencia"], dict)
        self.assertIn("gt", datos["evidencia"]["herramientas"])
        self.assertIn("gtm", datos["evidencia"]["herramientas"])

    def test_compact_pretty_y_modo_governance(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = _repo_git_temporal(Path(tmp))

            compacto = _ejecutar_cli(["--compact", "estado", "--repo", str(repo)])
            self.assertEqual(compacto.returncode, 0, compacto.stderr)
            self.assertEqual(len(compacto.stdout.strip().splitlines()), 1)
            self.assertIsInstance(json.loads(compacto.stdout)["evidencia"], dict)

            governance = _ejecutar_cli(["--modo", "governance", "estado", "--repo", str(repo)])
            self.assertEqual(governance.returncode, 0, governance.stderr)
            self.assertIn("\n  ", governance.stdout)
            self.assertIsInstance(json.loads(governance.stdout)["evidencia"], dict)

            override = _ejecutar_cli(
                ["--modo", "governance", "--compact", "estado", "--repo", str(repo)]
            )
            self.assertEqual(override.returncode, 0, override.stderr)
            self.assertEqual(len(override.stdout.strip().splitlines()), 1)
            self.assertEqual(json.loads(override.stdout)["estado"], "ok")

    def test_repo_global_antes_del_subcomando(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = _repo_git_temporal(Path(tmp))
            salida = _ejecutar_cli(["--repo", str(repo), "estado"])
            self.assertEqual(salida.returncode, 0, salida.stderr)
            datos = json.loads(salida.stdout)
            self.assertEqual(datos["tipo"], "estado")
            self.assertIn("evidencia", datos)
            self.assertTrue((repo / ".norma" / "runs.jsonl").is_file())


class TestDoctor(unittest.TestCase):
    def test_doctor_no_crea_norma_ni_migra(self):
        with tempfile.TemporaryDirectory() as tmp:
            resultado = diagnosticar_entorno(tmp)
            self.assertEqual(resultado["schema"], "norma/v1")
            self.assertEqual(resultado["tipo"], "doctor")
            evidencia = resultado["evidencia"]
            self.assertIsInstance(evidencia, dict)
            for clave in ("python", "norma_dir", "migraciones", "herramientas", "ecosistema"):
                self.assertIn(clave, evidencia)
            self.assertFalse((Path(tmp) / ".norma").exists())
            self.assertFalse(evidencia["norma_dir"]["existe"])

    def test_doctor_detecta_migraciones_pendientes_en_solo_lectura(self):
        with tempfile.TemporaryDirectory() as tmp:
            capa = Path(tmp) / ".norma"
            capa.mkdir()
            db = capa / "project.db"
            conn = sqlite3.connect(db)
            conn.execute(
                "CREATE TABLE schema_version ("
                "scope TEXT PRIMARY KEY, version INTEGER NOT NULL, "
                "applied_at TEXT NOT NULL, description TEXT)"
            )
            conn.execute(
                "INSERT INTO schema_version (scope, version, applied_at, description) "
                "VALUES ('project', 1, '2026-01-01', 'inicial')"
            )
            conn.commit()
            conn.close()
            antes = db.read_bytes()

            resultado = diagnosticar_entorno(tmp)
            mig = resultado["evidencia"]["migraciones"]["project"]
            self.assertTrue(mig["exists"])
            self.assertEqual(mig["current_version"], 1)
            self.assertGreater(mig["pending"], 0)
            self.assertFalse(mig["up_to_date"])
            self.assertEqual(db.read_bytes(), antes)
            self.assertIn("ECO-004", [i["identificador"] for i in resultado["incidencias"]])

    def test_doctor_sqlite_corrupta_no_lanza(self):
        with tempfile.TemporaryDirectory() as tmp:
            capa = Path(tmp) / ".norma"
            capa.mkdir()
            (capa / "project.db").write_bytes(b"esto no es sqlite")
            resultado = diagnosticar_entorno(tmp)
            self.assertEqual(resultado["tipo"], "doctor")
            self.assertTrue(resultado["evidencia"]["migraciones"]["project"]["error"])


class TestIntegraciones(unittest.TestCase):
    def _home_con_agentes(self, raiz: Path) -> Path:
        home = raiz / "home"
        for rel in (".gemini", ".codex", ".claude", ".config/opencode", ".cursor", ".dsh"):
            (home / rel).mkdir(parents=True)
        (home / ".codex" / "AGENTS.md").write_text("original-codex", encoding="utf-8")
        (home / ".claude" / "CLAUDE.md").write_text("original-claude", encoding="utf-8")
        return home

    def test_sincronizacion_idempotente_y_no_destructiva(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            home = self._home_con_agentes(raiz)
            primera = actualizador.sincronizar_integraciones(home=home)
            acciones = {i["agente"]: i["accion"] for i in primera}
            for agente in ("antigravity", "opencode", "codex", "claude_code", "cursor", "deepseek_harness"):
                self.assertEqual(acciones[agente], "actualizado", acciones)
                self.assertTrue(all(a["existe"] for a in primera[[x["agente"] for x in primera].index(agente)]["archivos"]))

            ruta_skill = home / ".config" / "opencode" / "skills" / "norma" / "SKILL.md"
            self.assertTrue(ruta_skill.is_file())
            contenido = ruta_skill.read_text(encoding="utf-8")
            self.assertIn("Uso obligatorio de NORMA", contenido)
            self.assertIn(__version__, contenido)

            plugin = home / ".gemini" / "config" / "plugins" / "norma"
            self.assertTrue((plugin / "plugin.json").is_file())
            self.assertTrue((plugin / "skills" / "norma" / "SKILL.md").is_file())
            self.assertTrue((plugin / "rules" / "AGENTS.md").is_file())
            self.assertEqual((home / ".codex" / "AGENTS.md").read_text(encoding="utf-8"), "original-codex")
            self.assertEqual((home / ".claude" / "CLAUDE.md").read_text(encoding="utf-8"), "original-claude")

            segunda = actualizador.sincronizar_integraciones(home=home)
            self.assertTrue(all(i["accion"] == "sin_cambios" for i in segunda if i["detectado"]))

            ruta_skill.write_text("alterado", encoding="utf-8")
            check = actualizador.sincronizar_integraciones(home=home, check_only=True)
            item = next(i for i in check if i["agente"] == "opencode")
            self.assertFalse(item["al_dia"])
            self.assertEqual(item["accion"], "pendiente")
            self.assertEqual(ruta_skill.read_text(encoding="utf-8"), "alterado")

            reparada = actualizador.sincronizar_integraciones(home=home)
            item = next(i for i in reparada if i["agente"] == "opencode")
            self.assertEqual(item["accion"], "actualizado")
            self.assertEqual(ruta_skill.read_text(encoding="utf-8"), contenido)

    def test_cli_integrar_home_aislado(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            (home / ".codex").mkdir(parents=True)
            salida = _ejecutar_cli(["--compact", "integrar", "--home", str(home)])
            self.assertEqual(salida.returncode, 0, salida.stderr)
            datos = json.loads(salida.stdout)
            self.assertEqual(datos["tipo"], "integracion")
            self.assertEqual(datos["schema"], "norma/v1")
            self.assertTrue((home / ".codex" / "skills" / "norma" / "SKILL.md").is_file())


class TestUpdate(unittest.TestCase):
    def test_update_check_no_escribe(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            repo = raiz / "repo"
            repo.mkdir()
            home = raiz / "home"
            (home / ".codex").mkdir(parents=True)
            tools = raiz / "tools"
            with mock.patch.object(actualizador.shutil, "which", return_value=None):
                info = actualizador.ejecutar_actualizacion(
                    repo,
                    check_only=True,
                    pull=True,
                    home=home,
                    tools_dir=tools,
                )
            self.assertEqual(info["modo"], "check")
            self.assertTrue(info["git"].get("skipped"))
            self.assertFalse((home / ".codex" / "skills" / "norma" / "SKILL.md").exists())
            self.assertFalse((repo / ".norma").exists())
            self.assertIn("gt", info["pilares_faltantes"])
            integracion = next(i for i in info["integraciones"] if i["agente"] == "codex")
            self.assertTrue(integracion["detectado"])
            self.assertFalse(integracion["al_dia"])
            self.assertEqual(integracion["accion"], "pendiente")

    def test_update_aplica_integraciones_sin_red(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            repo = raiz / "repo"
            repo.mkdir()
            home = raiz / "home"
            (home / ".claude").mkdir(parents=True)
            with mock.patch.object(actualizador.shutil, "which", return_value=None):
                info = actualizador.ejecutar_actualizacion(
                    repo,
                    check_only=False,
                    pull=False,
                    home=home,
                    tools_dir=raiz / "tools",
                )
            self.assertTrue(info["ok"])
            self.assertTrue(info["git"]["skipped"])
            item = next(i for i in info["integraciones"] if i["agente"] == "claude_code")
            self.assertEqual(item["accion"], "actualizado")
            self.assertTrue((home / ".claude" / "skills" / "norma" / "SKILL.md").is_file())

    def test_install_missing_pilar_mockeado(self):
        with tempfile.TemporaryDirectory() as tmp:
            tools = Path(tmp) / "tools"
            with mock.patch.object(
                actualizador,
                "_run_cmd",
                side_effect=[(0, "clonado", ""), (0, "instalado", "")],
            ) as run_cmd, mock.patch.object(
                actualizador.shutil, "which", side_effect=[None, "/fake/bin/gt"]
            ):
                info = actualizador.gestion_pilar(
                    "gt",
                    tools_dir=tools,
                    check_only=False,
                    install_missing=True,
                    python_bin="python",
                )
            self.assertTrue(info["ok"])
            self.assertTrue(info["instalada"])
            self.assertEqual(info["accion"], "instalada_desde_github")
            self.assertEqual(run_cmd.call_count, 2)
            clone_cmd = run_cmd.call_args_list[0][0][0]
            self.assertEqual(clone_cmd[:2], ["git", "clone"])
            pip_cmd = run_cmd.call_args_list[1][0][0]
            self.assertEqual(pip_cmd[:4], ["python", "-m", "pip", "install"])
            self.assertNotIn("-e", pip_cmd)

    def test_puntero_repo_origen_y_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            norma_home = base / "norma_home"
            repo = base / "norma_repo"
            (repo / "NORMA").mkdir(parents=True)
            (repo / "NORMA" / "pyproject.toml").write_text("[project]\nname='norma'\n", encoding="utf-8")
            repo_env = base / "norma_repo_env"
            (repo_env / "NORMA").mkdir(parents=True)
            (repo_env / "NORMA" / "pyproject.toml").write_text("[project]\nname='norma'\n", encoding="utf-8")

            with mock.patch.dict(
                os.environ,
                {
                    "NORMA_HOME": str(norma_home),
                    "NORMA_CONFIG_DIR": str(base / "cfg"),
                    "NORMA_USER_DATA_DIR": str(norma_home),
                },
                clear=False,
            ):
                os.environ.pop("NORMA_PROJECT_ROOT", None)
                puntero = dependencias.guardar_repo_origen(repo)
                self.assertIsNotNone(puntero)
                self.assertEqual(actualizador.resolver_raiz_proyecto(), (repo.resolve(), "config_json"))

                with mock.patch.dict(os.environ, {"NORMA_PROJECT_ROOT": str(repo_env)}, clear=False):
                    self.assertEqual(actualizador.resolver_raiz_proyecto(), (repo_env.resolve(), "env"))

    def test_update_reinstala_no_editable_tras_pull(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            repo = base / "norma_repo"
            (repo / ".git").mkdir(parents=True)
            (repo / "NORMA").mkdir(parents=True)
            (repo / "NORMA" / "pyproject.toml").write_text("[project]\nname='norma'\n", encoding="utf-8")
            home = base / "home"
            with mock.patch.object(
                actualizador,
                "_run_cmd",
                side_effect=[(0, "Already up to date.", ""), (0, "installed", "")],
            ) as run_cmd, mock.patch.object(actualizador.shutil, "which", return_value=None):
                info = actualizador.ejecutar_actualizacion(
                    repo,
                    check_only=False,
                    pull=True,
                    reinstall=True,
                    update_integrations=False,
                    home=home,
                    tools_dir=base / "tools",
                    python_bin="python",
                )
            self.assertTrue(info["ok"])
            self.assertTrue(info["reinstalacion"]["ok"])
            self.assertFalse(info["reinstalacion"]["editable"])
            pip_cmd = run_cmd.call_args_list[1][0][0]
            self.assertEqual(pip_cmd[:4], ["python", "-m", "pip", "install"])
            self.assertNotIn("-e", pip_cmd)

    def test_uninstall_preserva_datos_salvo_purge(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            norma_home = base / "norma_home"
            norma_home.mkdir()
            puntero = norma_home / dependencias.PROJECT_ROOT_FILE_NAME
            puntero.write_text("C:\\fake\\norma\n", encoding="utf-8")
            datos = norma_home / "global"
            datos.mkdir()
            (datos / "norma_global.db").write_bytes(b"db")
            home = base / "home"
            (home / ".codex" / "skills" / "norma").mkdir(parents=True)
            (home / ".codex" / "skills" / "norma" / "SKILL.md").write_text("regla", encoding="utf-8")

            with mock.patch.dict(os.environ, {"NORMA_HOME": str(norma_home)}, clear=False):
                check = actualizador.ejecutar_desinstalacion(
                    check_only=True,
                    remove_integrations=True,
                    remove_package=True,
                    purge=False,
                    home=home,
                )
                self.assertTrue(check["ok"])
                self.assertTrue(puntero.exists())
                self.assertTrue((home / ".codex" / "skills" / "norma" / "SKILL.md").exists())

                res = actualizador.ejecutar_desinstalacion(
                    check_only=False,
                    remove_integrations=True,
                    remove_package=False,
                    purge=False,
                    home=home,
                )
                self.assertTrue(res["ok"])
                self.assertFalse(puntero.exists())
                self.assertFalse((home / ".codex" / "skills" / "norma").exists())
                self.assertTrue((datos / "norma_global.db").exists())

                res_purge = actualizador.ejecutar_desinstalacion(
                    check_only=False,
                    remove_integrations=False,
                    remove_package=False,
                    purge=True,
                    home=home,
                )
                self.assertTrue(res_purge["ok"])
                self.assertFalse(norma_home.exists())

    def test_cli_uninstall_check_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            home.mkdir()
            salida = _ejecutar_cli(["--compact", "uninstall", "--check", "--home", str(home)])
            self.assertEqual(salida.returncode, 0, salida.stderr)
            datos = json.loads(salida.stdout)
            self.assertEqual(datos["schema"], "norma/v1")
            self.assertEqual(datos["tipo"], "desinstalacion")
            self.assertEqual(datos["evidencia"]["modo"], "check")

    def test_cli_update_check_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            tools = Path(tmp) / "tools"
            salida = _ejecutar_cli(
                [
                    "--compact",
                    "update",
                    "--check",
                    "--no-pull",
                    "--no-integrations",
                    "--tools-dir",
                    str(tools),
                ],
                cwd=repo,
            )
            self.assertEqual(salida.returncode, 0, salida.stderr)
            self.assertEqual(salida.stderr.strip(), "")
            datos = json.loads(salida.stdout)
            self.assertEqual(datos["schema"], "norma/v1")
            self.assertEqual(datos["tipo"], "actualizacion")
            evidencia = datos["evidencia"]
            self.assertEqual(evidencia["modo"], "check")
            self.assertTrue(evidencia["git"]["skipped"])
            self.assertEqual(evidencia["integraciones"], [])
            self.assertIn("project_root", evidencia)


class TestDelegacion(unittest.TestCase):
    def test_delegar_gt_parsea_json(self):
        class Proc:
            returncode = 0
            stdout = '{"ok": true, "data": {"ahorro": 10}}'
            stderr = ""

        with mock.patch.object(dependencias.shutil, "which", return_value="/fake/gt"), mock.patch.object(
            dependencias.subprocess, "run", return_value=Proc()
        ) as run:
            res = dependencias.delegar_gt(["report", "--limit", "5"], cwd=".")
        self.assertTrue(res["delegado"])
        self.assertTrue(res["ok"])
        self.assertEqual(res["json_data"]["data"]["ahorro"], 10)
        self.assertEqual(run.call_args[0][0][0], "/fake/gt")

    def test_delegar_sin_herramienta(self):
        with mock.patch.object(dependencias.shutil, "which", return_value=None):
            res = dependencias.delegar_gtm(["git", "status"])
        self.assertFalse(res["delegado"])
        self.assertFalse(res["ok"])
        self.assertIn("sugerencia", res)

    def test_medir_tokens_expone_delegacion(self):
        resultado_base = build_result(
            tipo="contexto",
            estado="ok",
            resumen={"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 1},
            incidencias=[],
            evidencia={"normas_relevantes": []},
        )
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "README.md").write_text("demo\n", encoding="utf-8")
            with mock.patch.object(modulo_tokens, "generar_contexto", return_value=resultado_base), mock.patch.object(
                modulo_tokens, "disponible", return_value=True
            ), mock.patch.object(
                modulo_tokens,
                "delegar_gt",
                return_value={"ok": True, "delegado": True, "exit_code": 0, "json_data": {"ok": True}},
            ):
                res = modulo_tokens.medir_tokens(tmp, "contexto")
        delegacion = res["evidencia"]["delegacion"]
        self.assertTrue(delegacion["tokens"]["delegado"])
        self.assertTrue(delegacion["tokens"]["ok"])
        self.assertTrue(delegacion["git"]["disponible"])
        self.assertIn("ahorro_pct", res["evidencia"])


class TestFuenteUnica(unittest.TestCase):
    """Pruebas anti-deriva: identidad, rutas, overrides y activos web."""

    def test_version_unica_en_paquete_pyproject_y_mcp(self):
        from norma.mcp.server import SERVER_INFO

        self.assertEqual(__version__, dependencias.APP_VERSION)
        self.assertEqual(SERVER_INFO["version"], __version__)
        pyproject = (RAIZ / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn(f'version = "{__version__}"', pyproject)

    def test_registro_ecosistema_proviene_de_dependencias(self):
        self.assertIs(actualizador.REPOS_ECOSISTEMA, dependencias.REPOS_ECOSISTEMA)
        self.assertIs(actualizador.DIR_TOOLS_DEFECTO, dependencias.DIR_TOOLS_DEFECTO)

    def test_override_de_repo_ecosistema(self):
        with mock.patch.dict(
            os.environ,
            {"GT_REPO_GT": "https://example.invalid/guarda-tokens.git"},
        ):
            self.assertEqual(
                dependencias.repo_url_ecosistema("gt"),
                "https://example.invalid/guarda-tokens.git",
            )

    def test_rutas_y_tools_dir_respetan_overrides_de_entorno(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            entorno = {
                "NORMA_HOME": str(base / "casa-norma"),
                "GT_TOOLS_DIR": str(base / "tools"),
            }
            with mock.patch.dict(os.environ, entorno):
                self.assertEqual(
                    dependencias.ruta_db_global_defecto(),
                    base / "casa-norma" / "global" / "norma_global.db",
                )
                self.assertEqual(
                    dependencias.directorio_backups_defecto(),
                    base / "casa-norma" / "backups" / "primary",
                )
                self.assertEqual(dependencias.tools_dir_defecto(), base / "tools")

    def test_activos_web_separados_y_empaquetados(self):
        for nombre in (
            dependencias.INFORME_HTML_NAME,
            dependencias.INFORME_CSS_NAME,
            dependencias.INFORME_JS_NAME,
        ):
            ruta = dependencias.ruta_activo_web(nombre)
            self.assertTrue(ruta.is_file(), str(ruta))
            self.assertGreater(ruta.stat().st_size, 0)
        pyproject = (RAIZ / "pyproject.toml").read_text(encoding="utf-8")
        for patron in ('"web/*.html"', '"web/*.css"', '"web/*.js"'):
            self.assertIn(patron, pyproject)

    def test_licencia_unica_only_en_todo_el_repo(self):
        esperada = "EUPL-1.2 OR AGPL-3.0-only"
        self.assertEqual(dependencias.APP_LICENCIA, esperada)
        self.assertEqual(dependencias.LICENCIA_SPDX_DEFECTO, esperada)
        repo_root = RAIZ.parent
        self.assertIn(esperada, (repo_root / "LICENSE").read_text(encoding="utf-8"))
        self.assertIn(esperada, (repo_root / "REUSE.toml").read_text(encoding="utf-8"))
        self.assertIn(esperada, (RAIZ / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertTrue((repo_root / "LICENSES" / "AGPL-3.0-only.txt").is_file())
        self.assertFalse((repo_root / "LICENSES" / "AGPL-3.0-or-later.txt").exists())


if __name__ == "__main__":
    unittest.main()
