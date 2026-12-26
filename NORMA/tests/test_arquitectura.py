# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias para la auditoría de arquitectura modular y trinquete."""

import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from norma.analyzers.arquitectura import auditar_arquitectura, generar_baseline
from norma.cli import main as cli_main
from norma.verificar import verificar


def _crear_repo_git(tmp: str) -> Path:
    root = Path(tmp)
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
    (root / "README.md").write_text("# Proyecto de prueba\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "inicial"], cwd=root, check=True)
    return root


def _escribir_archivo_lineas(ruta: Path, cantidad: int, prefijo: str = "valor") -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    lineas = [f"{prefijo}_{i} = {i}" for i in range(cantidad)]
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")


class TestAuditoriaArquitectura(unittest.TestCase):
    """Cubre modo nuevo, legacy con trinquete, Boy Scout, ciclos, duplicación y tests."""

    def test_proyecto_nuevo_falla_por_archivo_largo(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _crear_repo_git(tmp)
            _escribir_archivo_lineas(root / "src" / "monolito.py", 420)
            res = auditar_arquitectura(str(root))
            self.assertEqual(res["schema"], "norma/v1")
            self.assertEqual(res["tipo"], "arquitectura")
            self.assertFalse(res["ok"])
            self.assertEqual(res["evidencia"]["modo"], "nuevo")
            self.assertTrue(any(i["identificador"] == "ARQ-001" for i in res["incidencias"]))
            self.assertEqual(res["evidencia"]["archivos_fuera_limite"][0]["archivo"], "src/monolito.py")
            self.assertTrue(res["evidencia"]["sugerencias"])

    def test_proyecto_nuevo_falla_por_js_y_css_grandes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _crear_repo_git(tmp)
            _escribir_archivo_lineas(root / "web" / "panel.js", 410, prefijo="const v")
            css = "\n".join(f".clase_{i} {{ color: red; }}" for i in range(410)) + "\n"
            (root / "web" / "estilos.css").write_text(css, encoding="utf-8")
            res = auditar_arquitectura(str(root))
            self.assertFalse(res["ok"])
            refs = {i["referencia"] for i in res["incidencias"] if i["identificador"] == "ARQ-001"}
            self.assertIn("web/panel.js", refs)
            self.assertIn("web/estilos.css", refs)

    def test_proyecto_nuevo_falla_por_funcion_larga(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _crear_repo_git(tmp)
            cuerpo = "\n".join(f"    x_{i} = {i}" for i in range(65))
            (root / "servicio.py").write_text(f"def procesar():\n{cuerpo}\n    return x_0\n", encoding="utf-8")
            (root / "tests").mkdir()
            (root / "tests" / "test_servicio.py").write_text("import servicio\n", encoding="utf-8")
            res = auditar_arquitectura(str(root))
            self.assertFalse(res["ok"])
            self.assertTrue(any(i["identificador"] == "ARQ-004" and i["severidad"] == "error" for i in res["incidencias"]))
            self.assertEqual(res["evidencia"]["funciones_mas_largas"][0]["funcion"], "procesar")

    def test_detecta_imports_circulares(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _crear_repo_git(tmp)
            (root / "a.py").write_text("import b\nVALOR = 1\n", encoding="utf-8")
            (root / "b.py").write_text("import a\nVALOR = 2\n", encoding="utf-8")
            (root / "tests").mkdir()
            (root / "tests" / "test_a.py").write_text("import a\n", encoding="utf-8")
            (root / "tests" / "test_b.py").write_text("import b\n", encoding="utf-8")
            res = auditar_arquitectura(str(root))
            self.assertFalse(res["ok"])
            self.assertTrue(any(i["identificador"] == "ARQ-009" for i in res["incidencias"]))
            self.assertTrue(res["evidencia"]["imports_circulares"])

    def test_detecta_bloque_duplicado_entre_archivos(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _crear_repo_git(tmp)
            bloque = "\n".join(f"paso_{i} = calcular({i})" for i in range(10))
            (root / "uno.py").write_text(bloque + "\n", encoding="utf-8")
            (root / "dos.py").write_text(bloque + "\n", encoding="utf-8")
            (root / "tests").mkdir()
            (root / "tests" / "test_uno.py").write_text("import uno\n", encoding="utf-8")
            (root / "tests" / "test_dos.py").write_text("import dos\n", encoding="utf-8")
            res = auditar_arquitectura(str(root))
            self.assertFalse(res["ok"])
            self.assertTrue(any(i["identificador"] == "ARQ-006" for i in res["incidencias"]))
            self.assertTrue(res["evidencia"]["duplicacion_bloques"])

    def test_legacy_bloquea_crecimiento_sobre_baseline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _crear_repo_git(tmp)
            mono = root / "legacy.py"
            _escribir_archivo_lineas(mono, 450)
            subprocess.run(["git", "add", "-A"], cwd=root, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "legacy inicial"], cwd=root, check=True)

            base = generar_baseline(str(root))
            self.assertTrue(base["ok"])
            subprocess.run(["git", "add", "-A"], cwd=root, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "baseline"], cwd=root, check=True)

            # Ahora empeora en 20 líneas
            _escribir_archivo_lineas(mono, 470)
            res = auditar_arquitectura(str(root))
            self.assertFalse(res["ok"])
            self.assertEqual(res["evidencia"]["modo"], "legacy")
            self.assertTrue(any(i["identificador"] == "ARQ-003" for i in res["incidencias"]))
            delta = res["evidencia"]["delta_baseline"][0]
            self.assertEqual(delta["antes"], 450)
            self.assertEqual(delta["ahora"], 470)
            self.assertGreater(delta["delta_pct"], 0)

            # Regenerar baseline debe rechazarse si hubo crecimiento
            rechazo = generar_baseline(str(root))
            self.assertFalse(rechazo["ok"])
            self.assertEqual(rechazo["incidencias"][0]["identificador"], "ARQ-011")

    def test_legacy_boy_scout_exige_reduccion_o_justificacion(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _crear_repo_git(tmp)
            mono = root / "legacy.py"
            _escribir_archivo_lineas(mono, 430)
            subprocess.run(["git", "add", "-A"], cwd=root, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "legacy"], cwd=root, check=True)
            generar_baseline(str(root))
            subprocess.run(["git", "add", "-A"], cwd=root, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "baseline"], cwd=root, check=True)

            # Tocar sin reducir líneas -> ARQ-010
            _escribir_archivo_lineas(mono, 430, prefijo="otro")
            res = auditar_arquitectura(str(root))
            self.assertFalse(res["ok"])
            self.assertTrue(any(i["identificador"] == "ARQ-010" for i in res["incidencias"]))

            # Justificar en config.json -> pasa ARQ-010
            (root / ".norma" / "config.json").write_text(
                json.dumps({
                    "arquitectura": {
                        "justificaciones": {
                            "legacy.py": "ajuste critico pendiente de extraccion en ADR-0001"
                        }
                    }
                }),
                encoding="utf-8",
            )
            res_ok = auditar_arquitectura(str(root))
            self.assertFalse(any(i["identificador"] == "ARQ-010" for i in res_ok["incidencias"]))

    def test_extraccion_valida_con_test_pasa(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _crear_repo_git(tmp)
            mono = root / "legacy.py"
            _escribir_archivo_lineas(mono, 450)
            subprocess.run(["git", "add", "-A"], cwd=root, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "legacy"], cwd=root, check=True)
            generar_baseline(str(root))
            subprocess.run(["git", "add", "-A"], cwd=root, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "baseline"], cwd=root, check=True)

            # Extraer responsabilidad a un módulo nuevo + crear su test unitario
            _escribir_archivo_lineas(mono, 410)
            _escribir_archivo_lineas(root / "servicios" / "calculos.py", 25, prefijo="calc")
            (root / "tests").mkdir()
            (root / "tests" / "test_calculos.py").write_text(
                "from servicios import calculos\nassert calculos.calc_0 == 0\n",
                encoding="utf-8",
            )

            res = auditar_arquitectura(str(root))
            self.assertTrue(res["ok"], f"Se esperaba OK pero hubo: {res['incidencias']}")
            delta = res["evidencia"]["delta_baseline"][0]
            self.assertEqual(delta["estado"], "mejora")
            self.assertLess(delta["delta"], 0)
            self.assertEqual(res["evidencia"]["modulos_sin_test"], [])

    def test_modulo_nuevo_sin_test_falla(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _crear_repo_git(tmp)
            _escribir_archivo_lineas(root / "servicios" / "huerfano.py", 15, prefijo="item")
            res = auditar_arquitectura(str(root))
            self.assertFalse(res["ok"])
            self.assertTrue(any(i["identificador"] == "ARQ-007" for i in res["incidencias"]))
            self.assertEqual(res["evidencia"]["modulos_sin_test"][0]["archivo"], "servicios/huerfano.py")

    def test_cli_y_verificar_integrados(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _crear_repo_git(tmp)
            _escribir_archivo_lineas(root / "servicios" / "sin_prueba.py", 10)
            salida = io.StringIO()
            with contextlib.redirect_stdout(salida):
                codigo = cli_main(["--modo", "vibecoding", "auditar", "arquitectura", "--repo", str(root)])
            datos = json.loads(salida.getvalue())
            self.assertEqual(codigo, 1)
            self.assertEqual(datos["tipo"], "arquitectura")
            self.assertFalse(datos["ok"])

            ver = verificar(str(root))
            self.assertFalse(ver["ok"])
            self.assertIn("arquitectura", ver["evidencia"])
            self.assertTrue(any(i["identificador"] == "ARQ-007" for i in ver["incidencias"]))


if __name__ == "__main__":
    unittest.main()
