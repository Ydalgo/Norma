# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pruebas unitarias e integración CLI para F5.3 (JSON-first, render MD y memoria)."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from norma.cli import main as cli_main
from norma.cli_gobernanza_json import COMANDOS  # noqa: F401 - cubre ARQ-007
from norma.core.gobernanza_json import (
    crear_idea,
    descartar_idea,
    listar_adrs,
    listar_excepciones,
    listar_ideas,
    promover_idea,
    registrar_adr,
    registrar_excepcion,
    sustituir_adr,
)
from norma.core.memoria_vibecoding import (
    consultar_memoria,
    exportar_memoria,
    registrar_entrada_vibecoding,
    sanitizar_texto,
)
from norma.core.render_md import (
    renderizar_adrs_index,
    renderizar_excepciones_md,
    renderizar_ideas_md,
    renderizar_roadmap_desde_json,
    renderizar_todo,
)


class TestF53GobernanzaJson(unittest.TestCase):
    """Verifica ciclo de vida JSON-first, renderizado MD y bitácora sanitizada."""

    def test_ciclo_idea_crear_promover_y_descartar(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            idea1 = crear_idea(
                root, "Motor de cache AST", prioridad="ALTA", area="core",
                origen="Auditoria", necesidad="Evitar reparseo", propuesta="Cache LRU",
                beneficios=["Velocidad"], riesgos=["Memoria"],
            )
            self.assertEqual(idea1["id"], "IDEA-001")
            self.assertEqual(idea1["estado"], "PROPUESTA")
            self.assertFalse((root / ".norma" / "roadmap.json").exists())

            promovida = promover_idea(root, "IDEA-001", "F5.5", prioridad=85)
            self.assertEqual(promovida["estado"], "PLANIFICADA")
            self.assertEqual(promovida["tarea_id"], "TSK-IDEA-001")

            rm = json.loads((root / ".norma" / "roadmap.json").read_text(encoding="utf-8"))
            self.assertEqual(rm["tareas"][0]["id"], "TSK-IDEA-001")
            self.assertEqual(rm["tareas"][0]["fase_id"], "F5.5")

            idea2 = crear_idea(root, "Soporte SOAP legado")
            descartada = descartar_idea(root, idea2["id"], "Sin demanda real")
            self.assertEqual(descartada["estado"], "DESCARTADA")
            self.assertEqual(len(listar_ideas(root, estado="PLANIFICADA")), 1)

    def test_adr_y_excepciones_con_render_md(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a1 = registrar_adr(root, "Uso de JSON-first")
            a2 = registrar_adr(root, "Consolidacion v2")
            sustituir_adr(root, a1["id"], a2["id"])
            adrs = listar_adrs(root)
            self.assertEqual(adrs[0]["estado"], "SUSTITUIDO")
            self.assertEqual(adrs[0]["sustituido_por"], "ADR-0002")

            exc = registrar_excepcion(
                root, "SEC-001", "Fixture legacy", "Bajo", "Aislamiento", "Ydalgo", "2027-01-01", "Retirar"
            )
            self.assertEqual(exc["id"], "EXC-001")
            self.assertEqual(len(listar_excepciones(root)), 1)

            crear_idea(root, "Idea con ficha")
            (root / ".norma" / "roadmap.json").write_text(
                json.dumps({
                    "version": 1,
                    "fases": [{"id": "F1", "nombre": "Fase 1", "orden": 1}],
                    "tareas": [{"id": "T1", "fase_id": "F1", "titulo": "Pendiente", "estado": "PENDING", "criticidad": "ALTA", "prioridad": 90}],
                }),
                encoding="utf-8",
            )
            res = renderizar_todo(root)
            self.assertTrue(res["ok"])
            self.assertTrue(renderizar_adrs_index(root) is False)  # ya idempotente
            self.assertTrue(renderizar_excepciones_md(root) is False)
            self.assertEqual(renderizar_ideas_md(root), 0)
            self.assertFalse(renderizar_roadmap_desde_json(root))
            self.assertIn("Pendiente", (root / "docs" / "ROADMAP.md").read_text(encoding="utf-8"))
            self.assertIn("IDEA-001", (root / "docs" / "IDEAS" / "README.md").read_text(encoding="utf-8"))
            self.assertIn("ADR-0001", (root / "docs" / "DECISIONES" / "README.md").read_text(encoding="utf-8"))
            self.assertIn("EXC-001", (root / "docs" / "seguridad" / "excepciones.md").read_text(encoding="utf-8"))

    def test_memoria_vibecoding_sanitiza_secretos_y_pii(self):
        crudo = (
            "Clave " + "AKIA" + "0123456789ABCDEF, "
            "token " + "ghp_" + "AbCdEfGhIjKlMnOpQrStUvWxYz1234, "
            "correo usuario@ejemplo.com en C:\\Users\\ydalgo\\proyecto"
        )
        limpio = sanitizar_texto(crudo)
        self.assertNotIn("0123456789ABCDEF", limpio)
        self.assertNotIn("AbCdEfGhIjKlMnOpQrStUvWxYz1234", limpio)
        self.assertNotIn("usuario@ejemplo.com", limpio)
        self.assertNotIn("ydalgo", limpio)
        self.assertIn("[REDACTADO:AWS]", limpio)
        self.assertIn("[REDACTADO:EMAIL]", limpio)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ent = registrar_entrada_vibecoding(
                root, app="Antigravity", proveedor="Google", modelo="Gemini",
                intencion="Probar bitacora", prompt=crudo,
                operaciones=["editar"], archivos=["a.py"], decisiones=["JSON-first"], hito="Hito 1",
            )
            self.assertTrue(ent["id"])
            cons = consultar_memoria(root)
            self.assertEqual(cons["memoria"]["total_entradas"], 1)
            self.assertEqual(len(cons["entradas"]), 1)
            exp = exportar_memoria(root, root / ".norma" / "export.json")
            self.assertEqual(len(exp["entradas"]), 1)
            self.assertTrue((root / ".norma" / "export.json").is_file())

    def test_cli_gobernanza_json_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc1 = cli_main(["--repo", tmp, "idea", "crear", "--titulo", "Idea CLI"])
                rc2 = cli_main(["--repo", tmp, "memoria", "registrar", "--app", "OpenCode", "--hito", "Inicio"])
                rc3 = cli_main(["--repo", tmp, "render"])
            self.assertEqual((rc1, rc2, rc3), (0, 0, 0))
            lineas = [json.loads(ln) for ln in buf.getvalue().strip().splitlines()]
            self.assertEqual(lineas[0]["evidencia"]["idea"]["id"], "IDEA-001")
            self.assertEqual(lineas[1]["tipo"], "memoria")
            self.assertTrue(lineas[2]["ok"])


if __name__ == "__main__":
    unittest.main()
