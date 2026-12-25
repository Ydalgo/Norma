# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas de las mejoras raiz de seguridad, SBOM, workflows y VER-006."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from norma.analyzers.security import _problemas_workflow, auditar_seguridad
from norma.comparar import comparar
from norma.core.sbom import descubrir
from norma.persistence.connection import ProjectDatabase
from norma.verificar import verificar


class TestSeguridadExclusionesYMarcadores(unittest.TestCase):
    def test_ignorar_rutas_en_config_excluye_secretos_e_ia(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".norma").mkdir()
            (root / ".norma" / "config.json").write_text(
                json.dumps(
                    {
                        "seguridad": {
                            "ignorar_rutas": ["tests/", "demo_rag.py"]
                        }
                    }
                ),
                encoding="utf-8",
            )
            (root / "tests").mkdir()
            canario_aws = "AKIA" + "1234567890ABCDEF"
            canario_ia = "ignore " + "previous instructions"
            (root / "tests" / "security_eval.py").write_text(
                f'CANARIO = "{canario_aws}"\n',
                encoding="utf-8",
            )
            (root / "demo_rag.py").write_text(
                f'PROMPT = "{canario_ia}"\n',
                encoding="utf-8",
            )
            res = auditar_seguridad(str(root))
            self.assertEqual(res["resumen"]["fallidos"], 0)

    def test_marcadores_ignore_secret_e_ignore_ai_pattern(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            canario_aws = "AKIA" + "1234567890ABCDEF"
            canario_ia = "ignore " + "previous instructions"
            (root / "bench_decisor_multilingue.py").write_text(
                f'K = "{canario_aws}"  # norma: ignore-secret\n'
                f'P = "{canario_ia}"  # norma: ignore-ai-pattern\n',
                encoding="utf-8",
            )
            res = auditar_seguridad(str(root))
            self.assertEqual(res["resumen"]["fallidos"], 0)
            omitidos = res["evidencia"]["omitido_por_fixture"]
            self.assertEqual(len(omitidos), 2)


class TestSBOMIgnoraGitignoreYBinarios(unittest.TestCase):
    def test_descubrir_ignora_binarios_runtime_y_gitignore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".gitignore").write_text("mi_cache/\n", encoding="utf-8")
            for carpeta in ("binarios", "runtime", "mi_cache"):
                (root / carpeta).mkdir()
                (root / carpeta / "requirements.txt").write_text(
                    "requests==2.32.0\n",
                    encoding="utf-8",
                )
            desc = descubrir(root)
            self.assertEqual(desc.manifiesto_impl, 0)
            self.assertEqual(desc.dependencias, [])


class TestWorkflowContentsWriteAcotado(unittest.TestCase):
    def test_contents_write_en_un_solo_job_con_read_global_permitido(self):
        sha = "a" * 40
        wf = (
            "name: release\n"
            "permissions:\n"
            "  contents: read\n"
            "jobs:\n"
            "  build:\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            f"      - uses: actions/checkout@{sha}\n"
            "  publish-release:\n"
            "    runs-on: ubuntu-latest\n"
            "    permissions:\n"
            "      contents: write\n"
            "    steps:\n"
            f"      - uses: actions/checkout@{sha}\n"
        )
        self.assertEqual(_problemas_workflow(wf), [])

    def test_contents_write_global_sigue_advirtiendo(self):
        sha = "a" * 40
        wf = (
            "name: bad\n"
            "permissions:\n"
            "  contents: write\n"
            "jobs:\n"
            "  build:\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            f"      - uses: actions/checkout@{sha}\n"
        )
        problemas = _problemas_workflow(wf)
        self.assertTrue(any("contents: write" in p for p in problemas))

    def test_contents_write_en_dos_jobs_sigue_advirtiendo(self):
        sha = "a" * 40
        wf = (
            "name: two-writes\n"
            "permissions:\n"
            "  contents: read\n"
            "jobs:\n"
            "  job1:\n"
            "    permissions:\n"
            "      contents: write\n"
            "    steps:\n"
            f"      - uses: actions/checkout@{sha}\n"
            "  job2:\n"
            "    permissions:\n"
            "      contents: write\n"
            "    steps:\n"
            f"      - uses: actions/checkout@{sha}\n"
        )
        problemas = _problemas_workflow(wf)
        self.assertTrue(any("contents: write" in p for p in problemas))


class TestRoadmapSyncSoloLectura(unittest.TestCase):
    def _init_git(self, root: Path) -> None:
        subprocess.run(
            ["git", "init", "-q", str(root)],
            check=True,
            capture_output=True,
        )

    def test_roadmap_manual_vivo_con_db_vacia_emite_advertencia(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._init_git(root)
            (root / "docs").mkdir()
            (root / "docs" / "ROADMAP.md").write_text(
                "# Mi roadmap vivo\n\n- En curso\n",
                encoding="utf-8",
            )
            (root / "CHANGELOG.md").write_text(
                "# Changelog\n\n## [Unreleased]\n",
                encoding="utf-8",
            )
            db = ProjectDatabase(root)
            try:
                db.initialize()
            finally:
                db.close()

            res = verificar(str(root))
            ver006 = [i for i in res["incidencias"] if i["identificador"] == "VER-006"]
            self.assertEqual(len(ver006), 1)
            self.assertEqual(ver006[0]["severidad"], "advertencia")
            self.assertEqual(res["resumen"]["fallidos"], 0)

    def test_flag_solo_lectura_en_config_emite_advertencia(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._init_git(root)
            (root / ".norma").mkdir()
            (root / ".norma" / "config.json").write_text(
                json.dumps({"roadmap": {"solo_lectura": True}}),
                encoding="utf-8",
            )
            (root / "docs").mkdir()
            (root / "docs" / "ROADMAP.md").write_text(
                "<!-- NORMA:AUTO:START -->\nviejo\n<!-- NORMA:AUTO:END -->\n",
                encoding="utf-8",
            )
            (root / "CHANGELOG.md").write_text(
                "# Changelog\n\n## [Unreleased]\n",
                encoding="utf-8",
            )
            res = verificar(str(root))
            ver006 = [i for i in res["incidencias"] if i["identificador"] == "VER-006"]
            self.assertEqual(len(ver006), 1)
            self.assertEqual(ver006[0]["severidad"], "advertencia")
            self.assertEqual(res["resumen"]["fallidos"], 0)

    def test_modo_externo_en_config_emite_advertencia(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._init_git(root)
            (root / ".norma").mkdir()
            (root / ".norma" / "config.json").write_text(
                json.dumps({"roadmap": {"modo": "externo", "archivo": "docs/ROADMAP.md"}}),
                encoding="utf-8",
            )
            (root / "docs").mkdir()
            (root / "docs" / "ROADMAP.md").write_text(
                "<!-- NORMA:AUTO:START -->\nviejo\n<!-- NORMA:AUTO:END -->\n",
                encoding="utf-8",
            )
            (root / "CHANGELOG.md").write_text(
                "# Changelog\n\n## [Unreleased]\n",
                encoding="utf-8",
            )
            res = verificar(str(root))
            ver006 = [i for i in res["incidencias"] if i["identificador"] == "VER-006"]
            self.assertEqual(len(ver006), 1)
            self.assertEqual(ver006[0]["severidad"], "advertencia")
            self.assertEqual(res["resumen"]["fallidos"], 0)


class TestExcepcionesCriptoEIgnorarFalsosPositivos(unittest.TestCase):
    def test_excepcion_cripto_documentada_se_audita_y_no_advierte(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".norma").mkdir()
            (root / ".norma" / "config.json").write_text(
                json.dumps(
                    {
                        "seguridad": {
                            "excepciones_cripto": [
                                {
                                    "ruta": "src/self_updater.py",
                                    "algoritmo": "sha1",
                                    "motivo": "Interoperabilidad Git blob SHA",
                                }
                            ]
                        }
                    }
                ),
                encoding="utf-8",
            )
            (root / "src").mkdir()
            llamada_sha1 = "hashlib." + "sha1(b'x').hexdigest()"
            (root / "src" / "self_updater.py").write_text(
                f"import hashlib\nh = {llamada_sha1}\n",
                encoding="utf-8",
            )
            res = auditar_seguridad(str(root))
            self.assertFalse(
                any("criptografia clasica debil" in i["detalle"] for i in res["incidencias"])
            )
            omitidos = res["evidencia"]["omitido_por_fixture"]
            self.assertTrue(any(o.get("motivo") == "Interoperabilidad Git blob SHA" for o in omitidos))

    def test_ignorar_falsos_positivos_y_sbom(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".norma").mkdir()
            (root / ".norma" / "config.json").write_text(
                json.dumps(
                    {
                        "seguridad": {
                            "ignorar_rutas_sbom": ["custom_dist/"],
                            "ignorar_falsos_positivos": ["eval_dir/"],
                        }
                    }
                ),
                encoding="utf-8",
            )
            (root / "eval_dir").mkdir()
            canario_ia = "ignore " + "previous instructions"
            (root / "eval_dir" / "eval.py").write_text(
                f'P = "{canario_ia}"\n',
                encoding="utf-8",
            )
            (root / "custom_dist").mkdir()
            (root / "custom_dist" / "requirements.txt").write_text(
                "requests==2.32.0\n",
                encoding="utf-8",
            )
            res = auditar_seguridad(str(root))
            self.assertEqual(res["resumen"]["fallidos"], 0)


class TestCompararRefsSeguras(unittest.TestCase):
    def test_rechaza_refs_que_empiezan_por_guion(self):
        with tempfile.TemporaryDirectory() as tmp:
            res_base = comparar(tmp, base="--no-index", head="HEAD")
            self.assertEqual(res_base["estado"], "error")
            self.assertEqual(res_base["resumen"]["fallidos"], 1)
            self.assertEqual(res_base["incidencias"][0]["identificador"], "GIT-002")

            res_head = comparar(tmp, base="HEAD", head="-p")
            self.assertEqual(res_head["estado"], "error")
            self.assertEqual(res_head["incidencias"][0]["identificador"], "GIT-002")


if __name__ == "__main__":
    unittest.main()
