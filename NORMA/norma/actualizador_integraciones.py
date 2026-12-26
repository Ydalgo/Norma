# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Detección y sincronización no destructiva de integraciones en agentes."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Optional

from . import __version__
from .dependencias import (
    es_archivo_seguro as _es_archivo_seguro,
    es_dir_seguro as _es_dir_seguro,
    home_seguro,
)


# Agentes con integracion gestionada. Las rutas relativas se resuelven contra
# el home del usuario; solo se escriben si la carpeta base del agente existe.
_AGENTES: tuple[dict[str, Any], ...] = (
    {
        "agente": "antigravity",
        "formato": "antigravity-plugin",
        "base_rels": (".gemini",),
        "plantilla_rel": "plantillas/integraciones/antigravity/norma.md",
        "plantilla_alt": "recursos/integraciones/antigravity/AGENTS_RULE.md",
    },
    {
        "agente": "opencode",
        "formato": "skill-md",
        "base_rels": ("opencode", ".opencode", ".config/opencode"),
        "plantilla_rel": "plantillas/integraciones/opencode/norma.md",
        "plantilla_alt": "recursos/integraciones/opencode/AGENTS.md",
    },
    {
        "agente": "codex",
        "formato": "skill-md",
        "base_rels": (".codex",),
        "plantilla_rel": "plantillas/integraciones/codex/norma.md",
        "plantilla_alt": "recursos/integraciones/codex/AGENTS.md",
    },
    {
        "agente": "claude_code",
        "formato": "skill-md",
        "base_rels": (".claude",),
        "plantilla_rel": "plantillas/integraciones/claude_code/norma.md",
        "plantilla_alt": "recursos/integraciones/claude_code/CLAUDE.md",
    },
    {
        "agente": "cursor",
        "formato": "cursor-skill-mdc",
        "base_rels": (".cursor",),
        "plantilla_rel": "plantillas/integraciones/cursor/norma.mdc",
        "plantilla_alt": "recursos/integraciones/cursor/norma.mdc",
    },
    {
        "agente": "deepseek_harness",
        "formato": "skill-md",
        "base_rels": (".dsh",),
        "plantilla_rel": "plantillas/integraciones/deepseek_harness/norma.md",
        "plantilla_alt": "recursos/integraciones/deepseek_harness/AGENTS.md",
    },
)


def _base_agente(spec: dict[str, Any], home: Optional[Path]) -> Path:
    """Devuelve la primera carpeta base existente del agente, o la primaria."""
    agente = spec["agente"]
    if agente == "opencode" and home is None:
        home_usuario = home_seguro()
        xdg = Path(os.environ.get("XDG_CONFIG_HOME", str(home_usuario / ".config")))
        candidatas = [xdg / "opencode", home_usuario / ".opencode", home_usuario / ".config" / "opencode"]
    else:
        raiz = home if home is not None else home_seguro()
        candidatas = [raiz / rel for rel in spec["base_rels"]]
        if agente == "opencode":
            # En pruebas con home aislado la ruta .config/opencode es la habitual.
            candidatas = [raiz / ".config" / "opencode", raiz / ".opencode"]
    for candidata in candidatas:
        if _es_dir_seguro(candidata):
            return candidata
    return candidatas[0]


def _resolver_plantilla(spec: dict[str, Any], project_root: Optional[Path] = None) -> Path:
    """Localiza la plantilla empaquetada o la del proyecto si existe."""
    raiz_paquete = Path(__file__).resolve().parent
    candidatas: list[Path] = []
    if project_root is not None:
        candidatas.append(Path(project_root) / spec["plantilla_alt"])
        candidatas.append(Path(project_root) / spec["plantilla_rel"])
    candidatas.append(raiz_paquete / spec["plantilla_rel"])
    for candidata in candidatas:
        if _es_archivo_seguro(candidata):
            return candidata
    return candidatas[-1]


def _render_plantilla(texto: str) -> str:
    return texto.replace("{{VERSION}}", __version__)


def _destino_instalacion(spec: dict[str, Any], base: Path) -> Path:
    if spec["formato"] == "antigravity-plugin":
        return base / "config" / "plugins" / "norma"
    return base / "skills" / "norma"


def _archivos_gestionados(spec: dict[str, Any], base: Path, contenido_regla: str) -> list[dict[str, Any]]:
    """Lista los archivos propios de NORMA para el agente con su contenido esperado."""
    instalacion = _destino_instalacion(spec, base)
    archivos: list[dict[str, Any]] = []
    if spec["formato"] == "antigravity-plugin":
        plugin_meta = {
            "name": "norma",
            "version": __version__,
            "description": "Uso obligatorio de NORMA en cualquier proyecto.",
        }
        archivos.append(
            {
                "tipo": "plugin",
                "ruta": str(instalacion / "plugin.json"),
                "contenido": json.dumps(plugin_meta, ensure_ascii=False, indent=2) + "\n",
            }
        )
        archivos.append(
            {
                "tipo": "skill",
                "ruta": str(instalacion / "skills" / "norma" / "SKILL.md"),
                "contenido": contenido_regla,
            }
        )
        archivos.append(
            {
                "tipo": "regla",
                "ruta": str(instalacion / "rules" / "AGENTS.md"),
                "contenido": contenido_regla,
            }
        )
    else:
        archivos.append(
            {
                "tipo": "skill",
                "ruta": str(instalacion / "SKILL.md"),
                "contenido": contenido_regla,
            }
        )
        if spec["formato"] == "cursor-skill-mdc":
            archivos.append(
                {
                    "tipo": "regla",
                    "ruta": str(base / "rules" / "norma.mdc"),
                    "contenido": contenido_regla,
                }
            )
    return archivos


def _archivo_al_dia(ruta: Path, contenido: str) -> bool:
    try:
        return ruta.read_text(encoding="utf-8", errors="replace") == contenido
    except OSError:
        return False


def _detectar_agente(
    spec: dict[str, Any],
    project_root: Optional[Path],
    home: Optional[Path],
) -> dict[str, Any]:
    base = _base_agente(spec, home)
    detectado = _es_dir_seguro(base)
    plantilla = _resolver_plantilla(spec, project_root)
    plantilla_ok = _es_archivo_seguro(plantilla)
    instalacion = _destino_instalacion(spec, base)
    archivos: list[dict[str, Any]] = []
    if plantilla_ok:
        contenido = _render_plantilla(plantilla.read_text(encoding="utf-8", errors="replace"))
        for item in _archivos_gestionados(spec, base, contenido):
            ruta = Path(item["ruta"])
            existe = _es_archivo_seguro(ruta)
            archivos.append(
                {
                    "tipo": item["tipo"],
                    "ruta": str(ruta),
                    "existe": existe,
                    "al_dia": existe and _archivo_al_dia(ruta, item["contenido"]),
                    "_contenido": item["contenido"],
                }
            )
    instalado = bool(archivos) and all(a["existe"] for a in archivos)
    al_dia = bool(archivos) and all(a["al_dia"] for a in archivos)
    return {
        "agente": spec["agente"],
        "formato": spec["formato"],
        "base": str(base),
        "detectado": detectado,
        "instalado": instalado,
        "al_dia": al_dia,
        "destino": str(instalacion),
        "plantilla": str(plantilla),
        "plantilla_existe": plantilla_ok,
        "obligatorio": True,
        "archivos": [
            {k: v for k, v in a.items() if k != "_contenido"} for a in archivos
        ],
        "_archivos_esperados": archivos,
    }


def detectar_integraciones_locales(
    project_root: Optional[Path] = None,
    *,
    home: Optional[Path] = None,
) -> list[dict[str, Any]]:
    """Lista agentes locales detectados y si la regla obligatoria de NORMA esta al dia."""
    salida: list[dict[str, Any]] = []
    for spec in _AGENTES:
        item = _detectar_agente(spec, project_root, home)
        item.pop("_archivos_esperados", None)
        salida.append(item)
    return salida


def _archivos_publicos(archivos: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{k: v for k, v in a.items() if k != "_contenido"} for a in archivos]


def _sincronizar_item(
    item: dict[str, Any],
    *,
    check_only: bool,
) -> dict[str, Any]:
    archivos = item.pop("_archivos_esperados", [])
    base = {k: v for k, v in item.items() if k != "archivos"}
    base["archivos"] = _archivos_publicos(archivos)
    if not item["detectado"]:
        base["accion"] = "omitido"
        return base
    if not item["plantilla_existe"]:
        base["accion"] = "error"
        base["error"] = "plantilla de integracion no encontrada"
        return base
    if item["al_dia"]:
        base["accion"] = "sin_cambios"
        return base
    if check_only:
        base["accion"] = "pendiente"
        return base

    errores: list[str] = []
    escritos: list[str] = []
    for archivo in archivos:
        ruta = Path(archivo["ruta"])
        contenido = archivo["_contenido"]
        if archivo["al_dia"]:
            continue
        try:
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_text(contenido, encoding="utf-8")
            archivo["existe"] = True
            archivo["al_dia"] = True
            escritos.append(str(ruta))
        except OSError as exc:
            errores.append(f"{ruta}: {exc}")
    base["archivos"] = _archivos_publicos(archivos)
    if errores:
        base["accion"] = "error"
        base["error"] = "; ".join(errores)
        return base
    base["instalado"] = all(a["existe"] for a in archivos)
    base["al_dia"] = all(a["al_dia"] for a in archivos)
    base["accion"] = "actualizado" if escritos else "sin_cambios"
    base["escritos"] = escritos
    return base


def sincronizar_integraciones(
    project_root: Optional[Path] = None,
    *,
    home: Optional[Path] = None,
    check_only: bool = False,
) -> list[dict[str, Any]]:
    """Instala o actualiza la regla obligatoria de NORMA en cada agente detectado."""
    salida: list[dict[str, Any]] = []
    for spec in _AGENTES:
        item = _detectar_agente(spec, project_root, home)
        salida.append(_sincronizar_item(item, check_only=check_only))
    return salida
