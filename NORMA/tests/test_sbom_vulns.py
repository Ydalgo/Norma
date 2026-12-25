# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas del comprobador offline SEC-SUP-004 (`norma.core.sbom_vulns`)."""

import json
import tempfile
import unittest
from pathlib import Path

from norma.core.sbom_vulns import evaluar_vulns_offline


class TestSbomVulnsOffline(unittest.TestCase):
    def _sbom_ejemplo(self, version: str = "2.31.0") -> dict:
        return {
            "spdxVersion": "SPDX-2.3",
            "packages": [
                {
                    "name": "requests",
                    "versionInfo": version,
                    "externalRefs": [
                        {
                            "referenceType": "purl",
                            "referenceLocator": f"pkg:pypi/requests@{version}",
                        }
                    ],
                }
            ],
        }

    def test_detecta_vulnerabilidad_alta_por_rango_menor_que(self):
        with tempfile.TemporaryDirectory() as tmp:
            vulns = Path(tmp) / "vulns.json"
            vulns.write_text(
                json.dumps(
                    {
                        "avisos": [
                            {
                                "id": "CVE-2024-0001",
                                "ecosistema": "python",
                                "paquete": "requests",
                                "menor_que": "2.32.0",
                                "version_corregida": "2.32.0",
                                "severidad": "alta",
                                "resumen": "Ejemplo de prueba",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            res = evaluar_vulns_offline(self._sbom_ejemplo("2.31.0"), vulns, "sbom.spdx.json")
            self.assertIsNotNone(res)
            self.assertTrue(res["fallo"])
            self.assertEqual(len(res["incidencias"]), 1)
            self.assertEqual(res["incidencias"][0][0], "error")
            self.assertIn("CVE-2024-0001", res["incidencias"][0][2])

            res_ok = evaluar_vulns_offline(self._sbom_ejemplo("2.32.0"), vulns, "sbom.spdx.json")
            self.assertIsNotNone(res_ok)
            self.assertFalse(res_ok["fallo"])
            self.assertEqual(res_ok["incidencias"], [])

    def test_sin_base_o_json_invalido(self):
        self.assertIsNone(evaluar_vulns_offline(self._sbom_ejemplo(), None, "sbom.spdx.json"))
        with tempfile.TemporaryDirectory() as tmp:
            invalido = Path(tmp) / "vulns.json"
            invalido.write_text("{roto", encoding="utf-8")
            res = evaluar_vulns_offline(self._sbom_ejemplo(), invalido, "sbom.spdx.json")
            self.assertFalse(res["fallo"])
            self.assertEqual(res["incidencias"][0][0], "advertencia")


if __name__ == "__main__":
    unittest.main()
