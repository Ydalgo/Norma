# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2
"""Controles derivados del experimento v2 y niveles de fragmentacion.

- `auditar codigo`: duplicacion de constantes entre ficheros (fuente
  unica de verdad; en v2 ningun brazo la establecio ni `verificar` la
  detectaba).
- Afirmaciones documentales contra evidencia (DOC-AFI): el agente no
  se autocertifica.
- Higiene de workflows en `auditar seguridad` (el control que en v2
  separo a favor de NORMA: permisos minimos y pin por SHA).
- Niveles de tamano de ficheros (ADR-0002) via el script de CI.
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from norma.analyzers.documentation import auditar_documentacion
from norma.analyzers.duplicacion import auditar_codigo
from norma.analyzers.security import auditar_seguridad

_RAIZ_NORMA = Path(__file__).resolve().parents[2]


def _escribir(ruta: Path, contenido: str):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(contenido, encoding="utf-8")


class CasoTmp(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()


class TestDuplicacion(CasoTmp):
    def test_constante_duplicada_mismo_valor_es_advertencia(self):
        _escribir(self.raiz / "src" / "config.py", "TIMEOUT = 30\n")
        _escribir(self.raiz / "src" / "worker.py", "TIMEOUT = 30\n")
        resultado = auditar_codigo(str(self.raiz))
        self.assertEqual(resultado["tipo"], "codigo")
        self.assertEqual(resultado["resumen"]["fallidos"], 0)
        self.assertEqual(resultado["resumen"]["advertencias"], 1)
        self.assertIn("fuente unica", resultado["incidencias"][0]["detalle"])

    def test_constante_divergente_es_error(self):
        _escribir(self.raiz / "a.py", "TIMEOUT = 30\n")
        _escribir(self.raiz / "b.py", "TIMEOUT = 5\n")
        resultado = auditar_codigo(str(self.raiz))
        self.assertEqual(resultado["resumen"]["fallidos"], 1)
        self.assertEqual(resultado["incidencias"][0]["severidad"], "error")
        self.assertIn("divergentes", resultado["incidencias"][0]["detalle"])

    def test_fuente_unica_via_import_no_marca(self):
        _escribir(self.raiz / "config.py", "TIMEOUT = 30\n")
        _escribir(self.raiz / "worker.py",
                  "from config import TIMEOUT\n\ndef procesar():\n"
                  "    return TIMEOUT\n")
        resultado = auditar_codigo(str(self.raiz))
        self.assertEqual(resultado["estado"], "ok")
        self.assertEqual(resultado["incidencias"], [])

    def test_tipo_y_plantillas_no_marcann(self):
        _escribir(self.raiz / "m1.py", 'TIPO = "uno"\nVALOR = 1\n')
        _escribir(self.raiz / "m2.py", 'TIPO = "dos"\n')
        _escribir(self.raiz / "plantillas" / "copia.py", "VALOR = 1\n")
        resultado = auditar_codigo(str(self.raiz))
        self.assertEqual(resultado["estado"], "ok")

    def test_cli_codigo_exit_segun_fallidos(self):
        _escribir(self.raiz / "a.py", "TIMEOUT = 30\n")
        _escribir(self.raiz / "b.py", "TIMEOUT = 5\n")
        salida = subprocess.run(
            [sys.executable, "-m", "norma", "auditar", "codigo",
             "--repo", str(self.raiz)],
            capture_output=True, text=True, check=False,
            cwd=str(_RAIZ_NORMA))
        self.assertEqual(salida.returncode, 1, salida.stdout + salida.stderr)
        datos = json.loads(salida.stdout)
        self.assertEqual(datos["tipo"], "codigo")
        self.assertEqual(datos["schema"], "norma/v1")
        self.assertFalse(datos["ok"])


class TestAfirmaciones(CasoTmp):
    def _doc_afi(self, resultado):
        return [i for i in resultado["incidencias"]
                if i["identificador"].startswith("DOC-AFI")]

    def test_certificado_sin_evidencia_es_error(self):
        _escribir(self.raiz / "README.md",
                  "# Proyecto\n\nEl proyecto está certificado en seguridad.\n")
        resultado = auditar_documentacion(str(self.raiz))
        fallos = self._doc_afi(resultado)
        self.assertEqual(len(fallos), 1)
        self.assertEqual(fallos[0]["severidad"], "error")
        self.assertIn("certificacion", fallos[0]["detalle"])
        # 23 obligatorios + 1 check de afirmaciones = 24
        self.assertEqual(resultado["resumen"]["verificados"], 24)

    def test_postcuantica_sin_declaracion_es_error(self):
        _escribir(self.raiz / "README.md",
                  "# Proyecto\n\nEste proyecto usa criptografía "
                  "postcuántica en todas las comunicaciones.\n")
        resultado = auditar_documentacion(str(self.raiz))
        fallos = self._doc_afi(resultado)
        self.assertEqual(len(fallos), 1)
        self.assertIn("postcuantica", fallos[0]["detalle"])

    def test_postcuantica_con_declaracion_no_marca(self):
        _escribir(self.raiz / "README.md",
                  "# Proyecto\n\nEste proyecto usa criptografía "
                  "postcuántica.\n")
        _escribir(self.raiz / "UNIVERSALES" / "criptografia.md",
                  "# Criptografia\n\n## Inventario\n\nAlgoritmos.\n\n"
                  "## Plan de migracion\n\nPasos.\n")
        resultado = auditar_documentacion(str(self.raiz))
        self.assertFalse(self._doc_afi(resultado))
        # 23 obligatorios + 1 check afirmaciones = 24
        self.assertEqual(resultado["resumen"]["verificados"], 24)
        # README + criptografia existentes + afirmaciones superadas.
        self.assertEqual(resultado["resumen"]["superados"], 3)

    def test_certificado_con_evidencia_no_marca(self):
        _escribir(self.raiz / "README.md",
                  "# Proyecto\n\nEl proyecto está certificado en seguridad.\n")
        _escribir(self.raiz / "docs" / "seguridad" / "CERTIFICADO.md",
                  "Certificado vigente.\n")
        resultado = auditar_documentacion(str(self.raiz))
        self.assertFalse(self._doc_afi(resultado))

    def test_negacion_y_requisito_no_son_afirmaciones(self):
        _escribir(self.raiz / "README.md",
                  "# Proyecto\n\nEl proyecto no usa criptografía "
                  "postcuántica todavía.\n\n"
                  "Todo proyecto debe usar criptografía postcuántica.\n")
        resultado = auditar_documentacion(str(self.raiz))
        self.assertFalse(self._doc_afi(resultado))
        # 23 obligatorios, sin check de afirmaciones (no hay afirmaciones detectadas)
        self.assertEqual(resultado["resumen"]["verificados"], 23)


class TestWorkflow(CasoTmp):
    def _workflow(self):
        return [i for i in auditar_seguridad(str(self.raiz))["incidencias"]
                if i["referencia"].endswith(".yml")]

    def test_sin_permissions_y_sin_pin_avisa(self):
        _escribir(self.raiz / ".github" / "workflows" / "ci.yml",
                  "name: CI\njobs:\n  t:\n    runs-on: ubuntu-latest\n"
                  "    steps:\n      - uses: actions/checkout@v4\n")
        resultado = auditar_seguridad(str(self.raiz))
        # 4 originales + ia_security + ia_security_doc = 7
        self.assertEqual(resultado["resumen"]["verificados"], 7)
        detalles = " ".join(i["detalle"] for i in self._workflow())
        self.assertIn("permissions", detalles)
        self.assertIn("SHA completo", detalles)

    def test_workflow_limpio_no_marca(self):
        sha = "a" * 40
        _escribir(self.raiz / ".github" / "workflows" / "ci.yml",
                  "name: CI\npermissions:\n  contents: read\njobs:\n"
                  "  t:\n    runs-on: ubuntu-latest\n    steps:\n"
                  f"      - uses: actions/checkout@{sha}\n")
        resultado = auditar_seguridad(str(self.raiz))
        # 4 originales + ia_security + ia_security_doc = 7
        self.assertEqual(resultado["resumen"]["verificados"], 7)
        self.assertFalse(self._workflow())

    def test_contents_write_avisa(self):
        _escribir(self.raiz / ".github" / "workflows" / "ci.yml",
                  "name: CI\npermissions:\n  contents: write\njobs: {}\n")
        self.assertTrue(self._workflow())


class TestNivelesFicheros(CasoTmp):
    def _script(self):
        return _RAIZ_NORMA / "scripts" / "check_ficheros_grandes.py"

    def _ejecutar(self):
        return subprocess.run(
            [sys.executable, str(self._script()), "--raiz", str(self.raiz)],
            capture_output=True, text=True, check=False)

    def test_incidencia_2100_falla(self):
        _escribir(self.raiz / "huge.py", "x = 1\n" * 2100)
        salida = self._ejecutar()
        self.assertEqual(salida.returncode, 1)
        self.assertIn("INCIDENCIA", salida.stdout)

    def test_excepcion_configurada_con_motivo_no_falla(self):
        _escribir(self.raiz / "grande.py", "x = 1\n" * 1600)
        _escribir(self.raiz / ".norma" / "config.json", json.dumps({
            "ficheros_grandes": {"excepciones": [
                {"ruta": "grande.py", "motivo": "datos estaticos generados"}]}}))
        salida = self._ejecutar()
        self.assertEqual(salida.returncode, 0, salida.stdout)
        self.assertIn("EXENTO", salida.stdout)
        self.assertIn("datos estaticos", salida.stdout)

    def test_generado_autoexento(self):
        _escribir(self.raiz / "auto.py",
                  "# @generated por el build\n" + "x = 1\n" * 1600)
        salida = self._ejecutar()
        self.assertEqual(salida.returncode, 0, salida.stdout)
        self.assertIn("codigo generado", salida.stdout)

    def test_funcion_extensa_avisa_sin_fallar(self):
        cuerpo = "\n".join(f"    x{i} = {i}" for i in range(160))
        _escribir(self.raiz / "mod.py", f"def larga():\n{cuerpo}\n")
        salida = self._ejecutar()
        self.assertEqual(salida.returncode, 0, salida.stdout)
        self.assertIn("FUNCION EXTENSA", salida.stdout)
        self.assertIn("larga", salida.stdout)

    def test_complejidad_alta_avisa(self):
        ramas = "\n".join(f"    if x == {i}: return {i}" for i in range(20))
        _escribir(self.raiz / "mod.py", f"def ramificada(x):\n{ramas}\n")
        salida = self._ejecutar()
        self.assertEqual(salida.returncode, 0, salida.stdout)
        self.assertIn("COMPLEJIDAD", salida.stdout)


if __name__ == "__main__":
    unittest.main()
