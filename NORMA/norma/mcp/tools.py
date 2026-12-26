# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Esquemas declarativos de las herramientas MCP de NORMA."""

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
