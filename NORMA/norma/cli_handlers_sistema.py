# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Handlers CLI de versionado, entorno e integraciones."""

import argparse
import json
import sys
import time
from pathlib import Path

from . import __version__
from .actualizador import (
    auto_sincronizar_integraciones_si_procede,
    ejecutar_actualizacion,
    ejecutar_auto_update_ttl,
    ejecutar_desinstalacion,
    ejecutar_setup,
    sincronizar_integraciones,
)
from .dependencias import guardar_repo_origen
from .adoptar import adoptar
from .analyzers.arquitectura import auditar_arquitectura, generar_baseline
from .analyzers.changes import analyze
from .analyzers.diagnostico import diagnosticar
from .analyzers.documentation import auditar_documentacion
from .analyzers.duplicacion import auditar_codigo
from .analyzers.estado import estado
from .analyzers.security import (
    _exclusiones,
    _exclusiones_sbom,
    _ruta_sbom_config,
    auditar_seguridad,
)
from .comparar import comparar
from .contexto import generar_contexto
from .core.jobs import (
    crear_job,
    ejecutar_worker_job,
    lanzar_worker_desacoplado,
    resultado_jobs_inbox,
    resultado_jobs_listar,
    resultado_jobs_ver,
)
from .core.metricas import generar_informe_beneficios, registrar_metrica_raw
from .core.output import build_result, compactar, emit
from .core.preferencias import (
    AMBITOS_VALIDOS,
    CLAVES_EDITABLES,
    cargar_preferencias,
    crear_plantilla_preferencias,
    establecer_preferencia,
    restablecer_preferencias,
    ruta_preferencias,
)
from .core.puertos import resolver_puerto_servicio
from .core.runs import registrar_run
from .core.sbom import (
    comparar as comparar_sbom,
    generar as generar_sbom,
    ruta_sbom_defecto,
)
from .core.sello import generar_sello, verificar_sello
from .core.versionado import (
    NIVELES_VALIDOS,
    aplicar_version,
    verificar_versionado,
)
from .documentar import documentar
from .ecosistema import diagnosticar_entorno, obtener_version_info
from .estructura import aplicar_estructura
from .generadores.documento import generar_documento
from .licencias import PRESET_POR_DEFECTO, aplicar_licencia, listar_presets
from .personalizar import personalizar
from .renombrar import renombrar
from .runners.baterias import ejecutar_bateria
from .runners.entrega import preparar_entrega
from .tokens import medir_tokens
from .verificar import verificar
from .core.actualizador_normativo import (
    agregar_fuente,
    comprobar_normativa,
    establecer_activa,
    listar_fuentes,
    marcar_adaptada,
)
from .reporting.roadmap_sync import sync_all, check_sync

MODOS = ("vibecoding", "governance")


from .cli_formatos import (
    _resultado_actualizacion,
    _resultado_desinstalacion,
    _resultado_integracion,
    _resultado_setup,
)
from .cli_parsers import _add_repo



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
        home = Path(args.home) if args.home else None
        root_arg = Path(args.project_root) if args.project_root else None
        info = ejecutar_setup(
            project_root=root_arg,
            install=not args.no_install,
            update_integrations=not args.no_integrations,
            home=home,
        )
        resultado = _resultado_setup(info)
        return _salida(resultado, args.modo, None, compact=compact, pretty=pretty)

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
