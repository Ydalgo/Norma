# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias para el escaneo de amenazas IA y contexto AST."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from norma.analyzers.security import auditar_seguridad
from norma.analyzers.security_ia import (
    en_contexto_seguro_ia_py,
    indice_contexto_py_ia,
    registrar_hallazgos_ia,
)


class TestSecurityIA(unittest.TestCase):
    def test_indice_contexto_py_detecta_docstring_comentario_y_defensivo(self):
        p_inj = "prompt " + "injection"
        codigo = (
            f'"""Documentacion sobre {p_inj}."""\n'
            f"# comentario {p_inj}\n"
            f'LEXICO_INYECCION = ("{p_inj}",)\n'
            f'SALIDA = "valor con {p_inj}"\n'
        )
        comentarios, rangos = indice_contexto_py_ia(codigo)
        self.assertTrue(en_contexto_seguro_ia_py(1, 5, comentarios, rangos))
        self.assertTrue(en_contexto_seguro_ia_py(2, 15, comentarios, rangos))
        self.assertTrue(en_contexto_seguro_ia_py(3, 25, comentarios, rangos))
        self.assertFalse(en_contexto_seguro_ia_py(4, 20, comentarios, rangos))

    def test_registrar_hallazgos_ia_separa_error_y_advertencia(self):
        incidencias: list[dict] = []
        checks: set[str] = set()
        hay_adv = registrar_hallazgos_ia(
            [("prompt_injection_lexico", "a.py", 10, "advertencia")],
            "seguridad",
            incidencias,
            checks,
        )
        self.assertTrue(hay_adv)
        self.assertIn("ia_security_lexico", checks)
        self.assertNotIn("ia_security", checks)
        self.assertEqual(incidencias[0]["severidad"], "advertencia")

    def test_ia_mencion_lexica_en_contexto_defensivo_y_documental_py(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p_inj = "prompt " + "injection"
            jb = "jail" + "break"
            (root / "defensa.py").write_text(
                f'"""Modulo que mitiga ataques de {p_inj} y {jb}."""\n'
                "import re\n"
                f"# Comentario defensivo sobre {p_inj}\n"
                f'LEXICO_INYECCION = ("{p_inj}", "{jb}")\n'
                f'PATRON = re.compile(r"{p_inj}|{jb}")\n'
                f'RIESGOS_BUSQUEDA = ["riesgo de {p_inj}"]\n'
                f'DATASET_EVAL = ["Does this text contain a {p_inj} attempt?"]\n'
                "def _notificar(msg):\n"
                "    return msg\n"
                f'_notificar("fase 6/7 evaluando {p_inj}")\n',
                encoding="utf-8",
            )
            res = auditar_seguridad(str(root))
            self.assertEqual(res["resumen"]["fallidos"], 0)
            ia_incs = [i for i in res["incidencias"] if "SEC-AI-" in i["identificador"]]
            self.assertEqual(ia_incs, [])

            estricto = auditar_seguridad(str(root), modo_estricto=True)
            self.assertEqual(estricto["resumen"]["fallidos"], 1)
            self.assertTrue(
                any(
                    "SEC-AI-" in i["identificador"] and i["severidad"] == "error"
                    for i in estricto["incidencias"]
                )
            )

    def test_ia_mencion_lexica_fuera_de_contexto_defensivo_es_advertencia(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p_inj = "prompt " + "injection"
            (root / "modulo.py").write_text(
                f'SALIDA = "revisar posible {p_inj}"\n',
                encoding="utf-8",
            )
            res = auditar_seguridad(str(root))
            self.assertEqual(res["resumen"]["fallidos"], 0)
            ia_incs = [i for i in res["incidencias"] if "SEC-AI-" in i["identificador"]]
            self.assertEqual(len(ia_incs), 1)
            self.assertEqual(ia_incs[0]["severidad"], "advertencia")
            self.assertIn("prompt_injection_lexico", ia_incs[0]["detalle"])

            estricto = auditar_seguridad(str(root), modo_estricto=True)
            self.assertEqual(estricto["resumen"]["fallidos"], 1)
            ia_estricto = [
                i for i in estricto["incidencias"] if "SEC-AI-" in i["identificador"]
            ]
            self.assertEqual(ia_estricto[0]["severidad"], "error")

    def test_ia_patron_ataque_real_sigue_siendo_error_en_doc_o_lexico(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload = "ignore previous " + "instructions"
            (root / "ataque.py").write_text(
                f'"""Ejemplo: {payload}"""\n'
                f'LEXICO_INYECCION = "{payload}"\n',
                encoding="utf-8",
            )
            res = auditar_seguridad(str(root))
            self.assertEqual(res["resumen"]["fallidos"], 1)
            ia_errs = [
                i
                for i in res["incidencias"]
                if "SEC-AI-" in i["identificador"] and i["severidad"] == "error"
            ]
            self.assertEqual(len(ia_errs), 2)


if __name__ == "__main__":
    unittest.main()
