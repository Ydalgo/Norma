# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only
"""SBOM SPDX 2.3 y comprobación SEC-SUP: estados honestos, deriva y dogfooding.

Cubre el perfil de UNIVERSALES/cadena_suministro.md: declarada (sin
version inventada), resuelta (lock) y verificada (fichero local con
SHA-256 real) son estados distintos; los hashes declarados nunca se
presentan como checksums propios.
"""

import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11
    tomllib = None

from norma.analyzers.security import auditar_seguridad
from norma.core.sbom import comparar, generar
from norma.core.sbom_py import _pin_exacto, _toml_minimo


def _paquete(documento, nombre):
    for paquete in documento["packages"]:
        if paquete["name"] == nombre:
            return paquete
    return None


def _escribir(ruta: Path, contenido: str):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(contenido, encoding="utf-8")


class CasoSbom(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def generar_escribir(self, **kw):
        documento = generar(self.raiz, **kw)
        _escribir(self.raiz / "sbom.spdx.json",
                  json.dumps(documento, indent=2, ensure_ascii=False) + "\n")
        return documento


class TestSbomPython(CasoSbom):
    def test_rango_declarado_sin_version_ni_checksum(self):
        _escribir(self.raiz / "requirements.txt", "requests>=2.31\n")
        paquete = _paquete(generar(self.raiz), "requests")
        self.assertIsNotNone(paquete)
        self.assertNotIn("versionInfo", paquete)
        self.assertNotIn("checksums", paquete)
        self.assertIn("estado: declarada", paquete["comment"])
        self.assertIn(">=2.31", paquete["comment"])
        self.assertEqual(paquete["externalRefs"][0]["value"], "pkg:pypi/requests")

    def test_pin_exacto_es_version_declarada_no_resuelta(self):
        _escribir(self.raiz / "requirements.txt",
                  "flask==3.0.0 \\\n    --hash=sha256:" + "a" * 64 + "\n")
        paquete = _paquete(generar(self.raiz), "flask")
        self.assertEqual(paquete["versionInfo"], "3.0.0")
        self.assertIn("estado: declarada", paquete["comment"])
        self.assertNotIn("checksums", paquete)
        self.assertIn("hash declarado en manifiesto: sha256:" + "a" * 64,
                      paquete["comment"])
        self.assertIn("(no verificado)", paquete["comment"])

    def test_resuelta_desde_lock_y_transitiva_solo_lock(self):
        _escribir(self.raiz / "requirements.txt", "requests>=2.31\n")
        _escribir(self.raiz / "poetry.lock",
                  '[[package]]\nname = "requests"\nversion = "2.32.3"\n\n'
                  '[[package]]\nname = "urllib3"\nversion = "2.2.2"\n')
        documento = generar(self.raiz)
        paquete = _paquete(documento, "requests")
        self.assertEqual(paquete["versionInfo"], "2.32.3")
        self.assertIn("estado: resuelta", paquete["comment"])
        self.assertNotIn("checksums", paquete)
        self.assertEqual(paquete["externalRefs"][0]["value"],
                         "pkg:pypi/requests@2.32.3")
        transitiva = _paquete(documento, "urllib3")
        self.assertIn("transitiva (solo en lockfile)", transitiva["comment"])

    def test_pyproject_grupos_build_y_raiz(self):
        _escribir(self.raiz / "pyproject.toml",
                  '[project]\nname = "demo"\nversion = "1.2.3"\n'
                  'dependencies = ["click>=8"]\n\n'
                  '[project.optional-dependencies]\ndev = ["pytest==8.0.0"]\n\n'
                  '[build-system]\nrequires = ["setuptools>=61"]\n')
        documento = generar(self.raiz)
        raiz_pkg = _paquete(documento, "demo")
        self.assertEqual(raiz_pkg["versionInfo"], "1.2.3")
        tipos = {r["relatedSpdxElement"]: r["relationshipType"]
                 for r in documento["relationships"]}
        self.assertEqual(
            tipos[_paquete(documento, "click")["SPDXID"]], "DEPENDS_ON")
        self.assertEqual(
            tipos[_paquete(documento, "pytest")["SPDXID"]], "DEV_DEPENDENCY")
        self.assertIn("alcance: construccion",
                      _paquete(documento, "setuptools")["comment"])

    def test_local_verificada_con_sha256_real(self):
        _escribir(self.raiz / "vendor" / "localpk.whl", "bytes del wheel")
        _escribir(self.raiz / "requirements.txt",
                  "localpk @ file:./vendor/localpk.whl\n")
        paquete = _paquete(generar(self.raiz), "localpk")
        self.assertIn("estado: verificada", paquete["comment"])
        esperado = hashlib.sha256(b"bytes del wheel").hexdigest()
        self.assertEqual(paquete["checksums"][0]["value"], esperado)
        self.assertEqual(paquete["checksums"][0]["algorithm"], "SHA256")

    @unittest.skipUnless(tomllib, "requiere tomllib (Python >= 3.11)")
    def test_toml_malformado_es_no_verificable(self):
        _escribir(self.raiz / "pyproject.toml", "project = [\n")
        documento = generar(self.raiz)
        self.assertIn("no interpretable", documento["comment"])
        self.assertIn("pyproject.toml", documento["comment"])

    def test_fallback_minimo_sin_tomllib(self):
        datos = _toml_minimo(
            '[project]\nname = "demo"\nversion = "0.1"\n'
            'dependencies = [\n  "click>=8",\n  "rich",\n]\n\n'
            '[build-system]\nrequires = ["setuptools>=61"]\n')
        self.assertEqual(datos["project"]["dependencies"], ["click>=8", "rich"])
        self.assertEqual(datos["project"]["name"], "demo")
        self.assertEqual(datos["_build"]["requires"], ["setuptools>=61"])

    def test_pin_exacto_variantes(self):
        self.assertEqual(_pin_exacto("==1.2.3"), "1.2.3")
        self.assertEqual(_pin_exacto(">=1.0"), "")
        self.assertEqual(_pin_exacto("==1.*"), "")
        self.assertEqual(_pin_exacto("==1.0,!=1.0.1"), "")
        self.assertEqual(_pin_exacto("~=1.4"), "")


class TestSbomNpm(CasoSbom):
    def test_package_json_y_lock_v3_resuelto(self):
        _escribir(self.raiz / "package.json",
                  '{"name": "web", "version": "1.0.0", "dependencies": '
                  '{"@scope/pkg": "^1.0.0", "left-pad": "~1.3.0"}}')
        _escribir(self.raiz / "package-lock.json", json.dumps({
            "lockfileVersion": 3,
            "packages": {
                "": {},
                "node_modules/@scope/pkg": {
                    "version": "1.4.2",
                    "resolved": "https://registry.npmjs.org/@scope/pkg/-/pkg-1.4.2.tgz"},
                "node_modules/left-pad": {"version": "1.3.0"},
                "node_modules/left-pad/node_modules/nested-only": {
                    "version": "0.0.1"},
            }}))
        documento = generar(self.raiz)
        paquete = _paquete(documento, "@scope/pkg")
        self.assertEqual(paquete["versionInfo"], "1.4.2")
        self.assertEqual(paquete["downloadLocation"],
                         "https://registry.npmjs.org/@scope/pkg/-/pkg-1.4.2.tgz")
        self.assertIn("pkg:npm/%40scope%2Fpkg@1.4.2",
                      paquete["externalRefs"][0]["value"])
        self.assertNotIn("checksums", paquete)
        nested = _paquete(documento, "nested-only")
        self.assertIn("transitiva (solo en lockfile)", nested["comment"])

    def test_lock_v1_arbol(self):
        _escribir(self.raiz / "package.json",
                  '{"name": "web", "dependencies": {"a": "^2.0.0"}}')
        _escribir(self.raiz / "package-lock.json", json.dumps({
            "lockfileVersion": 1,
            "dependencies": {"a": {"version": "2.1.0", "dependencies": {
                "b": {"version": "0.5.0"}}}}}))
        documento = generar(self.raiz)
        self.assertEqual(_paquete(documento, "a")["versionInfo"], "2.1.0")
        self.assertIn("transitiva (solo en lockfile)",
                      _paquete(documento, "b")["comment"])


class TestSbomGeneral(CasoSbom):
    def test_determinismo_salvo_created(self):
        _escribir(self.raiz / "requirements.txt", "requests==2.32.3\n")
        t1 = datetime(2026, 1, 1, tzinfo=timezone.utc)  # noqa: UP017 (py>=3.9)
        t2 = datetime(2027, 6, 6, 12, 30, tzinfo=timezone.utc)  # noqa: UP017 (py>=3.9)
        d1 = generar(self.raiz, ahora=t1)
        d2 = generar(self.raiz, ahora=t2)
        self.assertNotEqual(d1["creationInfo"]["created"],
                            d2["creationInfo"]["created"])
        d1["creationInfo"].pop("created")
        d2["creationInfo"].pop("created")
        self.assertEqual(d1, d2)

    def test_deriva_detectada_sin_reescribir(self):
        _escribir(self.raiz / "requirements.txt", "flask==3.0.0\n")
        self.generar_escribir()
        ruta_sbom = self.raiz / "sbom.spdx.json"
        antes = ruta_sbom.read_text(encoding="utf-8")
        _escribir(self.raiz / "requirements.txt", "flask==3.0.1\n")
        actualizado, mensajes, _ = comparar(self.raiz)
        self.assertFalse(actualizado)
        self.assertTrue(any("flask" in m for m in mensajes))
        self.assertEqual(ruta_sbom.read_text(encoding="utf-8"), antes)

    def test_solo_created_no_es_deriva(self):
        _escribir(self.raiz / "requirements.txt", "flask==3.0.0\n")
        documento = self.generar_escribir()
        documento["creationInfo"]["created"] = "2000-01-01T00:00:00Z"
        _escribir(self.raiz / "sbom.spdx.json",
                  json.dumps(documento, indent=2, ensure_ascii=False) + "\n")
        actualizado, mensajes, _ = comparar(self.raiz)
        self.assertTrue(actualizado, mensajes)

    def test_exclusiones_node_modules_y_propio_sbom(self):
        _escribir(self.raiz / "node_modules" / "x" / "package.json",
                  '{"name": "ignorado", "dependencies": {"nope": "1.0.0"}}')
        _escribir(self.raiz / "requirements.txt", "click==8.0\n")
        self.generar_escribir()
        documento2 = generar(self.raiz)
        self.assertIsNone(_paquete(documento2, "nope"))
        nombres_ficheros = [f["fileName"] for f in documento2["files"]]
        self.assertNotIn("./sbom.spdx.json", nombres_ficheros)

    def test_ecosistema_no_soportado_se_declara(self):
        _escribir(self.raiz / "Gemfile", 'source "https://rubygems.org"\ngem "rack"\n')
        documento = generar(self.raiz)
        self.assertIn("ecosistema rubygems sin analizador", documento["comment"])
        self.assertIn("Gemfile", documento["comment"])

    def test_conformidad_spdx_minima(self):
        _escribir(self.raiz / "requirements.txt", "requests>=2.31\n")
        documento = generar(self.raiz)
        for clave in ("spdxVersion", "dataLicense", "SPDXID", "name",
                      "documentNamespace", "creationInfo", "packages"):
            self.assertIn(clave, documento)
        self.assertEqual(documento["spdxVersion"], "SPDX-2.3")
        self.assertEqual(documento["dataLicense"], "CC0-1.0")
        for paquete in documento["packages"]:
            self.assertTrue(paquete["SPDXID"].startswith("SPDXRef-"))
            self.assertIn("downloadLocation", paquete)
        tipos = {r["relationshipType"] for r in documento["relationships"]}
        self.assertTrue(tipos <= {
            "DESCRIBES", "CONTAINS", "DEPENDS_ON", "DEV_DEPENDENCY"})
        ids = [p["SPDXID"] for p in documento["packages"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_sin_manifiestos_solo_raiz(self):
        _escribir(self.raiz / "app.py", "x = 1\n")
        documento = generar(self.raiz)
        self.assertEqual(len(documento["packages"]), 1)
        self.assertEqual(documento["files"], [])


class TestAuditorSuministro(CasoSbom):
    def _incidencias_sbom(self, resultado):
        return [i for i in resultado["incidencias"]
                if "SBOM" in i["detalle"] or "suministro" in i["referencia"]]

    def test_sin_manifiestos_no_aplica(self):
        _escribir(self.raiz / "app.py", "x = 1\n")
        resultado = auditar_seguridad(str(self.raiz))
        # 4 originales + ia_security + ia_security_doc = 6
        self.assertEqual(resultado["resumen"]["verificados"], 6)

    def test_manifiesto_sin_sbom_falla(self):
        _escribir(self.raiz / "requirements.txt", "click==8.0\n")
        resultado = auditar_seguridad(str(self.raiz))
        # 4 originales + ia_security + ia_security_doc = 6 verificados + 1 supply = 7, 1 fallido (suministro)
        self.assertEqual(resultado["resumen"]["verificados"], 7)
        self.assertEqual(resultado["resumen"]["fallidos"], 1)
        self.assertTrue(self._incidencias_sbom(resultado))
        self.assertTrue(any(i["severidad"] == "error"
                            for i in self._incidencias_sbom(resultado)))

    def test_con_sbom_actualizado_supera(self):
        _escribir(self.raiz / "requirements.txt", "click==8.0\n")
        self.generar_escribir()
        resultado = auditar_seguridad(str(self.raiz))
        # 4 originales + ia_security + ia_security_doc = 6 verificados + 1 supply = 7, 0 fallidos
        self.assertEqual(resultado["resumen"]["verificados"], 7)
        self.assertEqual(resultado["resumen"]["fallidos"], 0)
        self.assertFalse(self._incidencias_sbom(resultado))

    def test_sbom_desactualizado_falla(self):
        _escribir(self.raiz / "requirements.txt", "click==8.0\n")
        self.generar_escribir()
        _escribir(self.raiz / "requirements.txt", "click==8.1\n")
        resultado = auditar_seguridad(str(self.raiz))
        self.assertEqual(resultado["resumen"]["fallidos"], 1)
        self.assertTrue(any("desactualizado" in i["detalle"]
                            for i in self._incidencias_sbom(resultado)))

    def test_declarada_sin_resolver_es_advertencia(self):
        _escribir(self.raiz / "requirements.txt", "click>=8\n")
        self.generar_escribir()
        resultado = auditar_seguridad(str(self.raiz))
        self.assertEqual(resultado["resumen"]["fallidos"], 0)
        self.assertTrue(any("sin version resoluble" in i["detalle"]
                            for i in resultado["incidencias"]))


class TestScriptSbom(CasoSbom):
    def test_codigos_generar_y_comprobar(self):
        script = Path(__file__).resolve().parents[2] / "scripts" / "sbom.py"
        if not script.is_file():
            self.skipTest("script fuera del arbol de pruebas")
        _escribir(self.raiz / "requirements.txt", "click==8.0\n")
        r1 = subprocess.run(
            [sys.executable, str(script), "comprobar", "--repo", str(self.raiz)],
            capture_output=True, text=True, check=False)
        self.assertEqual(r1.returncode, 1, r1.stdout + r1.stderr)
        r2 = subprocess.run(
            [sys.executable, str(script), "generar", "--repo", str(self.raiz)],
            capture_output=True, text=True, check=False)
        self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
        self.assertTrue((self.raiz / "sbom.spdx.json").is_file())
        r3 = subprocess.run(
            [sys.executable, str(script), "comprobar", "--repo", str(self.raiz)],
            capture_output=True, text=True, check=False)
        self.assertEqual(r3.returncode, 0, r3.stdout + r3.stderr)


class TestCliSbom(CasoSbom):
    def test_cli_generar_y_comprobar(self):
        norma_dir = Path(__file__).resolve().parents[1]
        _escribir(self.raiz / "requirements.txt", "click==8.0\n")
        r1 = subprocess.run(
            [sys.executable, "-m", "norma", "--modo", "vibecoding",
             "sbom", "comprobar", "--repo", str(self.raiz)],
            cwd=str(norma_dir), capture_output=True, text=True, check=False)
        self.assertEqual(r1.returncode, 1, r1.stdout + r1.stderr)
        r2 = subprocess.run(
            [sys.executable, "-m", "norma", "--modo", "vibecoding",
             "sbom", "generar", "--repo", str(self.raiz)],
            cwd=str(norma_dir), capture_output=True, text=True, check=False)
        self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
        self.assertTrue((self.raiz / "sbom.spdx.json").is_file())
        r3 = subprocess.run(
            [sys.executable, "-m", "norma", "--modo", "vibecoding",
             "sbom", "comprobar", "--repo", str(self.raiz)],
            cwd=str(norma_dir), capture_output=True, text=True, check=False)
        self.assertEqual(r3.returncode, 0, r3.stdout + r3.stderr)

    def test_mensaje_remediacion_usa_norma_sbom(self):
        _escribir(self.raiz / "requirements.txt", "click==8.0\n")
        resultado_falta = auditar_seguridad(str(self.raiz))
        detalles_falta = [i["detalle"] for i in resultado_falta["incidencias"]]
        self.assertTrue(any("norma sbom generar" in d for d in detalles_falta))
        self.assertFalse(any("scripts/sbom.py" in d for d in detalles_falta))

        self.generar_escribir()
        _escribir(self.raiz / "requirements.txt", "click==8.0\nrich==13.0\n")
        resultado_deriva = auditar_seguridad(str(self.raiz))
        detalles_deriva = [i["detalle"] for i in resultado_deriva["incidencias"]]
        self.assertTrue(any("norma sbom generar" in d for d in detalles_deriva))
        self.assertFalse(any("scripts/sbom.py" in d for d in detalles_deriva))


class TestDogfooding(unittest.TestCase):
    def test_el_repo_genera_su_propio_sbom(self):
        raiz = Path(__file__).resolve().parents[2]
        if not (raiz / "sbom.spdx.json").is_file():
            self.skipTest("sin sbom.spdx.json versionado en la raiz")
        actualizado, mensajes, _ = comparar(raiz)
        self.assertTrue(actualizado, mensajes)
        documento = json.loads((raiz / "sbom.spdx.json").read_text(encoding="utf-8"))
        raiz_pkg = _paquete(documento, "norma")
        self.assertIsNotNone(raiz_pkg)
        from norma import __version__

        self.assertEqual(raiz_pkg.get("versionInfo"), __version__)
        for paquete in documento["packages"]:
            if paquete["name"] == "norma":
                continue
            self.assertNotIn("checksums", paquete,
                             "ningun paquete externo lleva checksums no obtenidos")
        patron_hex = re.compile(r"^[0-9a-f]{64}$")
        for fichero in documento["files"]:
            valor = fichero["checksums"][0]["value"]
            self.assertTrue(patron_hex.match(valor))


if __name__ == "__main__":
    unittest.main()
