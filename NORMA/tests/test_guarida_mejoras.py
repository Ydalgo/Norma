# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias de las mejoras detectadas tras auditoria en GuarIdA."""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from norma.adoptar import adoptar
from norma.analyzers.documentation import auditar_documentacion
from norma.analyzers.duplicacion import auditar_codigo
from norma.analyzers.security import auditar_seguridad
from norma.contexto import generar_contexto


def _init_git(root: Path) -> bool:
    try:
        proc = subprocess.run(
            ["git", "init", "-q"],
            cwd=str(root),
            capture_output=True,
            timeout=15,
            check=False,
        )
        return proc.returncode == 0
    except OSError:
        return False


class TestGuaridaMejoras(unittest.TestCase):
    def test_walker_respeta_gitignore_y_exclusiones_por_defecto(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_git(root)
            (root / ".gitignore").write_text("ignorado_custom/\n", encoding="utf-8")

            # Ficheros propios del proyecto
            (root / "src").mkdir()
            (root / "src" / "app.py").write_text(
                "# SPDX-FileCopyrightText: 2026 Test\n"
                "# SPDX-License-Identifier: MIT\n"
                "MODO = 'ok'\n",
                encoding="utf-8",
            )
            (root / "README.md").write_text("# Proyecto\n", encoding="utf-8")

            # Carpetas que deben ignorarse: runtime, binarios y .gitignore
            for carpeta in ("runtime/python", "binarios/externo", "ignorado_custom"):
                destino = root / carpeta
                destino.mkdir(parents=True)
                (destino / "tercero.py").write_text(
                    "MODO = 'divergente'\n"
                    "TOKEN = '" + "sk-" + "1234567890" * 3 + "'\n",  # norma: allow-fixture
                    encoding="utf-8",
                )
                (destino / "EXTERNO.md").write_text(
                    "[roto](NO_EXISTE_EXTERNO.md)\n", encoding="utf-8"
                )

            sec = auditar_seguridad(str(root))
            for inc in sec["incidencias"]:
                ref = inc.get("referencia", "")
                self.assertNotIn("runtime/", ref)
                self.assertNotIn("binarios/", ref)
                self.assertNotIn("ignorado_custom/", ref)

            cod = auditar_codigo(str(root))
            self.assertEqual(cod["resumen"]["fallidos"], 0)
            self.assertEqual(cod["incidencias"], [])

            doc = auditar_documentacion(str(root))
            refs_doc = [i.get("referencia", "") for i in doc["incidencias"]]
            self.assertNotIn("NO_EXISTE_EXTERNO.md", refs_doc)

            adp = adoptar(str(root), dry_run=True)
            for grupo in adp["evidencia"]["plan"]:
                self.assertNotIn("runtime", grupo["directorio_raiz"])
                self.assertNotIn("binarios", grupo["directorio_raiz"])
                self.assertNotIn("ignorado_custom", grupo["directorio_raiz"])

    def test_adoptar_salida_compacta_y_flag_detallado(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            modulo = root / "paquete"
            modulo.mkdir()
            for i in range(8):
                (modulo / f"mod_{i}.py").write_text(f"VALOR_{i} = {i}\n", encoding="utf-8")

            compacto = adoptar(str(root), dry_run=True, detallado=False)
            self.assertNotIn("plan_detalle", compacto["evidencia"])
            grupos_spdx = [
                g for g in compacto["evidencia"]["plan"] if g["accion"] == "spdx"
            ]
            self.assertEqual(len(grupos_spdx), 1)
            self.assertEqual(grupos_spdx[0]["cantidad"], 8)
            self.assertLessEqual(len(grupos_spdx[0]["ejemplos"]), 5)

            detallado = adoptar(str(root), dry_run=True, detallado=True)
            self.assertIn("plan_detalle", detallado["evidencia"])
            spdx_detalle = [
                i for i in detallado["evidencia"]["plan_detalle"] if i["accion"] == "spdx"
            ]
            self.assertEqual(len(spdx_detalle), 8)

    def test_adoptar_reconoce_reuse_toml(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "LICENSES").mkdir()
            (root / "LICENSES" / "MIT.txt").write_text("MIT License\n", encoding="utf-8")
            (root / "REUSE.toml").write_text(
                'version = 1\n'
                '[[annotations]]\n'
                'path = "**"\n'
                'SPDX-FileCopyrightText = "2026 Test"\n'
                'SPDX-License-Identifier = "MIT"\n',
                encoding="utf-8",
            )
            (root / "sin_cabecera.py").write_text("X = 1\n", encoding="utf-8")

            res = adoptar(str(root), dry_run=True)
            self.assertEqual(res["evidencia"]["cobertura_spdx"], "reuse_toml")
            self.assertFalse(
                any(g["accion"] == "spdx" for g in res["evidencia"]["plan"])
            )

    def test_seguridad_allow_fixture_y_md_sin_falsos_positivos_ia(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "test_fixture.py").write_text(
                "FAKE = 'sk-123456789012345678901234567890'  # norma: allow-fixture\n",
                encoding="utf-8",
            )
            (root / "INFORME_SEGURIDAD.md").write_text(
                "Se evaluaron ataques de " + "prompt " + "injection y tool abuse.\n",  # norma: allow-fixture
                encoding="utf-8",
            )
            res = auditar_seguridad(str(root))
            self.assertEqual(res["resumen"]["fallidos"], 0)
            self.assertIsInstance(res["evidencia"], dict)
            omitidos = res["evidencia"].get("omitido_por_fixture", [])
            self.assertEqual(len(omitidos), 1)
            self.assertEqual(omitidos[0]["referencia"], "test_fixture.py")
            self.assertEqual(omitidos[0]["linea"], 1)

            # En modo estricto si debe detectar el patron IA en .md
            estricto = auditar_seguridad(str(root), modo_estricto=True)
            self.assertTrue(
                any("SEC-AI-" in i["identificador"] for i in estricto["incidencias"])
            )

    def test_contexto_detecta_configuracion_pyproject_y_scripts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "configuracion").mkdir()
            (root / "configuracion" / "pyproject.toml").write_text(
                '[project]\nname = "demo"\n[project.scripts]\ndemo = "src.main:main"\n',
                encoding="utf-8",
            )
            (root / "tests").mkdir()
            (root / "tests" / "test_demo.py").write_text("def test_ok(): pass\n", encoding="utf-8")
            (root / "herramientas").mkdir()
            (root / "herramientas" / "verificar_todo.py").write_text(
                "print('ok')\n", encoding="utf-8"
            )

            ctx = generar_contexto(str(root))
            ev = ctx["evidencia"]
            self.assertIn("python", ev["tecnologias"])
            self.assertIn("demo", ev["comandos"])
            self.assertIn("python -m pytest tests/", ev["comandos"])
            self.assertIn("python herramientas/verificar_todo.py", ev["comandos"])

    def test_documentacion_respeta_equivalencias_declaradas(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".norma").mkdir()
            (root / ".norma" / "config.json").write_text(
                json.dumps(
                    {
                        "estructura": {"nivel": "basica"},
                        "equivalencias": {
                            "CHANGELOG.md": "docs/HISTORIAL/CHANGELOG.md",
                        },
                    }
                ),
                encoding="utf-8",
            )
            (root / "docs" / "HISTORIAL").mkdir(parents=True)
            (root / "docs" / "HISTORIAL" / "CHANGELOG.md").write_text(
                "# Historial\n", encoding="utf-8"
            )

            res = auditar_documentacion(str(root))
            refs_error = [
                i["referencia"] for i in res["incidencias"] if i["severidad"] == "error"
            ]
            self.assertNotIn("CHANGELOG.md", refs_error)
            self.assertIsInstance(res["evidencia"], dict)
            self.assertEqual(
                res["evidencia"]["equivalencias"],
                [
                    {
                        "requerido": "CHANGELOG.md",
                        "equivalencia": "docs/HISTORIAL/CHANGELOG.md",
                    }
                ],
            )


if __name__ == "__main__":
    unittest.main()
