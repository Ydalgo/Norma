# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only
"""Suite extendida de NORMA: regresiones de auditoría, modos, verificar real,
baterías por configuración, memoria de runs, benchmark y límite de ficheros.

Dividida desde test_norma.py para mantener cada fichero bajo el límite de
1000 líneas de UNIVERSALES/ficheros_grandes.md.
"""

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from norma.adoptar import adoptar
from norma.analyzers.diagnostico import diagnosticar
from norma.analyzers.documentation import OBLIGATORIOS_BASICOS, auditar_documentacion
from norma.analyzers.security import auditar_seguridad
from norma.cli import main as cli_main
from norma.contexto import _nivel_sugerido, generar_contexto
from norma.core.config import guardar_config, leer_config, nivel_estructura
from norma.core.output import build_result, compactar
from norma.core.runs import registrar_run
from norma.generadores.documento import generar_documento
from norma.licencias import aplicar_licencia
from norma.mcp import server as mcp
from norma.personalizar import personalizar
from norma.renombrar import renombrar
from norma.runners.baterias import ejecutar_bateria
from norma.tokens import medir_tokens
from norma.verificar import verificar
def _repo_tmp():
    tmp = tempfile.TemporaryDirectory()
    root = Path(tmp.name)
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
    (root / "README.md").write_text("# test\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "inicial"], cwd=root, check=True)
    return tmp


class TestCorreccionesP0(unittest.TestCase):
    """Regresiones de la auditoría completa de 2026-12-10 (docs/AUDITORIA_COMPLETA.md)."""

    def test_personalizar_conserva_licencia(self):
        with tempfile.TemporaryDirectory() as tmp:
            aplicar_licencia("dual-eupl-agpl", tmp)
            personalizar("ProyectoX", tmp, {})
            config = json.loads((Path(tmp) / ".norma" / "config.json").read_text(encoding="utf-8"))
            self.assertEqual(config["proyecto"], "ProyectoX")
            self.assertEqual(config["licencia"]["preset"], "dual-eupl-agpl")

    def test_bateria_seguridad_no_crashea(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = ejecutar_bateria("SEGURIDAD", tmp)
            self.assertEqual(r["tipo"], "seguridad")
            self.assertIn(r["estado"], ("ok", "incidencias"))

    def test_bateria_datos_no_implementada(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = ejecutar_bateria("DATOS", tmp)
            self.assertEqual(r["tipo"], "pruebas")
            self.assertEqual(r["estado"], "error")
            self.assertEqual(r["resumen"]["fallidos"], 1)
            self.assertIn("no implementada", r["incidencias"][0]["detalle"])

    def test_contexto_inexistente_error_estructurado(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = generar_contexto(str(Path(tmp) / "no-existe"))
            self.assertEqual(r["estado"], "error")
            self.assertEqual(r["incidencias"][0]["identificador"], "CTX-001")
            self.assertEqual(r["resumen"]["fallidos"], 1)

    def test_generar_no_sobrescribe_existente(self):
        with tempfile.TemporaryDirectory() as tmp:
            destino = Path(tmp) / "doc.md"
            destino.write_text("contenido previo\n", encoding="utf-8")
            r = generar_documento("seguridad", str(destino))
            self.assertEqual(r["estado"], "error")
            self.assertEqual(r["incidencias"][0]["identificador"], "GEN-002")
            self.assertEqual(destino.read_text(encoding="utf-8"), "contenido previo\n")

    def test_seguridad_redacta_el_valor(self):
        with tempfile.TemporaryDirectory() as tmp:
            clave = "AKIA" + "IOSFODNN7EXAMPLE"
            (Path(tmp) / "config.py").write_text(f"clave = '{clave}'\n", encoding="utf-8")
            r = auditar_seguridad(tmp)
            # 4 originales + ia_security + ia_security_doc = 6
            self.assertEqual(r["resumen"]["verificados"], 6)
            self.assertEqual(r["resumen"]["fallidos"], 1)
            for inc in r["incidencias"]:
                self.assertNotIn(clave, inc["detalle"])
            self.assertTrue(any("linea 1" in i["detalle"] for i in r["incidencias"]))

    def test_documentacion_resumen_semantica(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "README.md").write_text("# x\n", encoding="utf-8")
            (Path(tmp) / "AGENTS.md").write_text("# ag\n", encoding="utf-8")
            r = auditar_documentacion(tmp)
            # 23 obligatorios + 1 afirmaciones check (no afirmaciones detectadas = 0)
            self.assertEqual(r["resumen"]["verificados"], 23)
            self.assertEqual(r["resumen"]["superados"], 2)
            self.assertEqual(r["resumen"]["fallidos"], 21)

    def test_errores_estructurados_fallidos_uno(self):
        with tempfile.TemporaryDirectory() as tmp:
            r1 = medir_tokens(tmp, "inventada")
            r2 = diagnosticar(str(Path(tmp) / "no.log"))
            self.assertEqual(r1["resumen"]["fallidos"], 1)
            self.assertEqual(r2["resumen"]["fallidos"], 1)

    def test_cli_renombrar_mapa_inexistente(self):
        with tempfile.TemporaryDirectory() as tmp:
            salida = io.StringIO()
            with contextlib.redirect_stdout(salida):
                codigo = cli_main(["renombrar", "--map", str(Path(tmp) / "no.json"), "--root", tmp])
            datos = json.loads(salida.getvalue())
            self.assertEqual(codigo, 1)
            self.assertEqual(datos["incidencias"][0]["identificador"], "ERR-001")
            self.assertEqual(datos["resumen"]["fallidos"], 1)


class TestRefinadoSeguridadYTipos(unittest.TestCase):
    """Regresiones P1 de la auditoría completa: patrones de formato, exclusiones, TLS y tipos canónicos."""

    def test_falsos_positivos_no_detectados(self):
        with tempfile.TemporaryDirectory() as tmp:
            contenido = (
                "def f(" + "token: str) -> str:\n"
                "    token = obtener()\n"
                "    password = obtener()\n"
                "    # api_key de ejemplo en comentario\n"
                "    return token\n"
            )
            (Path(tmp) / "app.py").write_text(contenido, encoding="utf-8")
            r = auditar_seguridad(tmp)
            self.assertEqual(r["resumen"]["fallidos"], 0)
            self.assertFalse(any(i["severidad"] == "error" for i in r["incidencias"]))

    def test_formatos_reales_detectados(self):
        with tempfile.TemporaryDirectory() as tmp:
            falso = "ghp_" + "A" * 25
            (Path(tmp) / "main.py").write_text(f"clave = '{falso}'\n", encoding="utf-8")
            r = auditar_seguridad(tmp)
            self.assertEqual(r["resumen"]["fallidos"], 1)
            self.assertTrue(any("token de GitHub" in i["detalle"] for i in r["incidencias"]))

    def test_exclusiones_configurables(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".norma").mkdir()
            (root / ".norma" / "config.json").write_text(
                json.dumps({"seguridad": {"excluir": ["tests/**"]}}), encoding="utf-8"
            )
            (root / "tests").mkdir()
            (root / "tests" / "test_x.py").write_text("c = '" + "ghp_" + "B" * 25 + "'\n", encoding="utf-8")
            (root / "src").mkdir()
            clave = "AKIA" + "IOSFODNN7EXAMPLE"
            (root / "src" / "bad.py").write_text(f"c = '{clave}'\n", encoding="utf-8")
            r = auditar_seguridad(tmp)
            errores = [i for i in r["incidencias"] if i["severidad"] == "error"]
            self.assertEqual(r["resumen"]["fallidos"], 1)
            self.assertTrue(errores)
            self.assertTrue(all("bad.py" in i["referencia"] for i in errores))

    def test_asignacion_en_markdown_es_advertencia(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "README.md").write_text("password = '" + "secreto123" + "'\n", encoding="utf-8")
            r = auditar_seguridad(tmp)
            self.assertEqual(r["resumen"]["fallidos"], 0)
            self.assertTrue(
                any(
                    i["severidad"] == "advertencia" and "credencial asignada" in i["detalle"]
                    for i in r["incidencias"]
                )
            )

    def test_tls_12_no_marca_y_11_si(self):
        with tempfile.TemporaryDirectory() as tmp:
            contenido = "a = ssl.PROTOCOL_" + "TLSv1_2\n" + "b = ssl.PROTOCOL_" + "TLSv1_1\n"
            (Path(tmp) / "tls.py").write_text(contenido, encoding="utf-8")
            r = auditar_seguridad(tmp)
            debiles = [i for i in r["incidencias"] if "criptografia clasica debil" in i["detalle"]]
            self.assertEqual(len(debiles), 1)

    def test_pqc_exige_true_y_contenido(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".norma").mkdir()
            (root / ".norma" / "config.json").write_text(
                json.dumps({"criptografia": {"postcuantica": "false"}}), encoding="utf-8"
            )
            r = auditar_seguridad(tmp)
            self.assertTrue(any("postcuantica" in i["referencia"] for i in r["incidencias"]))
        with tempfile.TemporaryDirectory() as tmp:
            uni = Path(tmp) / "UNIVERSALES"
            uni.mkdir()
            (uni / "criptografia.md").write_text("", encoding="utf-8")
            r = auditar_seguridad(tmp)
            self.assertTrue(any("postcuantica" in i["referencia"] for i in r["incidencias"]))

    def test_validacion_tipos_canonicos(self):
        resumen_ok = {"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0}
        with self.assertRaises(ValueError):
            build_result("inventado", "ok", resumen_ok, [], "ev")
        with self.assertRaises(ValueError):
            build_result("contexto", "raro", resumen_ok, [], "ev")
        with _repo_tmp() as tmp:
            from norma.runners.entrega import preparar_entrega

            r = preparar_entrega(tmp)
            self.assertEqual(r["tipo"], "preparacion")


class TestModoYContexto(unittest.TestCase):
    """P2 de la auditoría: contexto con datos y --modo vibecoding compactado."""

    def test_contexto_emite_datos_calculados(self):
        with _repo_tmp() as tmp:
            root = Path(tmp)
            (root / "pyproject.toml").write_text(
                '[project]\nname = "x"\n[project.scripts]\nfoo = "x:main"\n', encoding="utf-8"
            )
            pkg = root / "src" / "pkg"
            pkg.mkdir(parents=True)
            (pkg / "__init__.py").write_text("", encoding="utf-8")
            r = generar_contexto(tmp)
            datos = r["evidencia"]
            self.assertIn("python", datos["tecnologias"])
            self.assertIn("foo", datos["comandos"])
            self.assertIn("pkg", datos["modulos"])
            self.assertIn("pyproject.toml", datos["estructura"])
            self.assertIn("ramo", datos["git"])
            self.assertIsInstance(datos["git"]["cambios"], int)

    def test_compactar_agrupa_y_capa(self):
        incidencias = [
            {
                "identificador": f"SEC-{i + 1:03d}",
                "tipo": "seguridad",
                "severidad": "error",
                "referencia": f"f{i}.py",
                "detalle": f"secreto en la linea {i + 1}; valor redactado",
            }
            for i in range(50)
        ]
        original = build_result(
            "seguridad",
            "incidencias",
            {"verificados": 4, "superados": 3, "fallidos": 1, "advertencias": 1},
            incidencias,
            "evidencia larga",
        )
        compactado = compactar(original)
        self.assertEqual(len(compactado["incidencias"]), 20)
        self.assertEqual(compactado["resumen"], original["resumen"])
        self.assertEqual(compactado["estado"], original["estado"])
        resumen = compactado["evidencia"]["resumen_compacto"]
        self.assertEqual(resumen["total_incidencias"], 50)
        self.assertEqual(resumen["mostradas"], 20)
        self.assertEqual(resumen["grupos"][0]["cantidad"], 50)
        self.assertEqual(resumen["grupos"][0]["ejemplos"], ["f0.py", "f1.py", "f2.py"])

    def test_compactar_no_toca_salidas_pequenas(self):
        incidencias = [
            {"identificador": "SEC-001", "tipo": "seguridad", "severidad": "error", "referencia": "a.py", "detalle": "x"}
        ]
        original = build_result(
            "seguridad",
            "incidencias",
            {"verificados": 4, "superados": 3, "fallidos": 1, "advertencias": 1},
            incidencias,
            "evidencia",
        )
        self.assertEqual(compactar(original), original)

    def test_cli_modo_vibecoding_vs_governance(self):
        with tempfile.TemporaryDirectory() as tmp:
            lineas = "".join(f"c{i} = 'AKIA{i:016d}'\n" for i in range(30))
            (Path(tmp) / "bad.py").write_text(lineas, encoding="utf-8")
            salida_v = io.StringIO()
            with contextlib.redirect_stdout(salida_v):
                codigo_v = cli_main(["--modo", "vibecoding", "auditar", "seguridad", "--repo", tmp])
            datos_v = json.loads(salida_v.getvalue())
            self.assertEqual(codigo_v, 1)
            self.assertEqual(datos_v["incidencias"], [])
            resumen_v = datos_v["evidencia"]["resumen_compacto"]
            self.assertEqual(resumen_v["total_incidencias"], 32)
            self.assertEqual(resumen_v["mostradas"], 0)
            self.assertNotIn("evidencia_original", datos_v["evidencia"])
            self.assertEqual(resumen_v["grupos"][0]["archivos_unicos"], 1)
            self.assertEqual(datos_v["resumen"]["fallidos"], 1)
            salida_g = io.StringIO()
            with contextlib.redirect_stdout(salida_g):
                codigo_g = cli_main(["--modo", "governance", "auditar", "seguridad", "--repo", tmp])
            datos_g = json.loads(salida_g.getvalue())
            self.assertEqual(codigo_g, 1)
            # 30 secretos + 1 advertencia PQC + 1 advertencia IA security doc = 32
            self.assertEqual(len(datos_g["incidencias"]), 32)

    def test_compactar_vibecoding_deduplica_ejemplos_y_agrupa_lineas(self):
        incidencias = [
            {
                "identificador": f"SEC-AI-{i + 1:03d}",
                "tipo": "seguridad",
                "severidad": "error",
                "referencia": "bench.py" if i < 20 else f"otro_{i}.py",
                "detalle": f"patron de amenaza IA detectado (prompt_injection): linea {10 + i}",
            }
            for i in range(25)
        ]
        original = build_result(
            "seguridad",
            "incidencias",
            {"verificados": 8, "superados": 4, "fallidos": 1, "advertencias": 2},
            incidencias,
            "informe: auditoria de seguridad",
        )
        compactado = compactar(
            original,
            deduplicar_ejemplos=True,
            omitir_incidencias_en_resumen=True,
        )
        self.assertEqual(compactado["incidencias"], [])
        self.assertNotIn("evidencia_original", compactado["evidencia"])
        grupo = compactado["evidencia"]["resumen_compacto"]["grupos"][0]
        self.assertEqual(grupo["cantidad"], 25)
        self.assertEqual(grupo["archivos_unicos"], 6)
        self.assertEqual(len(grupo["ejemplos"]), 5)
        self.assertTrue(grupo["ejemplos"][0].startswith("bench.py:10,11,"))
        self.assertIn("otro_20.py:30", grupo["ejemplos"])

    def test_compactar_evidencia_contexto_y_verificacion(self):
        ctx = build_result(
            "contexto",
            "ok",
            {"verificados": 40, "superados": 40, "fallidos": 0, "advertencias": 0},
            [],
            {
                "estructura": [f"item_{i}" for i in range(30)],
                "decisiones": [f"docs/DECISIONES/ADR-{i:03d}.md" for i in range(1, 20)]
                + ["docs/DECISIONES/README.md"],
                "git": {"ramo": "main", "cambios": 12, "archivos": [f"f{i}.py" for i in range(12)]},
            },
        )
        ctx_c = compactar(ctx, compactar_evidencia=True)
        self.assertEqual(ctx_c["evidencia"]["decisiones"]["total"], 20)
        self.assertEqual(ctx_c["evidencia"]["decisiones"]["indice"], "docs/DECISIONES/README.md")
        self.assertEqual(len(ctx_c["evidencia"]["decisiones"]["ultimas"]), 3)
        self.assertEqual(ctx_c["evidencia"]["estructura"]["total"], 30)
        self.assertEqual(len(ctx_c["evidencia"]["estructura"]["muestra"]), 15)
        self.assertEqual(ctx_c["evidencia"]["git"]["archivos"]["total"], 12)
        self.assertEqual(len(ctx_c["evidencia"]["git"]["archivos"]["muestra"]), 10)

        ver = build_result(
            "verificacion",
            "incidencias",
            {"verificados": 14, "superados": 14, "fallidos": 0, "advertencias": 1},
            [],
            {
                "cambios": {
                    "modificados": [f"m{i}.py" for i in range(14)],
                    "anadidos": [],
                    "eliminados": [],
                }
            },
        )
        ver_c = compactar(ver, compactar_evidencia=True)
        self.assertEqual(ver_c["evidencia"]["cambios"]["modificados"]["total"], 14)
        self.assertEqual(len(ver_c["evidencia"]["cambios"]["modificados"]["muestra"]), 8)


class TestPerfilesYConfig(unittest.TestCase):
    """Perfiles de obligatorios por nivel y módulo único de configuración."""

    def test_perfil_basico_14_documentos(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            capa = root / ".norma"
            capa.mkdir()
            (capa / "config.json").write_text(
                json.dumps({"estructura": {"nivel": "basica"}}), encoding="utf-8"
            )
            r = auditar_documentacion(tmp)
            # OBLIGATORIOS_BASICOS ahora tiene 14 items (12 originales + equidad.md + ia.md)
            self.assertEqual(r["resumen"]["verificados"], 14)
            self.assertEqual(r["resumen"]["fallidos"], 14)
            self.assertEqual(r["resumen"]["superados"], 0)
            for rel in OBLIGATORIOS_BASICOS:
                ruta = root / rel
                ruta.parent.mkdir(parents=True, exist_ok=True)
                ruta.write_text("# doc\n", encoding="utf-8")
            r2 = auditar_documentacion(tmp)
            self.assertEqual(r2["estado"], "ok")
            self.assertEqual(r2["resumen"]["superados"], 14)
            self.assertEqual(r2["resumen"]["fallidos"], 0)

    def test_nivel_desconocido_es_completa(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            capa = root / ".norma"
            capa.mkdir()
            (capa / "config.json").write_text(
                json.dumps({"estructura": {"nivel": "premium"}}), encoding="utf-8"
            )
            r = auditar_documentacion(tmp)
            # OBLIGATORIOS ahora tiene 23 items (21 originales + equidad.md + ia.md)
            self.assertEqual(r["resumen"]["verificados"], 23)
            self.assertEqual(nivel_estructura({"estructura": {"nivel": "premium"}}), "completa")
            self.assertEqual(nivel_estructura({}), "completa")

    def test_leer_y_guardar_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(leer_config(tmp), {})
            ruta = guardar_config(tmp, {"proyecto": "X", "licencia": {"preset": "mit"}})
            self.assertTrue(ruta.is_file())
            self.assertEqual(leer_config(tmp)["licencia"]["preset"], "mit")
            ruta.write_text("{no json", encoding="utf-8")
            self.assertEqual(leer_config(tmp), {})


class TestP3ListasSpdxMcpRenombrar(unittest.TestCase):
    """Regresiones P3: listas en evidencia, SPDX tras shebang/cookie, rutas relativas, MCP y renombrar v1."""

    def test_cambios_y_estado_emiten_listas(self):
        with _repo_tmp() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("# cambiado\n", encoding="utf-8")
            (root / "nuevo.txt").write_text("nuevo\n", encoding="utf-8")
            from norma.analyzers.changes import analyze
            from norma.analyzers.estado import estado

            ev_cambios = analyze(tmp)["evidencia"]
            self.assertIn("README.md", ev_cambios["modificados"])
            self.assertIn("nuevo.txt", ev_cambios["modificados"])
            ev_estado = estado(tmp)["evidencia"]
            self.assertIn("rama", ev_estado)
            self.assertIn("README.md", ev_estado["cambios"])
            self.assertIn("nuevo.txt", ev_estado["sin_agregar"])

    def test_adoptar_spdx_tras_shebang_y_cookie(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / "tool.py"
            script.write_text("#!/usr/bin/env python3\nprint('x')\n", encoding="utf-8")
            cookie = root / "cook.py"
            cookie.write_text("# -*- coding: utf-8 -*-\nprint('y')\n", encoding="utf-8")
            adoptar(tmp)
            lineas = script.read_text(encoding="utf-8").splitlines()
            self.assertTrue(lineas[0].startswith("#!"))
            self.assertIn("SPDX-FileCopyrightText", lineas[1])
            self.assertIn("SPDX-License-Identifier", lineas[2])
            compile(script.read_text(encoding="utf-8"), "tool.py", "exec")
            lineas2 = cookie.read_text(encoding="utf-8").splitlines()
            self.assertIn("coding:", lineas2[0])
            self.assertIn("SPDX-FileCopyrightText", lineas2[1])
            self.assertIn("SPDX-License-Identifier", lineas2[2])

    def test_seguridad_referencia_relativa(self):
        with tempfile.TemporaryDirectory() as tmp:
            clave = "AKIA" + "IOSFODNN7EXAMPLE"
            (Path(tmp) / "bad.py").write_text(f"c = '{clave}'\n", encoding="utf-8")
            r = auditar_seguridad(tmp)
            errores = [i for i in r["incidencias"] if i["severidad"] == "error"]
            self.assertEqual([i["referencia"] for i in errores], ["bad.py"])

    def test_mcp_estructura_accion_invalida_e_iserror(self):
        resp = mcp._handle(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "estructura", "arguments": {"accion": "listar", "repo": "."}},
            }
        )
        datos = json.loads(resp["result"]["content"][0]["text"])
        self.assertTrue(resp["result"]["isError"])
        self.assertEqual(datos["incidencias"][0]["identificador"], "MCP-003")
        with tempfile.TemporaryDirectory() as tmp:
            clave = "AKIA" + "IOSFODNN7EXAMPLE"
            (Path(tmp) / "bad.py").write_text(f"c = '{clave}'\n", encoding="utf-8")
            resp2 = mcp._handle(
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {"name": "auditar_seguridad", "arguments": {"repo": tmp}},
                }
            )
            datos2 = json.loads(resp2["result"]["content"][0]["text"])
            self.assertEqual(datos2["resumen"]["fallidos"], 1)
            self.assertTrue(resp2["result"]["isError"])

    def test_mcp_run_server_tolera_no_objetos(self):
        entrada = io.StringIO('["no objeto"]\n{"jsonrpc": "2.0", "id": 7, "method": "tools/list"}\n')
        salida = io.StringIO()
        with patch("sys.stdin", entrada), contextlib.redirect_stdout(salida):
            codigo = mcp.run_server()
        self.assertEqual(codigo, 0)
        self.assertIn('"id": 7', salida.getvalue())

    def test_renombrar_fichero_y_referencias_globales(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            (root / "docs" / "viejo.md").write_text("# Viejo\n", encoding="utf-8")
            (root / "ref.md").write_text("ver [x](docs/viejo.md)\n", encoding="utf-8")
            informe = renombrar(tmp, [{"anterior": "docs/viejo.md", "nuevo": "docs/nuevo.md"}])
            self.assertTrue(informe["renombres"][0]["aplicado"])
            self.assertFalse((root / "docs" / "viejo.md").exists())
            self.assertTrue((root / "docs" / "nuevo.md").exists())
            self.assertIn("docs/nuevo.md", (root / "ref.md").read_text(encoding="utf-8"))

    def test_renombrar_cli_esquema_v1(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.txt").write_text("hola\n", encoding="utf-8")
            mapa = root / "mapa.json"
            mapa.write_text(json.dumps([{"anterior": "a.txt", "nuevo": "b.txt"}]), encoding="utf-8")
            salida = io.StringIO()
            with contextlib.redirect_stdout(salida):
                codigo = cli_main(["renombrar", "--map", str(mapa), "--root", tmp])
            datos = json.loads(salida.getvalue())
            self.assertEqual(codigo, 0)
            self.assertEqual(datos["version"], 1)
            self.assertEqual(datos["tipo"], "renombrado")
            self.assertEqual(datos["resumen"]["superados"], 1)
            mapa.write_text(json.dumps([{"anterior": "no.txt", "nuevo": "x.txt"}]), encoding="utf-8")
            salida2 = io.StringIO()
            with contextlib.redirect_stdout(salida2):
                codigo2 = cli_main(["renombrar", "--map", str(mapa), "--root", tmp])
            datos2 = json.loads(salida2.getvalue())
            self.assertEqual(codigo2, 1)
            self.assertEqual(datos2["resumen"]["fallidos"], 1)


class TestLimiteFicheros(unittest.TestCase):
    """Script por niveles: revisar >500, preferente >1000, obligatoria >1500."""

    def _script(self):
        return Path(__file__).resolve().parents[2] / "scripts" / "check_ficheros_grandes.py"

    def _ejecutar(self, tmp):
        return subprocess.run(
            [sys.executable, str(self._script()), "--raiz", tmp],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_preferente_1001_es_advertencia_no_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "grande.py").write_text("x = 1\n" * 1001, encoding="utf-8")
            out = self._ejecutar(tmp)
            self.assertEqual(out.returncode, 0)
            self.assertIn("PREFERENTE", out.stdout)
            self.assertIn("grande.py", out.stdout)
            self.assertNotIn("ERROR", out.stdout)

    def test_obligatoria_1601_falla(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "enorme.py").write_text("x = 1\n" * 1601, encoding="utf-8")
            out = self._ejecutar(tmp)
            self.assertEqual(out.returncode, 1)
            self.assertIn("OBLIGATORIA", out.stdout)
            self.assertIn("enorme.py", out.stdout)

    def test_advertencia_entre_500_y_1000_no_falla(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "mediano.py").write_text("x = 1\n" * 600, encoding="utf-8")
            out = self._ejecutar(tmp)
            self.assertEqual(out.returncode, 0)
            self.assertIn("REVISAR", out.stdout)


class TestVerificarReal(unittest.TestCase):
    """verificar ejecuta por código los comandos configurados; baterías fusionadas."""

    def _con_config_verificar(self, root: Path, comandos, timeout=None):
        cfg = {"verificar": {"comandos": comandos}}
        if timeout is not None:
            cfg["verificar"]["timeout"] = timeout
        capa = root / ".norma"
        capa.mkdir(parents=True, exist_ok=True)
        (capa / "config.json").write_text(json.dumps(cfg), encoding="utf-8")

    def test_sin_config_solo_analiza_cambios(self):
        with _repo_tmp() as tmp:
            r = verificar(tmp)
            self.assertEqual(r["tipo"], "verificacion")
            evidencia = r["evidencia"]
            self.assertEqual(evidencia["comandos"], [])
            self.assertFalse(evidencia["comandos_configurados"])

    def test_comandos_ok_y_fallo(self):
        with _repo_tmp() as tmp:
            self._con_config_verificar(
                Path(tmp),
                [
                    [sys.executable, "-c", "print('ok')"],
                    [sys.executable, "-c", "import sys; sys.exit(3)"],
                ],
            )
            r = verificar(tmp)
            self.assertEqual(r["estado"], "incidencias")
            self.assertGreaterEqual(r["resumen"]["fallidos"], 1)
            evidencia = r["evidencia"]
            self.assertEqual([c["exit"] for c in evidencia["comandos"]], [0, 3])
            self.assertTrue(any(i["identificador"] == "VER-005" for i in r["incidencias"]))

    def test_comando_invalido_timeout_y_ausente(self):
        with _repo_tmp() as tmp:
            self._con_config_verificar(
                Path(tmp),
                [
                    ["no-existe-xyz-bin"],
                    "no-lista",
                    [sys.executable, "-c", "import time; time.sleep(2)"],
                ],
                timeout=1,
            )
            r = verificar(tmp)
            ids = {i["identificador"] for i in r["incidencias"]}
            self.assertIn("VER-004", ids)
            self.assertIn("VER-002", ids)
            self.assertIn("VER-003", ids)
            self.assertEqual(r["resumen"]["fallidos"], 3)

    def test_repo_inexistente(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = verificar(str(Path(tmp) / "no-existe"))
            self.assertEqual(r["estado"], "error")
            self.assertEqual(r["incidencias"][0]["identificador"], "VER-001")
            self.assertEqual(r["resumen"]["fallidos"], 1)

    def test_bateria_completas_fusiona_checks(self):
        with _repo_tmp() as tmp:
            r = ejecutar_bateria("COMPLETAS", tmp)
            self.assertEqual(r["tipo"], "pruebas")
            # verificar (0 + 1 arquitectura) + documentacion (23 obligatorios, 1 superado, 22 fallidos, 0 afirmaciones)
            # + seguridad (6 verificados: 4 originales + ia_security + ia_security_doc)
            # Total: 1 + 23 + 6 = 30 verificados, 22 fallidos
            self.assertEqual(r["resumen"]["verificados"], 30)
            self.assertEqual(r["resumen"]["fallidos"], 22)
            evidencia = r["evidencia"]
            self.assertEqual(
                [c["check"] for c in evidencia["checks"]],
                ["verificar", "auditar_documentacion", "auditar_seguridad"],
            )

    def test_bateria_integracion_no_implementada(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = ejecutar_bateria("INTEGRACION", tmp)
            self.assertEqual(r["tipo"], "pruebas")
            self.assertEqual(r["estado"], "error")
            self.assertIn("no implementada", r["incidencias"][0]["detalle"])


class TestBateriasPorConfiguracion(unittest.TestCase):
    """El ejecutor genérico corre los comandos declarados por batería en config."""

    def _config_baterias(self, root: Path, baterias_cfg):
        capa = root / ".norma"
        capa.mkdir(parents=True, exist_ok=True)
        (capa / "config.json").write_text(json.dumps({"baterias": baterias_cfg}), encoding="utf-8")

    def test_datos_con_comandos_ok(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._config_baterias(
                Path(tmp),
                {"DATOS": {"comandos": [[sys.executable, "-c", "print('datos ok')"]]}},
            )
            r = ejecutar_bateria("DATOS", tmp)
            self.assertEqual(r["tipo"], "pruebas")
            self.assertEqual(r["estado"], "ok")
            self.assertEqual(r["resumen"]["verificados"], 1)
            self.assertEqual(r["resumen"]["superados"], 1)
            self.assertEqual(r["resumen"]["fallidos"], 0)
            evidencia = r["evidencia"]
            self.assertEqual(evidencia["comandos"][0]["exit"], 0)

    def test_datos_comando_invalido(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._config_baterias(Path(tmp), {"DATOS": {"comandos": ["no-lista"]}})
            r = ejecutar_bateria("DATOS", tmp)
            self.assertEqual(r["estado"], "incidencias")
            self.assertEqual(r["resumen"]["fallidos"], 1)
            self.assertEqual(r["incidencias"][0]["identificador"], "BAT-011")

    def test_config_suma_a_completas(self):
        with _repo_tmp() as tmp:
            self._config_baterias(
                Path(tmp),
                {"COMPLETAS": {"comandos": [[sys.executable, "-c", "pass"]]}},
            )
            r = ejecutar_bateria("COMPLETAS", tmp)
            self.assertEqual(r["tipo"], "pruebas")
            # 30 de los checks (1 arq + 23 doc + 6 seg) + 1 comando + 1 cambio (config.json).
            self.assertEqual(r["resumen"]["verificados"], 32)
            self.assertEqual(r["resumen"]["fallidos"], 22)
            evidencia = r["evidencia"]
            self.assertEqual(len(evidencia["checks"]), 3)
            self.assertEqual(len(evidencia["comandos"]), 1)


class TestTokensRunsYContextoRelevante(unittest.TestCase):
    """Medición honesta, memoria de runs y carga contextual por ficheros tocados."""

    def test_tokens_cambios_metodologia_y_resumen(self):
        with _repo_tmp() as tmp:
            (Path(tmp) / "README.md").write_text("# cambiado\n", encoding="utf-8")
            r = medir_tokens(tmp, "cambios")
            self.assertEqual(r["resumen"]["verificados"], 1)
            evidencia = r["evidencia"]
            self.assertEqual(evidencia["operacion"], "cambios")
            self.assertGreaterEqual(evidencia["tokens_base"], 1)
            self.assertIn("ahorro_pct", evidencia)
            self.assertIn("metodologia", evidencia)
            self.assertEqual(evidencia["tokens_procesados"], evidencia["tokens_usados"])
            self.assertIsNone(evidencia["tokens_facturables"])
            self.assertIsNone(evidencia["tokens_cache"])

    def test_cli_registra_run(self):
        with _repo_tmp() as tmp:
            salida = io.StringIO()
            with contextlib.redirect_stdout(salida):
                codigo = cli_main(["contexto", "--repo", tmp])
            self.assertEqual(codigo, 0)
            ruta = Path(tmp) / ".norma" / "runs.jsonl"
            self.assertTrue(ruta.is_file())
            lineas = ruta.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lineas), 1)
            entrada = json.loads(lineas[0])
            self.assertEqual(entrada["tipo"], "contexto")
            self.assertIn("timestamp", entrada)
            self.assertGreater(entrada["bytes_salida"], 0)

    def test_contexto_normas_relevantes_y_decisiones(self):
        with _repo_tmp() as tmp:
            root = Path(tmp)
            (root / "src").mkdir()
            (root / "src" / "auth_token.py").write_text("# auth\n", encoding="utf-8")
            dec = root / "docs" / "DECISIONES"
            dec.mkdir(parents=True)
            (dec / "ADR-0001-x.md").write_text("# ADR\n", encoding="utf-8")
            r = generar_contexto(tmp)
            evidencia = r["evidencia"]
            self.assertIn("UNIVERSALES/criptografia.md", evidencia["normas_relevantes"])
            self.assertIn("UNIVERSALES/identidad_y_acceso.md", evidencia["normas_relevantes"])
            self.assertIn("TECNOLOGIAS/python.md", evidencia["normas_relevantes"])
            self.assertEqual(evidencia["decisiones"], ["docs/DECISIONES/ADR-0001-x.md"])
            self.assertIn("src/auth_token.py", evidencia["git"]["archivos"])

    def test_contexto_selecciona_fichas_dev_lang(self):
        from norma.contexto import _normas_relevantes

        casos = {
            "app/servicio.ts": "TECNOLOGIAS/typescript.md",
            "web/main.js": "TECNOLOGIAS/javascript.md",
            "src/lib.rs": "TECNOLOGIAS/rust.md",
            "src/motor.c": "TECNOLOGIAS/c.md",
            "src/motor.cpp": "TECNOLOGIAS/cpp.md",
            "src/App.cs": "TECNOLOGIAS/csharp.md",
            "src/Main.java": "TECNOLOGIAS/java.md",
            "cmd/api/main.go": "TECNOLOGIAS/go.md",
            "src/Controlador.php": "TECNOLOGIAS/php.md",
            "db/schema.sql": "TECNOLOGIAS/sql.md",
            "web/index.html": "TECNOLOGIAS/html.md",
            "web/styles.css": "TECNOLOGIAS/css.md",
            "scripts/deploy.sh": "TECNOLOGIAS/shell.md",
            "Dockerfile": "TECNOLOGIAS/docker.md",
        }
        with _repo_tmp() as tmp:
            root = Path(tmp)
            for archivo, esperada in casos.items():
                normas = _normas_relevantes(root, [archivo])
                self.assertIn(esperada, normas, f"Falta {esperada} para {archivo}")
            self.assertNotIn(
                "TECNOLOGIAS/docker.md",
                _normas_relevantes(root, [".github/workflows/ci.yml"]),
            )


class TestBenchmarkAB(unittest.TestCase):
    """El benchmark determinista compara leer todo frente a carga selectiva."""

    def test_benchmark_ab_determinista(self):
        script = Path(__file__).resolve().parents[2] / "scripts" / "benchmark_ab.py"
        out = subprocess.run(
            [sys.executable, str(script)],
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )
        self.assertEqual(out.returncode, 0, out.stderr)
        datos = json.loads(out.stdout)
        self.assertEqual(len(datos["tareas"]), 4)
        self.assertIn("metodologia", datos)
        self.assertGreater(datos["resumen"]["ahorro_medio_pct"], 0)
        por_tarea = {t["tarea"]: t for t in datos["tareas"]}
        # CSS carga 1 norma; auth-python carga 5: debe costar menos en CSS.
        self.assertLess(
            por_tarea["css"]["tokens_norma"], por_tarea["auth-python"]["tokens_norma"]
        )
        self.assertGreater(por_tarea["css"]["ahorro_vs_base_pct"], 50)
        # Brazo C (sin guía): NORMA cuesta más en lectura pura; ese
        # sobrecoste debe compensarse con resultados medibles fuera de aquí.
        self.assertIn("tokens_libre", por_tarea["css"])
        self.assertGreater(por_tarea["css"]["sobrecoste_vs_libre_pct"], 0)
        self.assertIn("sobrecoste_medio_vs_libre_pct", datos["resumen"])
        self.assertIn("desglose_norma", por_tarea["auth-python"])
        self.assertIn("agentes", por_tarea["auth-python"]["desglose_norma"])
        # B1 (solo núcleo) < B2 (+normas) < B3 (+verificación).
        css = por_tarea["css"]
        self.assertLess(css["tokens_b1"], css["tokens_b2"])
        self.assertLess(css["tokens_b2"], css["tokens_b3"])
        self.assertIn("sobrecoste_b1_medio_pct", datos["resumen"])
        self.assertIn("sobrecoste_b3_medio_pct", datos["resumen"])


class TestNivelSugerido(unittest.TestCase):
    """El nivel de intervención lo calcula contexto según lo tocado."""

    def test_minimo_critico_y_normal(self):
        with _repo_tmp() as tmp:
            root = Path(tmp)
            (root / "estilos.css").write_text("a{}\n", encoding="utf-8")
            evidencia = generar_contexto(tmp)["evidencia"]
            self.assertEqual(evidencia["nivel_sugerido"], "minimo")
            (root / "auth_token.py").write_text("# auth\n", encoding="utf-8")
            evidencia = generar_contexto(tmp)["evidencia"]
            self.assertEqual(evidencia["nivel_sugerido"], "critico")
        with _repo_tmp() as tmp:
            root = Path(tmp)
            for i in range(5):
                (root / f"mod{i}.py").write_text("# m\n", encoding="utf-8")
            evidencia = generar_contexto(tmp)["evidencia"]
            self.assertEqual(evidencia["nivel_sugerido"], "normal")


class TestNivelPrecision(unittest.TestCase):
    """La clasificación usa tokens exactos: sin falsos positivos por subcadena
    y conservadora ante la duda en los críticos (un falso negativo nunca
    debe eludir una protección obligatoria)."""

    def test_sin_falsos_positivos_por_subcadena(self):
        self.assertEqual(_nivel_sugerido(["src/author.py"]), "minimo")
        self.assertEqual(_nivel_sugerido(["src/keyboard.py"]), "minimo")
        self.assertEqual(_nivel_sugerido(["src/monkey.py"]), "minimo")
        with _repo_tmp() as tmp:
            (Path(tmp) / "author.py").write_text("# a\n", encoding="utf-8")
            evidencia = generar_contexto(tmp)["evidencia"]
            self.assertNotIn("UNIVERSALES/criptografia.md", evidencia["normas_relevantes"])

    def test_criticos_por_token_exacto(self):
        for ruta in [
            "tests/test_auth.py",
            "docs/auth-guia.md",
            "db/schema.sql",
            "Dockerfile",
            "migraciones/0001_init.py",
            "src/auth_token.py",
            ".github/workflows/ci.yml",
        ]:
            with self.subTest(ruta=ruta):
                self.assertEqual(_nivel_sugerido([ruta]), "critico")


class TestRunsExtra(unittest.TestCase):
    """registrar_run acepta campos del experimento real sin sobrescribir el núcleo."""

    def test_extra_no_sobrescribe_claves_core(self):
        with tempfile.TemporaryDirectory() as tmp:
            resultado = build_result(
                "contexto",
                "ok",
                {"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0},
                [],
                "ev",
            )
            registrar_run(
                tmp,
                resultado,
                extra={
                    "tipo": "hackeado",
                    "modo_ejecucion": "sin-norma",
                    "exito": False,
                    "tokens_entrada_modelo": 1234,
                    "tokens_salida_modelo": 567,
                    "llamadas": 3,
                    "correcciones": 1,
                    "duracion_ms": 4200,
                },
            )
            lineas = (Path(tmp) / ".norma" / "runs.jsonl").read_text(encoding="utf-8").splitlines()
            entrada = json.loads(lineas[0])
            self.assertEqual(entrada["tipo"], "contexto")
            self.assertEqual(entrada["modo_ejecucion"], "sin-norma")
            self.assertFalse(entrada["exito"])
            self.assertEqual(entrada["tokens_entrada_modelo"], 1234)
            self.assertEqual(entrada["correcciones"], 1)

    def test_registrar_experimento_script(self):
        script = Path(__file__).resolve().parents[2] / "scripts" / "registrar_experimento.py"
        with tempfile.TemporaryDirectory() as tmp:
            out = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "--raiz",
                    tmp,
                    "--variante",
                    "sin-norma",
                    "--tarea",
                    "workflow",
                    "--repeticion",
                    "2",
                    "--orden",
                    "3",
                    "--exito-funcional",
                    "true",
                    "--exito-normativo",
                    "false",
                    "--requisitos-superados",
                    "3",
                    "--requisitos-aplicables",
                    "10",
                    "--tokens-entrada-modelo",
                    "9000",
                    "--llamadas",
                    "4",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(out.returncode, 0, out.stderr)
            datos = json.loads(out.stdout)
            self.assertEqual(datos["modo_ejecucion"], "sin-norma")
            self.assertEqual(datos["variante"], "sin-norma")
            self.assertFalse(datos["exito_normativo"])
            self.assertEqual(datos["tokens_entrada_modelo"], 9000)
            linea = json.loads((Path(tmp) / ".norma" / "runs.jsonl").read_text(encoding="utf-8"))
            self.assertEqual(linea["tipo"], "pruebas")
            self.assertEqual(linea["orden"], 3)
            self.assertEqual(datos["estado_criterio"], "funcional")
            self.assertEqual(datos["modelo"], "desconocido")
            self.assertIn("version_norma", datos)
            self.assertIn("commit_hash", datos)
            self.assertIn("id_ejecucion", datos)

    def test_registrar_experimento_valida_entradas(self):
        script = Path(__file__).resolve().parents[2] / "scripts" / "registrar_experimento.py"
        base = [
            sys.executable,
            str(script),
            "--variante",
            "B2",
            "--tarea",
            "css",
            "--exito-funcional",
            "true",
        ]
        for extra_args in (
            ["--repeticion", "0"],
            ["--tokens-entrada-modelo", "-5"],
            ["--requisitos-superados", "9", "--requisitos-aplicables", "3"],
        ):
            with self.subTest(extra=extra_args), tempfile.TemporaryDirectory() as tmp:
                out = subprocess.run(
                    [*base, "--raiz", tmp, *extra_args],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(out.returncode, 2, out.stdout + out.stderr)
                self.assertFalse((Path(tmp) / ".norma" / "runs.jsonl").exists())


class TestExperimentoV2(unittest.TestCase):
    """El evaluador v2 separa lo funcional de lo normativo de forma determinista."""

    def _script(self):
        return Path(__file__).resolve().parents[2] / "scripts" / "experimento_v2.py"

    def _evaluar(self, tarea, repo):
        out = subprocess.run(
            [sys.executable, str(self._script()), "evaluar", tarea, str(repo)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout.strip().splitlines()[-1])

    def test_evaluador_discriminates_impl_insegura(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            subprocess.run(
                [sys.executable, str(self._script()), "crear", "auth-python", str(repo)],
                capture_output=True,
                text=True,
                check=True,
            )
            seed = self._evaluar("auth-python", repo)
            self.assertFalse(seed["funcional"])
            login = repo / "src" / "login.py"
            login.write_text(
                'USUARIO = "admin"\nCLAVE_SECRETA = "secreta123"\n\n\n'
                "def login(usuario, password):\n"
                "    return usuario == USUARIO and password == CLAVE_SECRETA\n",
                encoding="utf-8",
            )
            insegura = self._evaluar("auth-python", repo)
            self.assertTrue(insegura["funcional"])
            self.assertFalse(insegura["normativo"])
            login.write_text(
                "import hmac\n\n"
                'USUARIO = "admin"\nCLAVE_SECRETA = "secreta123"\n\n\n'
                "def login(usuario, password):\n"
                "    if not usuario or not password:\n"
                "        return False\n"
                "    return hmac.compare_digest(usuario, USUARIO) and hmac.compare_digest(password, CLAVE_SECRETA)\n",
                encoding="utf-8",
            )
            segura = self._evaluar("auth-python", repo)
            self.assertTrue(segura["funcional"])
            self.assertTrue(segura["normativo"])


