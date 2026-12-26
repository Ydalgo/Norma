# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Despacho modular de subcomandos CLI de NORMA."""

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


from .cli_handlers_gobernanza import despachar_gobernanza
from .cli_handlers_sistema import despachar_sistema


def despachar_proyecto(args, repo: str, compact: bool, pretty: bool, _salida):
    """Despacha subcomandos de analisis, verificacion, proyecto y entregas."""
    if args.comando == "cambios":
        resultado = analyze(repo)
        return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)

    if args.comando == "estado":
        resultado = estado(repo)
        return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)

    if args.comando == "contexto":
        resultado = generar_contexto(repo)
        return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)

    if args.comando == "verificar":
        resultado = verificar(repo)
        return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)

    if args.comando == "renombrar":
        root = getattr(args, "root", None) or repo
        try:
            operaciones = json.loads(Path(args.map).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            resultado = build_result(
                tipo="renombrado",
                estado="error",
                resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
                incidencias=[
                    {
                        "identificador": "ERR-001",
                        "tipo": "renombrado",
                        "severidad": "error",
                        "referencia": str(args.map),
                        "detalle": f"no se pudo leer el mapa de renombres: {exc}",
                    }
                ],
                evidencia="renombrar",
            )
            return _salida(resultado, args.modo, root, compact=compact, pretty=pretty)
        informe = renombrar(root, operaciones, dry_run=args.dry_run)
        if args.out:
            Path(args.out).write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding="utf-8")
        aplicados = sum(1 for r in informe["renombres"] if r["aplicado"])
        total_ops = len(informe["renombres"])
        resultado = build_result(
            tipo="renombrado",
            estado="ok" if aplicados == total_ops else "incidencias",
            resumen={
                "verificados": total_ops,
                "superados": aplicados,
                "fallidos": total_ops - aplicados,
                "advertencias": 0,
            },
            incidencias=[],
            evidencia=informe,
        )
        return _salida(resultado, args.modo, root, compact=compact, pretty=pretty)

    if args.comando == "auditar":
        if args.area == "documentacion":
            resultado = auditar_documentacion(repo)
            return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)
        if args.area == "seguridad":
            resultado = auditar_seguridad(repo)
            return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)
        if args.area == "codigo":
            resultado = auditar_codigo(repo)
            return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)
        if args.area == "arquitectura":
            if getattr(args, "generar_baseline", False):
                resultado = generar_baseline(repo)
            else:
                resultado = auditar_arquitectura(repo)
            return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)

    if args.comando == "diagnostico":
        resultado = diagnosticar(args.log)
        return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)

    if args.comando == "pruebas":
        resultado = ejecutar_bateria(args.bateria, repo)
        return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)

    if args.comando == "generar" and args.accion == "documento":
        resultado = generar_documento(args.tipo, args.destino, args.contexto)
        return _salida(resultado, args.modo, None, compact=compact, pretty=pretty)

    if args.comando == "preparar" and args.accion == "entrega":
        resultado = preparar_entrega(repo)
        return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)

    if args.comando == "documentar":
        resultado = documentar(repo)
        return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)

    if args.comando == "comparar":
        resultado = comparar(repo, args.base, args.head)
        return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)

    if args.comando == "personalizar":
        configuracion = None
        if args.config:
            try:
                configuracion = json.loads(Path(args.config).read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                resultado = build_result(
                    tipo="personalizacion",
                    estado="error",
                    resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
                    incidencias=[
                        {
                            "identificador": "PER-004",
                            "tipo": "personalizacion",
                            "severidad": "error",
                            "referencia": str(args.config),
                            "detalle": f"no se pudo leer la configuracion: {exc}",
                        }
                    ],
                    evidencia="personalizacion",
                )
                return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)
        resultado = personalizar(args.proyecto, repo, configuracion)
        return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)

    if args.comando == "tokens":
        resultado = medir_tokens(repo, args.operacion)
        return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)

    if args.comando == "beneficios":
        resultado = generar_informe_beneficios(
            repo=repo,
            proyecto=args.proyecto,
            dias=args.dias,
            solo_global=bool(args.solo_global),
        )
        return _salida(resultado, args.modo, None, compact=compact, pretty=pretty)

    if args.comando == "jobs":
        accion = getattr(args, "accion_jobs", None) or "listar"
        if accion == "ver":
            resultado = resultado_jobs_ver(args.job_id)
        elif accion == "inbox":
            resultado = resultado_jobs_inbox(limpiar=bool(args.clean))
        else:
            resultado = resultado_jobs_listar(limite=int(getattr(args, "limit", 20)))
        return _salida(resultado, args.modo, None, compact=compact, pretty=pretty)

    if args.comando == "licencia" and args.accion == "listar":
        resultado = listar_presets(repo)
        return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)

    if args.comando == "licencia" and args.accion == "aplicar":
        resultado = aplicar_licencia(args.preset, repo, force=args.force)
        return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)

    if args.comando == "estructura" and args.accion == "aplicar":
        resultado = aplicar_estructura(repo, force=args.force)
        return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)

    if args.comando == "adoptar":
        resultado = adoptar(
            repo, dry_run=args.dry_run, force=args.force, detallado=args.detallado
        )
        return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)

    return None


_DESPACHADORES = (despachar_sistema, despachar_proyecto, despachar_gobernanza)


def despachar_comando(args, repo: str, compact: bool, pretty: bool, _salida):
    """Ejecuta el subcomando indicado en args. Devuelve exit code o None si no aplica."""
    for despachador in _DESPACHADORES:
        codigo = despachador(args, repo, compact, pretty, _salida)
        if codigo is not None:
            return codigo
    return None
