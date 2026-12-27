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
        },
    },
    {
        "name": "contexto",
        "description": "Genera contexto resumido del proyecto.",
        "inputSchema": {
            "type": "object",
            "properties": {"repo": {"type": "string", "default": "."}},
        },
    },
    {
        "name": "verificar",
        "description": "Verifica los cambios y emite el veredicto (esquema v1).",
        "inputSchema": {
            "type": "object",
            "properties": {"repo": {"type": "string", "default": "."}},
        },
    },
    {
        "name": "auditar_documentacion",
        "description": "Audita la integridad documental.",
        "inputSchema": {
            "type": "object",
            "properties": {"repo": {"type": "string", "default": "."}},
        },
    },
    {
        "name": "auditar_seguridad",
        "description": "Audita seguridad del repositorio.",
        "inputSchema": {
            "type": "object",
            "properties": {"repo": {"type": "string", "default": "."}},
        },
    },
    {
        "name": "auditar_codigo",
        "description": "Audita duplicacion de constantes entre ficheros (fuente unica de verdad).",
        "inputSchema": {
            "type": "object",
            "properties": {"repo": {"type": "string", "default": "."}},
        },
    },
    {
        "name": "auditar_arquitectura",
        "description": "Audita modularidad, limites por archivo/funcion, ciclos, duplicacion y trinquete legacy.",
        "inputSchema": {
            "type": "object",
            "properties": {"repo": {"type": "string", "default": "."}},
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
        },
    },
    {
        "name": "preparar_entrega",
        "description": "Ejecuta el gate de entrega (verificar + documentacion + seguridad).",
        "inputSchema": {
            "type": "object",
            "properties": {"repo": {"type": "string", "default": "."}},
        },
    },
    {
        "name": "documentar",
        "description": "Genera y audita la documentacion del proyecto.",
        "inputSchema": {
            "type": "object",
            "properties": {"repo": {"type": "string", "default": "."}},
        },
    },
    {
        "name": "comparar",
        "description": "Compara cambios entre dos puntos del repositorio.",
        "inputSchema": {
            "type": "object",
            "properties": {"repo": {"type": "string", "default": "."}, "base": {"type": "string", "default": "HEAD"}, "head": {"type": "string", "default": "HEAD"}},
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
        },
    },
    # Capacidades consolidadas (ADR-0007 Fase 3)
    {
        "name": "norma_inspeccionar",
        "description": "Inspecciona el repo: contexto, cambios, estado, preflight, comparar, doctor o normativa.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "accion": {
                    "type": "string",
                    "enum": ["contexto", "cambios", "estado", "preflight", "comparar", "doctor", "normativa"],
                    "default": "preflight",
                },
                "repo": {"type": "string", "default": "."},
                "tarea": {"type": "string", "default": ""},
                "archivos": {"type": "array", "items": {"type": "string"}},
                "base": {"type": "string", "default": "HEAD"},
                "head": {"type": "string", "default": "HEAD"},
                "detalle": {"type": "string", "enum": ["minimo", "resumen", "completo"], "default": "resumen"},
            },
        },
    },
    {
        "name": "norma_ejecutar",
        "description": "Ejecuta un flujo determinista DAG (rapido, cambios, entrega, publicacion).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "flujo": {
                    "type": "string",
                    "enum": ["rapido", "cambios", "entrega", "publicacion"],
                    "default": "cambios",
                },
                "repo": {"type": "string", "default": "."},
                "detalle": {"type": "string", "enum": ["minimo", "resumen", "completo"], "default": "minimo"},
            },
        },
    },
    {
        "name": "norma_auditar",
        "description": "Ejecuta auditoría de documentacion, seguridad, codigo o arquitectura (incluye ARQ-012).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "area": {
                    "type": "string",
                    "enum": ["documentacion", "seguridad", "codigo", "arquitectura"],
                    "default": "arquitectura",
                },
                "repo": {"type": "string", "default": "."},
                "detalle": {"type": "string", "enum": ["minimo", "resumen", "completo"], "default": "resumen"},
            },
        },
    },
    {
        "name": "norma_documentar",
        "description": "Gestiona documentación e integridad: documentar, generar_documento, doc_tecnico, roadmap_sync o sello_verificar.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "accion": {
                    "type": "string",
                    "enum": ["documentar", "generar_documento", "doc_tecnico", "roadmap_sync", "sello_verificar"],
                    "default": "doc_tecnico",
                },
                "repo": {"type": "string", "default": "."},
                "tipo": {"type": "string", "default": ""},
                "destino": {"type": "string", "default": "docs/"},
                "contexto": {"type": "string", "default": ""},
                "check_only": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "norma_proyecto",
        "description": "Configura o adopta un proyecto: adoptar, estructura, licencia o personalizar.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "accion": {
                    "type": "string",
                    "enum": ["adoptar", "estructura", "licencia", "personalizar"],
                    "default": "adoptar",
                },
                "repo": {"type": "string", "default": "."},
                "dry_run": {"type": "boolean", "default": True},
                "force": {"type": "boolean", "default": False},
                "preset": {"type": "string", "default": "dual-eupl-agpl-only"},
                "proyecto": {"type": "string", "default": "proyecto"},
                "config": {"type": "object", "default": {}},
            },
        },
    },
    {
        "name": "norma_resultados",
        "description": "Consulta runs almacenados, beneficios o métricas de tokens bajo demanda.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "accion": {
                    "type": "string",
                    "enum": ["listar", "consultar", "tokens", "beneficios", "verificar_cadena"],
                    "default": "listar",
                },
                "repo": {"type": "string", "default": "."},
                "run_id": {"type": "string", "default": ""},
                "incidencia": {"type": "string", "default": ""},
                "limit": {"type": "integer", "default": 20},
                "operacion": {"type": "string", "enum": ["contexto", "cambios", "verificacion"], "default": "contexto"},
            },
        },
    },
]

CAPACIDADES_COMPACTAS: tuple[str, ...] = (
    "norma_inspeccionar",
    "norma_ejecutar",
    "norma_auditar",
    "norma_documentar",
    "norma_proyecto",
    "norma_resultados",
)


def seleccionar_tools_mcp(perfil: str | None = None) -> list[dict]:
    """Devuelve 6 capacidades en perfil 'compacto' o las 26 herramientas en 'completo'."""
    import os

    efectivo = (perfil or os.environ.get("NORMA_MCP_PERFIL") or "completo").strip().lower()
    if efectivo == "compacto":
        return [t for t in TOOLS if t.get("name") in CAPACIDADES_COMPACTAS]
    return TOOLS
