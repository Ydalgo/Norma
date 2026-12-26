# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Lógica de desinstalación de integraciones, configuración y paquete NORMA."""

from __future__ import annotations

import shutil
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any, Optional

from . import __version__
from .dependencias import (
    directorio_datos_usuario,
    es_archivo_seguro as _es_archivo_seguro,
    es_dir_seguro as _es_dir_seguro,
    norma_home,
    ruta_config_usuario,
    ruta_puntero_repo_origen,
)


def desinstalar_integraciones_impl(
    agentes: list[dict[str, Any]],
    base_agente_fn: Callable[[dict[str, Any], Optional[Path]], Path],
    destino_instalacion_fn: Callable[[dict[str, Any], Path], Path],
    *,
    home: Optional[Path] = None,
    check_only: bool = False,
) -> list[dict[str, Any]]:
    """Elimina solo los archivos/directorios propios de NORMA en cada agente."""
    salida: list[dict[str, Any]] = []
    for spec in agentes:
        base = base_agente_fn(spec, home)
        destino = destino_instalacion_fn(spec, base)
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


def ejecutar_desinstalacion_impl(
    desinstalar_integraciones_fn: Callable[..., list[dict[str, Any]]],
    run_cmd_fn: Callable[..., tuple[int, str, str]],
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
        desinstalar_integraciones_fn(home=home, check_only=simulacion)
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
            rc, out, err = run_cmd_fn([py, "-m", "pip", "uninstall", "-y", "norma"], timeout_s=120)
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
