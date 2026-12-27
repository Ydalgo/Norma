# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Handlers CLI de versionado, entorno e integraciones."""

from pathlib import Path

from .actualizador import (
    ejecutar_actualizacion,
    ejecutar_desinstalacion,
    ejecutar_setup,
    sincronizar_integraciones,
)
from .dependencias import guardar_repo_origen
from .core.output import build_result
from .core.preferencias import (
    cargar_preferencias,
)
from .core.versionado import (
    aplicar_version,
    verificar_versionado,
)
from .ecosistema import diagnosticar_entorno, obtener_version_info

from .cli_formatos import (
    _resultado_actualizacion,
    _resultado_desinstalacion,
    _resultado_integracion,
    _resultado_setup,
)
from .core.git_setup import asegurar_git


def _manejar_setup(args) -> dict:
    git_info = asegurar_git(instalar=not args.no_install, configurar=True)
    info = ejecutar_setup(
        project_root=Path(args.project_root) if args.project_root else None,
        install=not args.no_install,
        update_integrations=not args.no_integrations,
        home=Path(args.home) if args.home else None,
    )
    info["git_setup"] = git_info
    return _resultado_setup(info)



def despachar_sistema(args, repo: str, compact: bool, pretty: bool, _salida):
    """Despacha los subcomandos de este dominio o devuelve None si no aplica."""
    if args.comando == "version":
        resultado = obtener_version_info(repo)
        return _salida(resultado, args.modo, None, compact=compact, pretty=pretty)

    if args.comando == "versionar":
        if args.comprobar:
            ok_v, inc_v, datos_v = verificar_versionado(Path(repo))
            estado_v = "ok" if ok_v else "incidencias"
            fallos_v = len(inc_v)
            resultado = build_result(
                tipo="version",
                estado=estado_v,
                resumen={
                    "verificados": max(len(datos_v.get("fuentes") or {}), 1),
                    "superados": max(len(datos_v.get("fuentes") or {}) - fallos_v, 0),
                    "fallidos": fallos_v,
                    "advertencias": 0,
                },
                incidencias=inc_v,
                evidencia=datos_v,
            )
            return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)
        try:
            cambio = aplicar_version(Path(repo), args.nivel, dry_run=bool(args.dry_run))
            resultado = build_result(
                tipo="version",
                estado="ok",
                resumen={
                    "verificados": max(len(cambio["archivos"]), 1),
                    "superados": max(len(cambio["archivos"]), 1),
                    "fallidos": 0,
                    "advertencias": 0,
                },
                incidencias=[],
                evidencia=cambio,
            )
        except ValueError as exc:
            resultado = build_result(
                tipo="version",
                estado="error",
                resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
                incidencias=[
                    {
                        "identificador": "VER-010",
                        "tipo": "verificacion",
                        "severidad": "error",
                        "referencia": "versionado",
                        "detalle": str(exc),
                    }
                ],
                evidencia="versionado",
            )
        return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)

    if args.comando == "doctor":
        resultado = diagnosticar_entorno(repo)
        return _salida(resultado, args.modo, None, compact=compact, pretty=pretty)

    if args.comando == "setup":
        return _salida(_manejar_setup(args), args.modo, None, compact=compact, pretty=pretty)

    if args.comando == "update":
        prefs = cargar_preferencias(repo)
        auto_integraciones = bool(prefs.get("auto_integraciones", True))
        if args.save_root:
            guardar_repo_origen(repo)
        info = ejecutar_actualizacion(
            check_only=args.check,
            pull=not args.no_pull,
            reinstall=not args.no_reinstall,
            update_integrations=(not args.no_integrations) and auto_integraciones,
            install_missing=args.install_missing,
            sync_ecosystem=args.sync_ecosystem,
            save_root=args.save_root,
            tools_dir=Path(args.tools_dir) if args.tools_dir else None,
        )
        resultado = _resultado_actualizacion(info)
        return _salida(resultado, args.modo, None, compact=compact, pretty=pretty)

    if args.comando == "uninstall":
        home = Path(args.home) if args.home else None
        info = ejecutar_desinstalacion(
            check_only=args.check,
            dry_run=args.dry_run,
            remove_integrations=not args.no_integrations,
            remove_package=not args.no_package,
            keep_package=args.keep_package,
            purge=args.purge,
            home=home,
        )
        resultado = _resultado_desinstalacion(info)
        return _salida(resultado, args.modo, None, compact=compact, pretty=pretty)

    if args.comando == "integrar":
        if args.save_root:
            guardar_repo_origen(repo)
        home = Path(args.home) if args.home else None
        integraciones = sincronizar_integraciones(
            home=home, check_only=args.check
        )
        resultado = _resultado_integracion(integraciones, check_only=args.check)
        return _salida(resultado, args.modo, None, compact=compact, pretty=pretty)

    return None
