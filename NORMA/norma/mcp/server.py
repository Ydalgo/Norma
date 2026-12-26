# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Servidor MCP (stdio) para DevTools/Norma.

Expone las herramientas de verificacion y analisis como herramientas MCP,
permitiendo que agentes como Antigravity y Codex consuman `norma` de forma nativa.
"""

import json
import sys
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
from ..core.output import build_result, compactar
from ..core.runs import registrar_run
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

SERVER_INFO = {"name": APP_SLUG, "version": APP_VERSION}
PROTOCOL_VERSION = "2024-11-05"

TOOLS = [
    {
        "name": "cambios",
        "description": "Analiza los cambios con git y emite el esquema v1.",
        "inputSchema": {
            "type": "object",
            "properties": {"repo": {"type": "string", "default": "."}},
            "required": ["repo"],
        },
    },
    {
        "name": "contexto",
        "description": "Genera contexto resumido del proyecto.",
        "inputSchema": {
            "type": "object",
            "properties": {"repo": {"type": "string", "default": "."}},
            "required": ["repo"],
        },
    },
    {
        "name": "verificar",
        "description": "Verifica los cambios y emite el veredicto (esquema v1).",
        "inputSchema": {
            "type": "object",
            "properties": {"repo": {"type": "string", "default": "."}},
            "required": ["repo"],
        },
    },
    {
        "name": "auditar_documentacion",
        "description": "Audita la integridad documental.",
        "inputSchema": {
            "type": "object",
            "properties": {"repo": {"type": "string", "default": "."}},
            "required": ["repo"],
        },
    },
    {
        "name": "auditar_seguridad",
        "description": "Audita seguridad del repositorio.",
        "inputSchema": {
            "type": "object",
            "properties": {"repo": {"type": "string", "default": "."}},
            "required": ["repo"],
        },
    },
    {
        "name": "auditar_codigo",
        "description": "Audita duplicacion de constantes entre ficheros (fuente unica de verdad).",
        "inputSchema": {
            "type": "object",
            "properties": {"repo": {"type": "string", "default": "."}},
            "required": ["repo"],
        },
    },
    {
        "name": "auditar_arquitectura",
        "description": "Audita modularidad, limites por archivo/funcion, ciclos, duplicacion y trinquete legacy.",
        "inputSchema": {
            "type": "object",
            "properties": {"repo": {"type": "string", "default": "."}},
            "required": ["repo"],
        },
    },
    {
        "name": "diagnostico",
        "description": "Analiza errores y logs.",
        "inputSchema": {
            "type": "object",
            "properties": {"log": {"type": "string", "required": True}, "repo": {"type": "string", "default": "."}},
            "required": ["log"],
        },
    },
    {
        "name": "pruebas",
        "description": "Ejecuta una bateria predefinida.",
        "inputSchema": {
            "type": "object",
            "properties": {"bateria": {"type": "string", "required": True}, "repo": {"type": "string", "default": "."}},
            "required": ["bateria"],
        },
    },
    {
        "name": "generar_documento",
        "description": "Genera un documento desde plantilla.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "tipo": {"type": "string", "required": True},
                "destino": {"type": "string", "default": "docs/"},
                "contexto": {"type": "string", "default": ""},
            },
            "required": ["tipo"],
        },
    },
    {
        "name": "estado",
        "description": "Reporta el estado del repositorio.",
        "inputSchema": {
            "type": "object",
            "properties": {"repo": {"type": "string", "default": "."}},
            "required": ["repo"],
        },
    },
    {
        "name": "preparar_entrega",
        "description": "Ejecuta el gate de entrega (verificar + documentacion + seguridad).",
        "inputSchema": {
            "type": "object",
            "properties": {"repo": {"type": "string", "default": "."}},
            "required": ["repo"],
        },
    },
    {
        "name": "documentar",
        "description": "Genera y audita la documentacion del proyecto.",
        "inputSchema": {
            "type": "object",
            "properties": {"repo": {"type": "string", "default": "."}},
            "required": ["repo"],
        },
    },
    {
        "name": "comparar",
        "description": "Compara cambios entre dos puntos del repositorio.",
        "inputSchema": {
            "type": "object",
            "properties": {"repo": {"type": "string", "default": "."}, "base": {"type": "string", "default": "HEAD"}, "head": {"type": "string", "default": "HEAD"}},
            "required": ["repo"],
        },
    },
    {
        "name": "personalizar",
        "description": "Configura la capa de personalizacion por proyecto.",
        "inputSchema": {
            "type": "object",
            "properties": {"proyecto": {"type": "string", "default": "proyecto"}, "repo": {"type": "string", "default": "."}, "config": {"type": "object", "default": {}}},
            "required": ["proyecto"],
        },
    },
    {
        "name": "licencia",
        "description": "Lista o aplica presets de licencia del proyecto.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "accion": {"type": "string", "enum": ["listar", "aplicar"], "default": "listar"},
                "preset": {"type": "string", "default": "dual-eupl-agpl-only"},
                "repo": {"type": "string", "default": "."},
                "force": {"type": "boolean", "default": False},
            },
            "required": ["accion"],
        },
    },
    {
        "name": "estructura",
        "description": "Aplica la estructura estandar de git y GitHub al repositorio.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "accion": {"type": "string", "enum": ["aplicar"], "default": "aplicar"},
                "repo": {"type": "string", "default": "."},
                "force": {"type": "boolean", "default": False},
            },
            "required": ["accion"],
        },
    },
    {
        "name": "tokens",
        "description": "Mide el ahorro de tokens de una operacion (contexto, cambios, verificacion).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo": {"type": "string", "default": "."},
                "operacion": {"type": "string", "enum": ["contexto", "cambios", "verificacion"], "default": "contexto"},
            },
            "required": ["repo"],
        },
    },
    {
        "name": "adoptar",
        "description": "Normaliza un proyecto ya empezado hacia el estandar NORMA (plan v1, no destructivo salvo --force).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo": {"type": "string", "default": "."},
                "dry_run": {"type": "boolean", "default": True},
                "force": {"type": "boolean", "default": False},
            },
            "required": ["repo"],
        },
    },
    {
        "name": "roadmap_sync",
        "description": "Sincroniza docs/ROADMAP.md y CHANGELOG.md desde la base de datos (o verifica con check_only).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo": {"type": "string", "default": "."},
                "check_only": {"type": "boolean", "default": False},
            },
            "required": ["repo"],
        },
    },
]


def _ejecutar_tool(name: str, args: dict) -> dict:
    if name == "cambios":
        return analyze(args.get("repo", "."))
    if name == "contexto":
        return generar_contexto(args.get("repo", "."))
    if name == "verificar":
        return verificar(args.get("repo", "."))
    if name == "auditar_documentacion":
        return auditar_documentacion(args.get("repo", "."))
    if name == "auditar_seguridad":
        return auditar_seguridad(args.get("repo", "."))
    if name == "auditar_codigo":
        return auditar_codigo(args.get("repo", "."))
    if name == "auditar_arquitectura":
        return auditar_arquitectura(args.get("repo", "."))
    if name == "diagnostico":
        return diagnosticar(args.get("log"))
    if name == "pruebas":
        return ejecutar_bateria(args.get("bateria", "CAMBIOS"), args.get("repo", "."))
    if name == "generar_documento":
        return generar_documento(args.get("tipo", ""), args.get("destino", "docs/"), args.get("contexto", ""))
    if name == "estado":
        return estado(args.get("repo", "."))
    if name == "preparar_entrega":
        return preparar_entrega(args.get("repo", "."))
    if name == "documentar":
        return documentar(args.get("repo", "."))
    if name == "comparar":
        return comparar(args.get("repo", "."), args.get("base", "HEAD"), args.get("head", "HEAD"))
    if name == "personalizar":
        return personalizar(args.get("proyecto", "proyecto"), args.get("repo", "."), args.get("config") or {})
    if name == "licencia":
        if args.get("accion", "listar") == "aplicar":
            return aplicar_licencia(args.get("preset", PRESET_POR_DEFECTO), args.get("repo", "."), force=bool(args.get("force", False)))
        return listar_presets(args.get("repo", "."))
    if name == "estructura":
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
    if name == "tokens":
        return medir_tokens(args.get("repo", "."), args.get("operacion", "contexto"))
    if name == "adoptar":
        return adoptar(args.get("repo", "."), dry_run=bool(args.get("dry_run", True)), force=bool(args.get("force", False)))
    if name == "roadmap_sync":
        repo = args.get("repo", ".")
        if bool(args.get("check_only", False)):
            roadmap_ok, changelog_ok = check_sync(Path(repo))
            return build_result(
                tipo="roadmap_sync",
                estado="ok" if (roadmap_ok and changelog_ok) else "incidencias",
                resumen={
                    "verificados": 2 if (roadmap_ok and changelog_ok) else 1,
                    "superados": 2 if (roadmap_ok and changelog_ok) else 1,
                    "fallidos": 0 if (roadmap_ok and changelog_ok) else 1,
                    "advertencias": 0,
                },
                incidencias=[] if (roadmap_ok and changelog_ok) else [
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
        else:
            r_changed, c_changed = sync_all(Path(repo))
            return build_result(
                tipo="roadmap_sync",
                estado="ok",
                resumen={"verificados": 2, "superados": 2, "fallidos": 0, "advertencias": 0},
                incidencias=[],
                evidencia=f"roadmap_changed={r_changed}, changelog_changed={c_changed}",
            )
    return build_result(tipo="error", estado="error", resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0}, incidencias=[{"identificador": "MCP-001", "tipo": "error", "severidad": "error", "referencia": name, "detalle": "herramienta no reconocida"}], evidencia=name)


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
        name = request.get("params", {}).get("name")
        args = request.get("params", {}).get("arguments") or {}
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
                        "detalle": f"error interno: {exc}",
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
        respuesta = _handle(mensaje)
        if respuesta is not None:
            sys.stdout.write(json.dumps(respuesta) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(run_server())
