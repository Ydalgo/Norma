# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Servidor MCP (stdio) para DevTools/Norma.

Expone las herramientas de verificacion y analisis como herramientas MCP,
permitiendo que agentes como Antigravity y Codex consuman `norma` de forma nativa.
"""

import json
import sys
from collections.abc import Callable
from pathlib import Path

from ..adoptar import adoptar
from ..analyzers.arquitectura import auditar_arquitectura
from ..analyzers.changes import analyze
from ..analyzers.diagnostico import diagnosticar
from ..analyzers.documentation import auditar_documentacion
from ..analyzers.duplicacion import auditar_codigo
from ..analyzers.estado import estado
from ..analyzers.security import auditar_seguridad
from ..comparar import comparar
from ..contexto import generar_contexto
from ..core.doc_tecnico import escribir_doc_tecnico_local
from ..core.flujos import ejecutar_flujo
from ..core.output import DETALLES_VALIDOS, aplicar_detalle, build_result, compactar
from ..core.preflight import generar_preflight
from ..core.runs import consultar_run, listar_runs, registrar_run
from ..documentar import documentar
from ..estructura import aplicar_estructura
from ..generadores.documento import generar_documento
from ..licencias import PRESET_POR_DEFECTO, aplicar_licencia, listar_presets
from ..personalizar import personalizar
from ..runners.baterias import ejecutar_bateria
from ..runners.entrega import preparar_entrega
from ..tokens import medir_tokens
from ..verificar import verificar
from ..reporting.roadmap_sync import sync_all, check_sync

from ..dependencias import APP_SLUG, APP_VERSION
from .tools import TOOLS

SERVER_INFO = {"name": APP_SLUG, "version": APP_VERSION}
PROTOCOL_VERSION = "2024-11-05"

def _tool_licencia(args: dict) -> dict:
    if args.get("accion", "listar") == "aplicar":
        return aplicar_licencia(
            args.get("preset", PRESET_POR_DEFECTO),
            args.get("repo", "."),
            force=bool(args.get("force", False)),
        )
    return listar_presets(args.get("repo", "."))


def _tool_estructura(args: dict) -> dict:
    if args.get("accion", "aplicar") == "aplicar":
        return aplicar_estructura(args.get("repo", "."), force=bool(args.get("force", False)))
    return build_result(
        tipo="error",
        estado="error",
        resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
        incidencias=[
            {
                "identificador": "MCP-003",
                "tipo": "error",
                "severidad": "error",
                "referencia": "estructura",
                "detalle": "accion no soportada; usa aplicar",
            }
        ],
        evidencia="estructura",
    )


def _tool_roadmap_sync(args: dict) -> dict:
    repo = args.get("repo", ".")
    if bool(args.get("check_only", False)):
        roadmap_ok, changelog_ok = check_sync(Path(repo))
        ok = roadmap_ok and changelog_ok
        return build_result(
            tipo="roadmap_sync",
            estado="ok" if ok else "incidencias",
            resumen={
                "verificados": 2 if ok else 1,
                "superados": 2 if ok else 1,
                "fallidos": 0 if ok else 1,
                "advertencias": 0,
            },
            incidencias=[] if ok else [
                {
                    "identificador": "ROADMAP-SYNC-001",
                    "tipo": "roadmap",
                    "severidad": "error",
                    "referencia": "ROADMAP.md/CHANGELOG.md",
                    "detalle": f"Deriva detectada: ROADMAP={'OK' if roadmap_ok else 'FALLO'}, CHANGELOG={'OK' if changelog_ok else 'FALLO'}",
                }
            ],
            evidencia=f"check_only=true, roadmap_ok={roadmap_ok}, changelog_ok={changelog_ok}",
        )
    r_changed, c_changed = sync_all(Path(repo))
    return build_result(
        tipo="roadmap_sync",
        estado="ok",
        resumen={"verificados": 2, "superados": 2, "fallidos": 0, "advertencias": 0},
        incidencias=[],
        evidencia=f"roadmap_changed={r_changed}, changelog_changed={c_changed}",
    )


def _error_accion(referencia: str, detalle: str) -> dict:
    return build_result(
        tipo="error",
        estado="error",
        resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
        incidencias=[
            {
                "identificador": "MCP-003",
                "tipo": "error",
                "severidad": "error",
                "referencia": referencia,
                "detalle": detalle,
            }
        ],
        evidencia=referencia,
    )


def _con_detalle(resultado: dict, args: dict, defecto: str = "resumen") -> dict:
    det = args.get("detalle", defecto)
    if det not in DETALLES_VALIDOS:
        det = defecto
    return aplicar_detalle(resultado, det)


def _cap_inspeccionar(args: dict) -> dict:
    accion = args.get("accion", "preflight")
    repo = args.get("repo", ".")
    if accion == "contexto":
        res = generar_contexto(repo)
    elif accion == "cambios":
        res = analyze(repo)
    elif accion == "estado":
        res = estado(repo)
    elif accion == "preflight":
        res = generar_preflight(repo, tarea=str(args.get("tarea") or ""), archivos=args.get("archivos"))
    elif accion == "comparar":
        res = comparar(repo, args.get("base", "HEAD"), args.get("head", "HEAD"))
    else:
        return _error_accion("norma_inspeccionar", f"accion no soportada: {accion}")
    return _con_detalle(res, args, "resumen")


def _cap_ejecutar(args: dict) -> dict:
    res = ejecutar_flujo(args.get("repo", "."), flujo=str(args.get("flujo", "cambios")))
    return _con_detalle(res, args, "minimo")


def _cap_auditar(args: dict) -> dict:
    area = args.get("area", "arquitectura")
    repo = args.get("repo", ".")
    mapa = {
        "documentacion": auditar_documentacion,
        "seguridad": auditar_seguridad,
        "codigo": auditar_codigo,
        "arquitectura": auditar_arquitectura,
    }
    fn = mapa.get(area)
    if fn is None:
        return _error_accion("norma_auditar", f"area no soportada: {area}")
    return _con_detalle(fn(repo), args, "resumen")


def _cap_documentar(args: dict) -> dict:
    accion = args.get("accion", "doc_tecnico")
    repo = args.get("repo", ".")
    if accion == "documentar":
        return documentar(repo)
    if accion == "generar_documento":
        return generar_documento(args.get("tipo", ""), args.get("destino", "docs/"), args.get("contexto", ""))
    if accion == "doc_tecnico":
        ruta = escribir_doc_tecnico_local(repo)
        return build_result(
            tipo="documentacion",
            estado="ok",
            resumen={"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0},
            incidencias=[],
            evidencia={"accion": "doc_tecnico_generar", "archivo": str(ruta)},
        )
    if accion == "roadmap_sync":
        return _tool_roadmap_sync(args)
    return _error_accion("norma_documentar", f"accion no soportada: {accion}")


def _cap_proyecto(args: dict) -> dict:
    accion = args.get("accion", "adoptar")
    repo = args.get("repo", ".")
    if accion == "adoptar":
        return adoptar(repo, dry_run=bool(args.get("dry_run", True)), force=bool(args.get("force", False)))
    if accion == "estructura":
        return aplicar_estructura(repo, force=bool(args.get("force", False)))
    if accion == "licencia":
        return aplicar_licencia(args.get("preset", PRESET_POR_DEFECTO), repo, force=bool(args.get("force", False)))
    if accion == "personalizar":
        return personalizar(args.get("proyecto", "proyecto"), repo, args.get("config") or {})
    return _error_accion("norma_proyecto", f"accion no soportada: {accion}")


def _cap_resultados(args: dict) -> dict:
    accion = args.get("accion", "listar")
    repo = args.get("repo", ".")
    if accion == "listar":
        return listar_runs(repo, limit=int(args.get("limit", 20)))
    if accion == "consultar":
        inc = str(args.get("incidencia") or "").strip() or None
        return consultar_run(repo, str(args.get("run_id") or ""), incidencia_id=inc)
    if accion == "tokens":
        return medir_tokens(repo, args.get("operacion", "contexto"))
    return _error_accion("norma_resultados", f"accion no soportada: {accion}")


_TOOL_HANDLERS: dict[str, Callable[[dict], dict]] = {
    "cambios": lambda args: analyze(args.get("repo", ".")),
    "contexto": lambda args: generar_contexto(args.get("repo", ".")),
    "verificar": lambda args: verificar(args.get("repo", ".")),
    "auditar_documentacion": lambda args: auditar_documentacion(args.get("repo", ".")),
    "auditar_seguridad": lambda args: auditar_seguridad(args.get("repo", ".")),
    "auditar_codigo": lambda args: auditar_codigo(args.get("repo", ".")),
    "auditar_arquitectura": lambda args: auditar_arquitectura(args.get("repo", ".")),
    "diagnostico": lambda args: diagnosticar(args.get("log")),
    "pruebas": lambda args: ejecutar_bateria(args.get("bateria", "CAMBIOS"), args.get("repo", ".")),
    "generar_documento": lambda args: generar_documento(args.get("tipo", ""), args.get("destino", "docs/"), args.get("contexto", "")),
    "estado": lambda args: estado(args.get("repo", ".")),
    "preparar_entrega": lambda args: preparar_entrega(args.get("repo", ".")),
    "documentar": lambda args: documentar(args.get("repo", ".")),
    "comparar": lambda args: comparar(args.get("repo", "."), args.get("base", "HEAD"), args.get("head", "HEAD")),
    "personalizar": lambda args: personalizar(args.get("proyecto", "proyecto"), args.get("repo", "."), args.get("config") or {}),
    "licencia": _tool_licencia,
    "estructura": _tool_estructura,
    "tokens": lambda args: medir_tokens(args.get("repo", "."), args.get("operacion", "contexto")),
    "adoptar": lambda args: adoptar(args.get("repo", "."), dry_run=bool(args.get("dry_run", True)), force=bool(args.get("force", False))),
    "roadmap_sync": _tool_roadmap_sync,
    # Capacidades consolidadas (ADR-0007 Fase 3)
    "norma_inspeccionar": _cap_inspeccionar,
    "norma_ejecutar": _cap_ejecutar,
    "norma_auditar": _cap_auditar,
    "norma_documentar": _cap_documentar,
    "norma_proyecto": _cap_proyecto,
    "norma_resultados": _cap_resultados,
}


def _ejecutar_tool(name: str, args: dict) -> dict:
    handler = _TOOL_HANDLERS.get(name)
    if handler is not None:
        return handler(args)
    return build_result(
        tipo="error",
        estado="error",
        resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
        incidencias=[
            {
                "identificador": "MCP-001",
                "tipo": "error",
                "severidad": "error",
                "referencia": name,
                "detalle": "herramienta no reconocida",
            }
        ],
        evidencia=name,
    )


def _error_jsonrpc(rid, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}


def _llamar_tool(rid, params) -> dict:
    if not isinstance(params, dict):
        return _error_jsonrpc(rid, -32602, "Invalid params: expected object")
    name = params.get("name")
    if not isinstance(name, str) or not name.strip():
        return _error_jsonrpc(rid, -32602, "Invalid params: 'name' must be a non-empty string")
    args = params.get("arguments")
    if args is None:
        args = {}
    elif not isinstance(args, dict):
        return _error_jsonrpc(rid, -32602, "Invalid params: 'arguments' must be an object")
    try:
        resultado = compactar(_ejecutar_tool(name, args))
        repo_arg = args.get("repo") if isinstance(args.get("repo"), str) else None
        if repo_arg:
            registrar_run(
                repo_arg,
                resultado,
                bytes_salida=len(json.dumps(resultado).encode("utf-8")),
                exit_code=1
                if resultado.get("estado") == "error"
                or resultado.get("resumen", {}).get("fallidos", 0) > 0
                else 0,
            )
    except Exception as exc:  # noqa: BLE001 - el servidor no debe caerse
        sys.stderr.write(f"[norma-mcp] error interno en tool '{name}': {exc}\n")
        resultado = build_result(
            tipo="error",
            estado="error",
            resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
            incidencias=[
                {
                    "identificador": "MCP-002",
                    "tipo": "error",
                    "severidad": "error",
                    "referencia": str(name),
                    "detalle": "error interno al ejecutar la herramienta; consulta stderr",
                }
            ],
            evidencia="mcp",
        )
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "result": {
            "content": [{"type": "text", "text": json.dumps(resultado)}],
            "isError": resultado.get("estado") == "error"
            or resultado.get("resumen", {}).get("fallidos", 0) > 0,
        },
    }


def _handle(request: dict) -> dict:
    method = request.get("method")
    rid = request.get("id")

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        }
    if method == "notifications/initialized":
        return None
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        return _llamar_tool(rid, request.get("params"))
    if method == "ping":
        return {"jsonrpc": "2.0", "id": rid, "result": {}}
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def run_server() -> int:
    for line in sys.stdin:
        linea = line.strip()
        if not linea:
            continue
        if len(linea) > 1_000_000:
            continue
        try:
            mensaje = json.loads(linea)
        except json.JSONDecodeError:
            continue
        if not isinstance(mensaje, dict):
            continue
        if mensaje.get("method") in ("shutdown", "exit"):
            break
        if "id" not in mensaje or "method" not in mensaje:
            continue
        try:
            respuesta = _handle(mensaje)
        except Exception as exc:  # noqa: BLE001 - no derribar el transporte stdio
            sys.stderr.write(f"[norma-mcp] error no controlado en peticion: {exc}\n")
            respuesta = _error_jsonrpc(mensaje.get("id"), -32603, "Internal error")
        if respuesta is not None:
            sys.stdout.write(json.dumps(respuesta) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(run_server())
