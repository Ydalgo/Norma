# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas del soporte SBOM multi-ecosistema (Rust, Go, Maven, NuGet, Composer)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from norma.core.sbom import descubrir, generar


class TestSbomEcosistemas(unittest.TestCase):
    """Verifica extracción determinista stdlib para los 5 ecosistemas adicionales."""

    def test_rust_cargo_toml_y_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            (r / "Cargo.toml").write_text(
                '[package]\nname = "demo-rs"\nversion = "0.2.0"\n\n[dependencies]\nserde = "1.0"\n',
                encoding="utf-8",
            )
            (r / "Cargo.lock").write_text(
                '[[package]]\nname = "serde"\nversion = "1.0.210"\n',
                encoding="utf-8",
            )
            desc = descubrir(r)
            doc = generar(r)
        self.assertEqual(desc.raiz_paquete["nombre"], "demo-rs")
        self.assertEqual(desc.resueltas[("cargo", "serde")].version, "1.0.210")
        nombres = {p["name"] for p in doc["packages"]}
        self.assertIn("serde", nombres)

    def test_go_mod(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            (r / "go.mod").write_text(
                "module example.com/app\n\ngo 1.22\n\nrequire (\n\tgithub.com/pkg/errors v0.9.1\n)\n",
                encoding="utf-8",
            )
            desc = descubrir(r)
            doc = generar(r)
        self.assertEqual(desc.raiz_paquete["nombre"], "example.com/app")
        self.assertIn(("go", "github.com/pkg/errors"), desc.resueltas)
        self.assertTrue(any(p["name"] == "github.com/pkg/errors" for p in doc["packages"]))

    def test_maven_pom_xml(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            (r / "pom.xml").write_text(
                "<project><artifactId>demo-java</artifactId><version>1.0.0</version>"
                "<dependencies><dependency><groupId>org.slf4j</groupId>"
                "<artifactId>slf4j-api</artifactId><version>2.0.12</version>"
                "</dependency></dependencies></project>",
                encoding="utf-8",
            )
            desc = descubrir(r)
        self.assertEqual(desc.raiz_paquete["nombre"], "demo-java")
        self.assertEqual(desc.dependencias[0].nombre, "org.slf4j:slf4j-api")

    def test_nuget_csproj(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            (r / "App.csproj").write_text(
                '<Project Sdk="Microsoft.NET.Sdk"><ItemGroup>'
                '<PackageReference Include="Newtonsoft.Json" Version="13.0.3" />'
                "</ItemGroup></Project>",
                encoding="utf-8",
            )
            desc = descubrir(r)
        self.assertEqual(desc.dependencias[0].nombre, "Newtonsoft.Json")
        self.assertEqual(desc.dependencias[0].especificador, "13.0.3")

    def test_php_composer_json_y_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            (r / "composer.json").write_text(
                json.dumps({"name": "acme/web", "require": {"php": ">=8.2", "monolog/monolog": "^3.0"}}),
                encoding="utf-8",
            )
            (r / "composer.lock").write_text(
                json.dumps({"packages": [{"name": "monolog/monolog", "version": "3.7.0"}]}),
                encoding="utf-8",
            )
            desc = descubrir(r)
        self.assertEqual(desc.resueltas[("composer", "monolog/monolog")].version, "3.7.0")


if __name__ == "__main__":
    unittest.main()
