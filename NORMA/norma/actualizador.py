# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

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

# `shutil` se mantiene importado aqui para que las pruebas puedan mockear
# `actualizador.shutil.which` sin acoplarse al modulo de dependencias.

from datetime import datetime, timezone

from . import __version__
from .dependencias import (
    DIR_TOOLS_DEFECTO,
    REPOS_ECOSISTEMA,
    actualizar_config_usuario,
    ahora_utc_iso,
    auto_integraciones_desactivado,
    auto_update_desactivado,
    directorio_datos_usuario,
    es_archivo_seguro as _es_archivo_seguro,
    es_dir_seguro as _es_dir_seguro,
    es_repo_norma,
    guardar_repo_origen,
    home_seguro,
    leer_config_usuario,
    leer_repo_origen,
    norma_home,
    pilares_hermanos,
    repo_url_ecosistema,
    ruta_config_usuario,
    ruta_puntero_repo_origen,
    tools_dir_defecto,
    ttl_auto_update_s,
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


def resolver_raiz_proyecto() -> tuple[Path, str]:
    """Devuelve `(raiz, origen)` priorizando env, puntero de usuario y paquete."""
    repo, origen = leer_repo_origen()
    if repo is not None and origen is not None:
        return repo, origen
    return Path(__file__).resolve().parents[2], "paquete"


def detectar_raiz_proyecto() -> Path:
    """Devuelve la raiz del paquete/repositorio NORMA."""
    raiz, _ = resolver_raiz_proyecto()
    return raiz


def reinstalar_paquete_global(
    repo_dir: Path,
    *,
    python_bin: Optional[str] = None,
) -> dict[str, Any]:
    """Reinstala el paquete NORMA de forma global y no-editable desde `repo_dir`."""
    pkg_dir = Path(repo_dir) / "NORMA"
    if not _es_archivo_seguro(pkg_dir / "pyproject.toml"):
        return {
            "ok": False,
            "skipped": True,
            "reason": f"No se encontro pyproject.toml en {pkg_dir}",
        }
    py = python_bin or sys.executable
    cmd = [py, "-m", "pip", "install", str(pkg_dir), "--no-build-isolation", "--no-deps"]
    rc, out, err = _run_cmd(cmd, timeout_s=180)
    return {
        "ok": rc == 0,
        "installed": rc == 0,
        "editable": False,
        "command": cmd,
        "package_dir": str(pkg_dir),
        "output": out or err,
        "error": err if rc != 0 else None,
    }


def info_instalacion() -> dict[str, Any]:
    """Devuelve el bloque `instalacion` para `norma doctor`."""
    paquete_ruta = Path(__file__).resolve()
    partes = {p.lower() for p in paquete_ruta.parts}
    en_site = "site-packages" in partes or "dist-packages" in partes
    modo = "global_no_editable" if en_site else "editable_o_fuente"
    raiz, origen = resolver_raiz_proyecto()
    return {
        "modo": modo,
        "paquete_ruta": str(paquete_ruta.parent),
        "project_root": str(raiz),
        "project_root_valido": es_repo_norma(raiz),
        "project_root_origen": origen,
        "config_usuario": str(ruta_config_usuario()),
    }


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

    base_tools = Path(tools_dir) if tools_dir is not None else tools_dir_defecto()
    destino = base_tools / spec["dir_nombre"]
    ruta_bin = shutil.which(spec["ejecutable"])
    instalada = ruta_bin is not None
    repo_url = repo_url_ecosistema(nombre)
    info: dict[str, Any] = {
        "nombre": nombre,
        "ejecutable": spec["ejecutable"],
        "repo_url": repo_url,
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
            rc_c, out_c, err_c = _run_cmd([git_bin, "clone", repo_url, str(destino)], timeout_s=180)
            if rc_c != 0:
                info.update({"ok": False, "estado": "error_clone", "error": err_c or out_c})
                return info
        else:
            _estado_git_remoto(destino, check_only=False, git_bin=git_bin)

        py = python_bin or sys.executable
        rc_p, out_p, err_p = _run_cmd(
            [py, "-m", "pip", "install", str(destino), "--no-build-isolation", "--no-deps"],
            timeout_s=180,
        )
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


def ejecutar_setup(
    project_root: Optional[Path] = None,
    *,
    install: bool = True,
    update_integrations: bool = True,
    home: Optional[Path] = None,
    python_bin: Optional[str] = None,
) -> dict[str, Any]:
    """Ejecuta `norma setup`: guarda `project_root`, instala wheel global e integra agentes."""
    if project_root is not None:
        raiz = Path(project_root).expanduser().resolve()
        raiz_origen = "argumento"
    else:
        raiz, raiz_origen = resolver_raiz_proyecto()

    puntero_guardado: Optional[str] = None
    if es_repo_norma(raiz):
        ruta_ptr = guardar_repo_origen(raiz)
        if ruta_ptr is not None:
            puntero_guardado = str(ruta_ptr)

    instalacion_info: dict[str, Any] = {"skipped": not install}
    if install:
        instalacion_info = reinstalar_paquete_global(raiz, python_bin=python_bin)

    integraciones = (
        sincronizar_integraciones(raiz, home=home, check_only=False)
        if update_integrations
        else []
    )
    errores_integraciones = [i["agente"] for i in integraciones if i.get("accion") == "error"]
    ok_install = bool(instalacion_info.get("ok", True)) if install else True
    ok = ok_install and not errores_integraciones

    return {
        "ok": ok,
        "tool": "norma",
        "version": __version__,
        "project_root": str(raiz),
        "project_root_origen": raiz_origen,
        "config_usuario": str(ruta_config_usuario()),
        "puntero_guardado": puntero_guardado,
        "instalacion": instalacion_info,
        "integraciones": integraciones,
    }


def _parsear_iso_utc(texto: str) -> Optional[datetime]:
    if not texto:
        return None
    try:
        dt = datetime.fromisoformat(texto.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def ejecutar_auto_update_ttl(
    project_root: Optional[Path] = None,
    *,
    git_bin: str = "git",
    python_bin: Optional[str] = None,
    ahora: Optional[datetime] = None,
) -> dict[str, Any]:
    """Comprueba remoto como maximo 1 vez por TTL (24 h por defecto).

    Sella `ultimo_auto_update` antes de ir a la red y falla en silencio en
    entornos offline o restringidos.
    """
    if auto_update_desactivado():
        return {"ok": True, "accion": "desactivado", "motivo": "NORMA_NO_AUTO_UPDATE"}

    cfg = leer_config_usuario()
    ahora_dt = (ahora or datetime.now(timezone.utc)).astimezone(timezone.utc)
    ttl = ttl_auto_update_s()
    ultimo_dt = _parsear_iso_utc(str(cfg.get("ultimo_auto_update") or ""))
    if ultimo_dt is not None and (ahora_dt - ultimo_dt).total_seconds() < ttl:
        return {
            "ok": True,
            "accion": "omitido_ttl",
            "ttl_s": ttl,
            "ultimo_auto_update": str(cfg.get("ultimo_auto_update")),
        }

    # Sella timestamp ANTES de ir a la red (evita reintentos repetidos en offline).
    marca = ahora_dt.isoformat() if ahora is not None else ahora_utc_iso()
    actualizar_config_usuario(ultimo_auto_update=marca)

    raiz = Path(project_root) if project_root is not None else resolver_raiz_proyecto()[0]
    if not _es_dir_seguro(raiz / ".git") or not es_repo_norma(raiz):
        return {"ok": True, "accion": "omitido_sin_repo", "ultimo_auto_update": marca}

    try:
        estado = _estado_git_remoto(raiz, check_only=True, git_bin=git_bin)
        if not estado.get("ok"):
            return {
                "ok": True,
                "accion": "error_silencioso",
                "ultimo_auto_update": marca,
                "error": estado.get("error"),
            }
        if not estado.get("update_available"):
            return {
                "ok": True,
                "accion": "sin_cambios",
                "ultimo_auto_update": marca,
            }
        pull_res = _estado_git_remoto(raiz, check_only=False, git_bin=git_bin)
        if not pull_res.get("ok"):
            return {
                "ok": True,
                "accion": "error_silencioso",
                "ultimo_auto_update": marca,
                "error": pull_res.get("error"),
            }
        reinst_res = reinstalar_paquete_global(raiz, python_bin=python_bin)
        return {
            "ok": bool(reinst_res.get("ok", True)),
            "accion": "actualizado" if reinst_res.get("ok") else "error_silencioso",
            "ultimo_auto_update": marca,
            "reinstalacion": reinst_res,
        }
    except Exception as exc:
        return {
            "ok": True,
            "accion": "error_silencioso",
            "ultimo_auto_update": marca,
            "error": str(exc),
        }


def auto_sincronizar_integraciones_si_procede(
    project_root: Optional[Path] = None,
    *,
    home: Optional[Path] = None,
) -> dict[str, Any]:
    """Auto-sync local, sin red e idempotente; se omite si no hay plantillas."""
    if auto_integraciones_desactivado():
        return {"ok": True, "accion": "desactivado", "integraciones": []}
    plantillas_pkg = Path(__file__).resolve().parent / "plantillas" / "integraciones"
    plantillas_repo = (
        Path(project_root) / "recursos" / "integraciones" if project_root is not None else None
    )
    hay_plantillas = _es_dir_seguro(plantillas_pkg) or (
        plantillas_repo is not None and _es_dir_seguro(plantillas_repo)
    )
    if not hay_plantillas:
        return {"ok": True, "accion": "omitido_sin_plantillas", "integraciones": []}
    integraciones = sincronizar_integraciones(project_root=project_root, home=home, check_only=False)
    return {"ok": True, "accion": "sincronizado", "integraciones": integraciones}


def ejecutar_actualizacion(
    project_root: Optional[Path] = None,
    *,
    check_only: bool = False,
    pull: bool = True,
    reinstall: bool = True,
    update_integrations: bool = True,
    install_missing: bool = False,
    sync_ecosystem: bool = False,
    save_root: bool = False,
    tools_dir: Optional[Path] = None,
    home: Optional[Path] = None,
    git_bin: str = "git",
    python_bin: Optional[str] = None,
) -> dict[str, Any]:
    """Ejecuta `norma update`: repositorio propio, reinstalacion, integraciones y pilares."""
    if project_root is not None:
        raiz = Path(project_root)
        raiz_origen = "argumento"
    else:
        raiz, raiz_origen = resolver_raiz_proyecto()

    puntero_guardado: Optional[str] = None
    if save_root and es_repo_norma(raiz):
        ruta_ptr = guardar_repo_origen(raiz)
        if ruta_ptr is not None:
            puntero_guardado = str(ruta_ptr)

    git_info: dict[str, Any] = {"skipped": not pull}
    if pull:
        git_info = _estado_git_remoto(raiz, check_only=check_only, git_bin=git_bin)

    reinstalacion_info: dict[str, Any] = {"skipped": True}
    if (
        reinstall
        and not check_only
        and pull
        and git_info.get("ok", True)
        and not git_info.get("skipped")
        and es_repo_norma(raiz)
    ):
        reinstalacion_info = reinstalar_paquete_global(raiz, python_bin=python_bin)

    integraciones = (
        sincronizar_integraciones(raiz, home=home, check_only=check_only)
        if update_integrations
        else []
    )

    pilares: dict[str, dict[str, Any]] = {}
    for nombre in pilares_hermanos():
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
    ok_reinstall = (
        bool(reinstalacion_info.get("ok", True))
        if not reinstalacion_info.get("skipped")
        else True
    )
    ok = ok_git and ok_reinstall and not errores_pilares and not errores_integraciones

    return {
        "ok": ok,
        "tool": "norma",
        "version": __version__,
        "modo": "check" if check_only else "apply",
        "project_root": str(raiz),
        "project_root_origen": raiz_origen,
        "puntero_guardado": puntero_guardado,
        "git": git_info,
        "reinstalacion": reinstalacion_info,
        "integraciones": integraciones,
        "integraciones_pendientes": integraciones_pendientes,
        "pilares": pilares,
        "pilares_faltantes": faltantes,
    }


def desinstalar_integraciones(
    *,
    home: Optional[Path] = None,
    check_only: bool = False,
) -> list[dict[str, Any]]:
    """Elimina solo los archivos/directorios propios de NORMA en cada agente."""
    salida: list[dict[str, Any]] = []
    for spec in _AGENTES:
        base = _base_agente(spec, home)
        destino = _destino_instalacion(spec, base)
        rutas_a_borrar: list[Path] = []
        if _es_dir_seguro(destino):
            rutas_a_borrar.append(destino)
        if spec["formato"] == "cursor-skill-mdc":
            regla_cursor = base / "rules" / "norma.mdc"
            if _es_archivo_seguro(regla_cursor):
                rutas_a_borrar.append(regla_cursor)

        if not rutas_a_borrar:
            salida.append(
                {
                    "agente": spec["agente"],
                    "formato": spec["formato"],
                    "destino": str(destino),
                    "accion": "sin_cambios",
                    "eliminados": [],
                }
            )
            continue

        if check_only:
            salida.append(
                {
                    "agente": spec["agente"],
                    "formato": spec["formato"],
                    "destino": str(destino),
                    "accion": "pendiente",
                    "eliminados": [str(r) for r in rutas_a_borrar],
                }
            )
            continue

        eliminados: list[str] = []
        errores: list[str] = []
        for ruta in rutas_a_borrar:
            try:
                if ruta.is_dir():
                    shutil.rmtree(ruta)
                else:
                    ruta.unlink()
                eliminados.append(str(ruta))
            except OSError as exc:
                errores.append(f"{ruta}: {exc}")

        item: dict[str, Any] = {
            "agente": spec["agente"],
            "formato": spec["formato"],
            "destino": str(destino),
            "accion": "error" if errores else "eliminado",
            "eliminados": eliminados,
        }
        if errores:
            item["error"] = "; ".join(errores)
        salida.append(item)
    return salida


def ejecutar_desinstalacion(
    *,
    check_only: bool = False,
    dry_run: bool = False,
    remove_integrations: bool = True,
    remove_package: bool = True,
    keep_package: bool = False,
    purge: bool = False,
    home: Optional[Path] = None,
    python_bin: Optional[str] = None,
) -> dict[str, Any]:
    """Ejecuta `norma uninstall`, preservando datos salvo `--purge`."""
    simulacion = bool(check_only or dry_run)
    quitar_paquete = bool(remove_package and not keep_package)

    integraciones = (
        desinstalar_integraciones(home=home, check_only=simulacion)
        if remove_integrations
        else []
    )
    errores_integraciones = [i["agente"] for i in integraciones if i.get("accion") == "error"]

    cfg_usuario = ruta_config_usuario()
    puntero = ruta_puntero_repo_origen()
    puntero_info: dict[str, Any] = {
        "ruta": str(cfg_usuario),
        "puntero_heredado": str(puntero),
        "accion": "sin_cambios",
    }
    archivos_cfg = [p for p in (cfg_usuario, puntero) if _es_archivo_seguro(p)]
    if archivos_cfg:
        if simulacion:
            puntero_info["accion"] = "pendiente"
        else:
            errores_cfg: list[str] = []
            for arch in archivos_cfg:
                try:
                    arch.unlink()
                except OSError as exc:
                    errores_cfg.append(f"{arch}: {exc}")
            if errores_cfg:
                puntero_info["accion"] = "error"
                puntero_info["error"] = "; ".join(errores_cfg)
            else:
                puntero_info["accion"] = "eliminado"

    datos_dir = directorio_datos_usuario()
    datos_legacy = norma_home()
    datos_info: dict[str, Any] = {
        "ruta": str(datos_dir),
        "purge": purge,
        "accion": "preservado",
    }
    carpetas_datos = []
    for c in (datos_dir, datos_legacy):
        if _es_dir_seguro(c) and c not in carpetas_datos:
            carpetas_datos.append(c)
    if purge and carpetas_datos:
        if simulacion:
            datos_info["accion"] = "pendiente"
        else:
            errores_datos: list[str] = []
            for c in carpetas_datos:
                try:
                    shutil.rmtree(c)
                except OSError as exc:
                    errores_datos.append(f"{c}: {exc}")
            if errores_datos:
                datos_info["accion"] = "error"
                datos_info["error"] = "; ".join(errores_datos)
            else:
                datos_info["accion"] = "eliminado"

    paquete_info: dict[str, Any] = {"skipped": not quitar_paquete}
    if quitar_paquete:
        if simulacion:
            paquete_info = {"ok": True, "skipped": False, "accion": "pendiente"}
        else:
            py = python_bin or sys.executable
            rc, out, err = _run_cmd([py, "-m", "pip", "uninstall", "-y", "norma"], timeout_s=120)
            paquete_info = {
                "ok": rc == 0,
                "skipped": False,
                "accion": "eliminado" if rc == 0 else "error",
                "output": out or err,
                "error": err if rc != 0 else None,
            }

    ok = (
        not errores_integraciones
        and puntero_info.get("accion") != "error"
        and datos_info.get("accion") != "error"
        and bool(paquete_info.get("ok", True))
    )
    return {
        "ok": ok,
        "tool": "norma",
        "version": __version__,
        "modo": "check" if simulacion else "apply",
        "dry_run": simulacion,
        "integraciones": integraciones,
        "puntero": puntero_info,
        "datos": datos_info,
        "paquete": paquete_info,
    }
