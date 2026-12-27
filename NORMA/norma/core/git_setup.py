# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Detección, instalación y configuración no destructiva de Git durante `norma setup`."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable

_RUTAS_GIT_WINDOWS = (
    r"C:\Program Files\Git\cmd\git.exe",
    r"C:\Program Files (x86)\Git\cmd\git.exe",
)


def _buscar_binario_git(which_fn: Callable[[str], str | None] = shutil.which) -> str | None:
    encontrado = which_fn("git")
    if encontrado:
        return encontrado
    if os.name == "nt":
        local = os.environ.get("LOCALAPPDATA") or ""
        candidatas = list(_RUTAS_GIT_WINDOWS)
        if local:
            candidatas.extend([
                str(Path(local) / "Programs" / "Git" / "cmd" / "git.exe"),
                str(Path(local) / "Programs" / "MinGit" / "cmd" / "git.exe"),
            ])
        for ruta in candidatas:
            if Path(ruta).is_file():
                return ruta
    return None


def _leer_git_config(git_bin: str, clave: str) -> str:
    try:
        proc = subprocess.run(
            [git_bin, "config", "--global", "--get", clave],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10, shell=False,
        )
        return proc.stdout.strip() if proc.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def detectar_git(which_fn: Callable[[str], str | None] = shutil.which) -> dict[str, Any]:
    """Informa disponibilidad, ruta, versión y configuración básica global de Git."""
    binario = _buscar_binario_git(which_fn)
    if not binario:
        return {
            "disponible": False, "ruta": None, "version": None,
            "user_name": "", "user_email": "", "default_branch": "",
        }
    version = None
    try:
        proc = subprocess.run(
            [binario, "--version"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10, shell=False,
        )
        if proc.returncode == 0:
            version = proc.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return {
        "disponible": True,
        "ruta": binario,
        "version": version,
        "user_name": _leer_git_config(binario, "user.name"),
        "user_email": _leer_git_config(binario, "user.email"),
        "default_branch": _leer_git_config(binario, "init.defaultBranch"),
    }


def plan_instalacion_git(
    plataforma: str | None = None,
    which_fn: Callable[[str], str | None] = shutil.which,
) -> list[str] | None:
    """Devuelve el comando nativo sin shell para instalar Git, o `None` si no hay gestor."""
    so = (plataforma or platform.system()).lower()
    if so == "windows":
        if which_fn("winget"):
            return [
                "winget", "install", "--id", "Git.Git", "-e", "--source", "winget",
                "--accept-package-agreements", "--accept-source-agreements", "--silent",
            ]
        if which_fn("choco"):
            return ["choco", "install", "git", "-y"]
        if which_fn("scoop"):
            return ["scoop", "install", "git"]
        return None
    if so == "darwin":
        return ["brew", "install", "git"] if which_fn("brew") else None

    prefijo = ["sudo"] if (hasattr(os, "geteuid") and os.geteuid() != 0 and which_fn("sudo")) else []
    for gestor, args in (
        ("apt-get", ["apt-get", "install", "-y", "git"]),
        ("dnf", ["dnf", "install", "-y", "git"]),
        ("yum", ["yum", "install", "-y", "git"]),
        ("pacman", ["pacman", "-S", "--noconfirm", "git"]),
        ("zypper", ["zypper", "install", "-y", "git"]),
        ("apk", ["apk", "add", "--no-cache", "git"]),
    ):
        if which_fn(gestor):
            return prefijo + args
    return None


def _configurar_git_basico(git_bin: str, estado: dict[str, Any], *, dry_run: bool) -> list[str]:
    """Aplica solo ajustes no destructivos (`init.defaultBranch=main`) sin falsificar identidad."""
    cambios: list[str] = []
    if not estado.get("default_branch"):
        if not dry_run:
            subprocess.run(
                [git_bin, "config", "--global", "init.defaultBranch", "main"],
                capture_output=True, text=True, timeout=10, shell=False,
            )
        cambios.append("init.defaultBranch=main")
    return cambios


def asegurar_git(
    *,
    instalar: bool = True,
    configurar: bool = True,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Detecta, instala (si falta y se autoriza) y aplica configuración básica de Git."""
    estado = detectar_git()
    instalado_ahora = False
    error_instalacion: str | None = None
    comando_plan = None

    if not estado["disponible"] and instalar:
        comando_plan = plan_instalacion_git()
        if comando_plan is None:
            error_instalacion = "sin gestor de paquetes compatible; instala Git desde https://git-scm.com/downloads"
        elif not dry_run:
            try:
                proc = subprocess.run(
                    comando_plan, capture_output=True, text=True,
                    encoding="utf-8", errors="replace", timeout=300, shell=False,
                )
                if proc.returncode == 0:
                    estado = detectar_git()
                    instalado_ahora = bool(estado["disponible"])
                else:
                    error_instalacion = (proc.stderr or proc.stdout or f"exit {proc.returncode}").strip()[-240:]
            except (OSError, subprocess.SubprocessError) as exc:
                error_instalacion = str(exc)

    ajustes: list[str] = []
    if estado["disponible"] and configurar and estado["ruta"]:
        ajustes = _configurar_git_basico(estado["ruta"], estado, dry_run=dry_run)

    pendientes_identidad = []
    if estado["disponible"]:
        if not estado.get("user_name"):
            pendientes_identidad.append("user.name")
        if not estado.get("user_email"):
            pendientes_identidad.append("user.email")

    return {
        "ok": bool(estado["disponible"]) or (dry_run and comando_plan is not None),
        "disponible": estado["disponible"],
        "ruta": estado["ruta"],
        "version": estado["version"],
        "instalado_ahora": instalado_ahora,
        "comando_instalacion": comando_plan,
        "ajustes_aplicados": ajustes,
        "identidad_pendiente": pendientes_identidad,
        "error": error_instalacion,
    }
