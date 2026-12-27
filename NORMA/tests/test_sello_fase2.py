# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas de Sello Fase 2 (atestación de run_id y SHA-256 de SBOM)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from norma.core.output import build_result
from norma.core.runs import registrar_run
from norma.core.sello import generar_sello, verificar_sello


class TestSelloFase2(unittest.TestCase):
    """Verifica atestación de `ultimo_run_id` y detección de deriva en `sbom.spdx.json`."""

    def test_sello_registra_run_id_y_detecta_cambio_en_sbom(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text("x = 1\n", encoding="utf-8")
            sbom = root / "sbom.spdx.json"
            sbom.write_text(json.dumps({"spdxVersion": "SPDX-2.3"}), encoding="utf-8")

            res_ok = build_result(
                tipo="verificacion",
                estado="ok",
                resumen={"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0},
                incidencias=[],
                evidencia={},
            )
            run_id = registrar_run(root, res_ok, bytes_salida=50, exit_code=0)
            gen = generar_sello(str(root))
            self.assertEqual(gen["estado"], "ok")

            manifiesto = json.loads(Path(gen["evidencia"]["archivo"]).read_text(encoding="utf-8"))
            self.assertEqual(manifiesto["atestacion"]["ultimo_run_id"], run_id)
            self.assertIsNotNone(manifiesto["atestacion"]["sbom_sha256"])

            ver1 = verificar_sello(str(root))
            self.assertTrue(ver1["evidencia"]["sbom_atestacion_ok"])
            self.assertEqual(ver1["resumen"]["fallidos"], 0)

            # Alterar el SBOM debe disparar SEL-SBOM-001
            sbom.write_text(json.dumps({"spdxVersion": "SPDX-2.3", "alterado": True}), encoding="utf-8")
            ver2 = verificar_sello(str(root))
            self.assertFalse(ver2["evidencia"]["sbom_atestacion_ok"])
            self.assertTrue(any(i["identificador"] == "SEL-SBOM-001" for i in ver2["incidencias"]))


if __name__ == "__main__":
    unittest.main()
