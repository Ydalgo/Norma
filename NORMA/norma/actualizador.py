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

import shutil  # noqa: F401 - mockeado por pruebas como actualizador.shutil.which
import subprocess
import sys
from pathlib import Path
from typing import Any, Optional

# `shutil` se mantiene importado aqui para que las pruebas puedan mockear
# `actualizador.shutil.which` sin acoplarse al modulo de dependencias.

from datetime import datetime, timezone

from . import __version__
from .dependencias import (
    DIR_TOOLS_DEFECTO,  # noqa: F401 - reexportado (fuente unica de verdad)
    REPOS_ECOSISTEMA,
    actualizar_config_usuario,
    ahora_utc_iso,
    auto_integraciones_desactivado,
    auto_update_desactivado,
    es_archivo_seguro as _es_archivo_seguro,
    es_dir_seguro as _es_dir_seguro,
    es_repo_norma,
    guardar_repo_origen,
    leer_config_usuario,
    leer_repo_origen,
    pilares_hermanos,
    repo_url_ecosistema,
    ruta_config_usuario,
    tools_dir_defecto,
    ttl_auto_update_s,
)

from .actualizador_integraciones import (
    _AGENTES,
    _base_agente,
    _destino_instalacion,
    detectar_integraciones_locales,  # noqa: F401 - reexportado
    sincronizar_integraciones,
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
    from .actualizador_desinstalar import desinstalar_integraciones_impl
    return desinstalar_integraciones_impl(
        _AGENTES,
        _base_agente,
        _destino_instalacion,
        home=home,
        check_only=check_only,
    )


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
    from .actualizador_desinstalar import ejecutar_desinstalacion_impl
    return ejecutar_desinstalacion_impl(
        desinstalar_integraciones,
        _run_cmd,
        check_only=check_only,
        dry_run=dry_run,
        remove_integrations=remove_integrations,
        remove_package=remove_package,
        keep_package=keep_package,
        purge=purge,
        home=home,
        python_bin=python_bin,
    )
