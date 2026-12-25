# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Autoactualizacion de NORMA, pilares del ecosistema e integracion en agentes.

Replica el patron del actualizador de `gt`:
- Comprueba o ejecuta `git pull --ff-only` sobre el repositorio de NORMA.
- Detecta y sincroniza de forma no destructiva la regla de uso obligatorio de
  NORMA en los agentes locales detectados (OpenCode, Antigravity, Codex,
  Claude Code, Cursor y DeepSeek Harness). Solo gestiona archivos propios bajo
  `skills/norma`, `plugins/norma` y `rules/norma.mdc`; nunca sobrescribe
  `AGENTS.md`, `CLAUDE.md` ni configuraciones principales del usuario.
- Comprueba, instala o sincroniza pilares hermanos (`gt`, `gtm`) desde GitHub.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Optional

from . import __version__

DIR_TOOLS_DEFECTO = Path(
    os.environ.get("GT_TOOLS_DIR") or (Path.home() / ".local" / "share" / "ydalgo-tools")
)

REPOS_ECOSISTEMA: dict[str, dict[str, str]] = {
    "gt": {
        "ejecutable": "gt",
        "repo_url": os.environ.get("GT_REPO_GT") or "https://github.com/Ydalgo/Guarda-Tokens.git",
        "dir_nombre": "Guarda-Tokens",
    },
    "gtm": {
        "ejecutable": "gtm",
        "repo_url": os.environ.get("GT_REPO_GTM") or "https://github.com/Ydalgo/GitHub-Token-Manager.git",
        "dir_nombre": "GitHub-Token-Manager",
    },
    "norma": {
        "ejecutable": "norma",
        "repo_url": os.environ.get("GT_REPO_NORMA") or "https://github.com/Ydalgo/Norma.git",
        "dir_nombre": "Norma",
    },
}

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


def detectar_raiz_proyecto() -> Path:
    """Devuelve la raiz del paquete/repositorio NORMA."""
    return Path(__file__).resolve().parents[2]


def _run_cmd(
    args: list[str],
    *,
    cwd: Optional[Path] = None,
    timeout_s: int = 60,
) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            args,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=max(1, int(timeout_s)),
        )
        return int(proc.returncode), (proc.stdout or "").strip(), (proc.stderr or "").strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, "", str(exc)


def _es_dir_seguro(ruta: Path) -> bool:
    try:
        return ruta.is_dir()
    except OSError:
        return False


def _es_archivo_seguro(ruta: Path) -> bool:
    try:
        return ruta.is_file()
    except OSError:
        return False


def _estado_git_remoto(repo_dir: Path, *, check_only: bool, git_bin: str = "git") -> dict[str, Any]:
    if not _es_dir_seguro(repo_dir / ".git"):
        return {"ok": True, "skipped": True, "reason": "No es un repositorio Git"}

    if check_only:
        rc_fetch, _, err_fetch = _run_cmd([git_bin, "fetch", "--quiet"], cwd=repo_dir, timeout_s=30)
        rc_cnt, out_cnt, _ = _run_cmd([git_bin, "rev-list", "--count", "HEAD..@{u}"], cwd=repo_dir, timeout_s=15)
        behind = int(out_cnt) if (rc_cnt == 0 and out_cnt.isdigit()) else None
        return {
            "ok": rc_fetch == 0,
            "checked": True,
            "fetch_ok": rc_fetch == 0,
            "behind_commits": behind,
            "update_available": bool(behind and behind > 0),
            "error": err_fetch or None,
        }

    rc_pull, out_pull, err_pull = _run_cmd([git_bin, "pull", "--ff-only"], cwd=repo_dir, timeout_s=60)
    return {
        "ok": rc_pull == 0,
        "pulled": rc_pull == 0,
        "output": out_pull or err_pull,
        "error": err_pull if rc_pull != 0 else None,
    }


def _base_agente(spec: dict[str, Any], home: Optional[Path]) -> Path:
    """Devuelve la primera carpeta base existente del agente, o la primaria."""
    agente = spec["agente"]
    if agente == "opencode" and home is None:
        xdg = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))
        candidatas = [xdg / "opencode", Path.home() / ".opencode", Path.home() / ".config" / "opencode"]
    else:
        raiz = home if home is not None else Path.home()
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


def gestion_pilar(
    nombre: str,
    *,
    tools_dir: Optional[Path] = None,
    check_only: bool = True,
    install_missing: bool = False,
    sync_existing: bool = False,
    git_bin: str = "git",
    python_bin: Optional[str] = None,
) -> dict[str, Any]:
    """Comprueba, instala o actualiza una herramienta pilar (`gt`, `gtm`)."""
    spec = REPOS_ECOSISTEMA.get(nombre)
    if not spec:
        return {"ok": False, "nombre": nombre, "error": f"Herramienta no registrada: {nombre}"}

    base_tools = Path(tools_dir) if tools_dir is not None else DIR_TOOLS_DEFECTO
    destino = base_tools / spec["dir_nombre"]
    ruta_bin = shutil.which(spec["ejecutable"])
    instalada = ruta_bin is not None
    info: dict[str, Any] = {
        "nombre": nombre,
        "ejecutable": spec["ejecutable"],
        "repo_url": spec["repo_url"],
        "instalada": instalada,
        "ruta_bin": ruta_bin,
        "destino": str(destino),
    }

    if not instalada:
        if check_only or not install_missing:
            info.update({"ok": True, "estado": "no_instalada", "accion": "pendiente_instalar"})
            return info

        base_tools.mkdir(parents=True, exist_ok=True)
        if not _es_dir_seguro(destino / ".git"):
            rc_c, out_c, err_c = _run_cmd([git_bin, "clone", spec["repo_url"], str(destino)], timeout_s=180)
            if rc_c != 0:
                info.update({"ok": False, "estado": "error_clone", "error": err_c or out_c})
                return info
        else:
            _estado_git_remoto(destino, check_only=False, git_bin=git_bin)

        py = python_bin or sys.executable
        rc_p, out_p, err_p = _run_cmd([py, "-m", "pip", "install", "-e", str(destino)], timeout_s=180)
        if rc_p != 0:
            info.update({"ok": False, "estado": "error_pip", "error": err_p or out_p})
            return info

        info.update(
            {
                "ok": True,
                "instalada": True,
                "ruta_bin": shutil.which(spec["ejecutable"]),
                "estado": "instalada",
                "accion": "instalada_desde_github",
            }
        )
        return info

    if _es_dir_seguro(destino / ".git") and (check_only or sync_existing):
        git_res = _estado_git_remoto(destino, check_only=check_only, git_bin=git_bin)
        info["git"] = git_res
        info["ok"] = bool(git_res.get("ok", True))
        info["estado"] = "actualizable" if git_res.get("update_available") else "instalada"
        return info

    info.update({"ok": True, "estado": "instalada", "accion": "ninguna"})
    return info


def ejecutar_actualizacion(
    project_root: Optional[Path] = None,
    *,
    check_only: bool = False,
    pull: bool = True,
    update_integrations: bool = True,
    install_missing: bool = False,
    sync_ecosystem: bool = False,
    tools_dir: Optional[Path] = None,
    home: Optional[Path] = None,
    git_bin: str = "git",
    python_bin: Optional[str] = None,
) -> dict[str, Any]:
    """Ejecuta `norma update`: repositorio propio, integraciones y pilares."""
    raiz = Path(project_root) if project_root is not None else detectar_raiz_proyecto()
    git_info: dict[str, Any] = {"skipped": not pull}
    if pull:
        git_info = _estado_git_remoto(raiz, check_only=check_only, git_bin=git_bin)

    integraciones = (
        sincronizar_integraciones(raiz, home=home, check_only=check_only)
        if update_integrations
        else []
    )

    pilares: dict[str, dict[str, Any]] = {}
    for nombre in ("gt", "gtm"):
        pilares[nombre] = gestion_pilar(
            nombre,
            tools_dir=tools_dir,
            check_only=check_only,
            install_missing=install_missing,
            sync_existing=sync_ecosystem,
            git_bin=git_bin,
            python_bin=python_bin,
        )

    faltantes = [n for n, d in pilares.items() if not d.get("instalada")]
    errores_pilares = [n for n, d in pilares.items() if not d.get("ok", True)]
    integraciones_pendientes = [
        i["agente"] for i in integraciones if i.get("detectado") and not i.get("al_dia")
    ]
    errores_integraciones = [i["agente"] for i in integraciones if i.get("accion") == "error"]
    ok_git = bool(git_info.get("ok", True)) if pull and not git_info.get("skipped") else True
    ok = ok_git and not errores_pilares and not errores_integraciones

    return {
        "ok": ok,
        "tool": "norma",
        "version": __version__,
        "modo": "check" if check_only else "apply",
        "project_root": str(raiz),
        "git": git_info,
        "integraciones": integraciones,
        "integraciones_pendientes": integraciones_pendientes,
        "pilares": pilares,
        "pilares_faltantes": faltantes,
    }
