# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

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


def _reconfigurar_utf8() -> None:
    """Evita UnicodeEncodeError en consolas Windows cp1252."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _codigo_salida(resultado: dict) -> int:
    """Devuelve 1 si hay error o fallos verificados; 0 en caso contrario."""
    if resultado.get("estado") == "error":
        return 1
    if resultado.get("resumen", {}).get("fallidos", 0) > 0:
        return 1
    return 0


def _add_repo(parser) -> None:
    """Añade flags globales al subcomando sin pisar los valores globales previos."""
    parser.add_argument(
        "--repo",
        default=argparse.SUPPRESS,
        help="ruta del repositorio (por defecto el --repo global o '.')",
    )
    parser.add_argument(
        "--modo",
        choices=MODOS,
        default=argparse.SUPPRESS,
        help="modo operativo: vibecoding u governance",
    )
    parser.add_argument("--compact", action="store_true", default=argparse.SUPPRESS)
    parser.add_argument("--pretty", action="store_true", default=argparse.SUPPRESS)
    parser.add_argument("--envelope", action="store_true", default=argparse.SUPPRESS)
    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )


from .cli_parsers import MODOS, _add_repo, construir_parser
from .cli_formatos import (
    _resultado_actualizacion,
    _resultado_desinstalacion,
    _resultado_integracion,
    _resultado_setup,
)


_CMD_START_NS: int | None = None


def _salida(resultado: dict, modo: str, repo=None, compact: bool = False, pretty: bool = False) -> int:
    """Emite el resultado, compacta en vibecoding y registra run y metrica raw."""
    if modo == "vibecoding":
        resultado = compactar(
            resultado,
            deduplicar_ejemplos=True,
            omitir_incidencias_en_resumen=True,
            compactar_evidencia=True,
        )
    if pretty:
        texto = emit(resultado, pretty=True)
    elif compact or modo == "vibecoding":
        texto = emit(resultado, compact=True)
    else:
        texto = emit(resultado, pretty=True)
    bytes_salida = len(texto.encode("utf-8"))
    exit_code = _codigo_salida(resultado)
    duracion_ms = None
    if _CMD_START_NS is not None:
        duracion_ms = max(0, int((time.perf_counter_ns() - _CMD_START_NS) / 1_000_000))
    if repo:
        registrar_run(
            repo,
            resultado,
            bytes_salida=bytes_salida,
            exit_code=exit_code,
        )
    if resultado.get("tipo") != "beneficios":
        registrar_metrica_raw(
            resultado,
            repo=repo,
            modo=modo,
            bytes_salida=bytes_salida,
            exit_code=exit_code,
            duracion_ms=duracion_ms,
        )
    print(texto)
    return exit_code


def _extraer_flag_con_valor(args: list[str], nombre: str) -> tuple[str | None, list[str]]:
    """Extrae `--nombre VALOR` o `--nombre=VALOR` de argv sin romper el resto."""
    resto: list[str] = []
    valor: str | None = None
    i = 0
    while i < len(args):
        tok = args[i]
        if tok == nombre and i + 1 < len(args):
            valor = args[i + 1]
            i += 2
            continue
        if tok.startswith(nombre + "="):
            valor = tok.split("=", 1)[1]
            i += 1
            continue
        resto.append(tok)
        i += 1
    return valor, resto


def main(argv=None):
    global _CMD_START_NS
    _CMD_START_NS = time.perf_counter_ns()
    _reconfigurar_utf8()

    raw_argv = list(sys.argv[1:] if argv is None else argv)
    worker_id, raw_argv = _extraer_flag_con_valor(raw_argv, "--job-worker")
    if worker_id:
        return ejecutar_worker_job(worker_id, raw_argv)

    correlacion, raw_argv = _extraer_flag_con_valor(raw_argv, "--correlacion")
    modo_async = "--async" in raw_argv
    if modo_async:
        raw_argv = [a for a in raw_argv if a != "--async"]
        if not raw_argv:
            raw_argv = ["doctor"]
        job = crear_job(raw_argv, correlacion=correlacion)
        res = lanzar_worker_desacoplado(job)
        compact = "--compact" in raw_argv
        pretty = "--pretty" in raw_argv
        print(emit(res, compact=compact, pretty=pretty or not compact))
        return _codigo_salida(res)

    parser = construir_parser()
    args = parser.parse_args(raw_argv)
    repo = getattr(args, "repo", ".")
    compact = bool(getattr(args, "compact", False))
    pretty = bool(getattr(args, "pretty", False))

    if args.comando not in ("version", "doctor", "setup", "update", "uninstall", "integrar", "jobs"):
        try:
            auto_sincronizar_integraciones_si_procede()
            ejecutar_auto_update_ttl()
        except Exception:
            pass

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

    if args.comando == "preferencias":
        accion = getattr(args, "accion", None) or "mostrar"
        ambito = getattr(args, "ambito", "efectivo")
        try:
            if accion == "mostrar":
                datos = cargar_preferencias(repo, ambito=ambito)
                evidencia = {
                    "ambito": ambito,
                    "preferencias": datos,
                    "rutas": {
                        "global": str(ruta_preferencias(repo, "global")),
                        "proyecto": str(ruta_preferencias(repo, "proyecto")),
                    },
                }
            elif accion == "init":
                ruta_p, creado = crear_plantilla_preferencias(
                    repo, ambito=ambito, force=bool(args.force)
                )
                evidencia = {
                    "ambito": ambito,
                    "ruta": str(ruta_p),
                    "creado": creado,
                    "preferencias": cargar_preferencias(repo, ambito=ambito),
                }
            elif accion == "fijar":
                ruta_p, actuales = establecer_preferencia(
                    args.clave, args.valor, repo, ambito=ambito
                )
                evidencia = {
                    "ambito": ambito,
                    "ruta": str(ruta_p),
                    "clave": args.clave,
                    "valor": actuales.get(args.clave),
                    "preferencias": actuales,
                }
            elif accion == "restablecer":
                ruta_p, datos = restablecer_preferencias(repo, ambito=ambito)
                evidencia = {"ambito": ambito, "ruta": str(ruta_p), "preferencias": datos}
            else:
                parser_preferencias.print_help()
                return 2
            resultado = build_result(
                tipo="preferencias",
                estado="ok",
                resumen={"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0},
                incidencias=[],
                evidencia=evidencia,
            )
        except ValueError as exc:
            resultado = build_result(
                tipo="preferencias",
                estado="error",
                resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
                incidencias=[
                    {
                        "identificador": "PREF-001",
                        "tipo": "preferencias",
                        "severidad": "error",
                        "referencia": accion,
                        "detalle": str(exc),
                    }
                ],
                evidencia={"ambito": ambito},
            )
        return _salida(resultado, args.modo, None, compact=compact, pretty=pretty)

    if args.comando == "puerto" and getattr(args, "accion", None) == "resolver":
        evidencia = resolver_puerto_servicio(
            repo, preferido=args.preferido, host=args.host
        )
        resultado = build_result(
            tipo="puerto",
            estado="ok",
            resumen={"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0},
            incidencias=[],
            evidencia=evidencia,
        )
        return _salida(resultado, args.modo, None, compact=compact, pretty=pretty)

    if args.comando == "sello":
        accion = getattr(args, "accion", None) or "verificar"
        if accion == "generar":
            resultado = generar_sello(repo, salida=getattr(args, "salida", None))
        elif accion == "verificar":
            resultado = verificar_sello(repo, archivo=getattr(args, "archivo", None))
        else:
            parser_sello.print_help()
            return 2
        return _salida(resultado, args.modo, None, compact=compact, pretty=pretty)

    if args.comando == "sbom":
        accion = getattr(args, "accion", None)
        if accion not in ("generar", "comprobar"):
            parser_sbom.print_help()
            return 2
        raiz = Path(repo).resolve()
        if not raiz.is_dir():
            resultado = build_result(
                tipo="seguridad",
                estado="error",
                resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
                incidencias=[
                    {
                        "identificador": "SEC-SUP-001",
                        "tipo": "sbom",
                        "severidad": "error",
                        "referencia": str(repo),
                        "detalle": f"--repo no es un directorio: {repo}",
                    }
                ],
                evidencia={"accion": accion, "repo": str(repo)},
            )
            return _salida(resultado, args.modo, None, compact=compact, pretty=pretty)
        exclusiones_sbom = tuple(_exclusiones_sbom(raiz, _exclusiones(raiz)))
        sbom_rel = getattr(args, "salida", None) or _ruta_sbom_config(raiz)
        ruta_rel = ruta_sbom_defecto(raiz, sbom_rel)
        if accion == "generar":
            documento = generar_sbom(raiz, exclusiones_sbom, ruta_rel)
            destino = raiz / ruta_rel
            try:
                destino.parent.mkdir(parents=True, exist_ok=True)
                destino.write_text(
                    json.dumps(documento, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8",
                )
            except OSError as exc:
                resultado = build_result(
                    tipo="seguridad",
                    estado="error",
                    resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
                    incidencias=[
                        {
                            "identificador": "SEC-SUP-001",
                            "tipo": "sbom",
                            "severidad": "error",
                            "referencia": ruta_rel,
                            "detalle": f"no se pudo escribir {destino}: {exc}",
                        }
                    ],
                    evidencia={"accion": accion, "ruta": ruta_rel},
                )
                return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)
            paquetes = documento.get("packages") or []
            dependencias = max(0, len(paquetes) - 1)
            resultado = build_result(
                tipo="seguridad",
                estado="ok",
                resumen={"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0},
                incidencias=[],
                evidencia={
                    "accion": accion,
                    "ruta": ruta_rel,
                    "paquetes": len(paquetes),
                    "dependencias": dependencias,
                },
            )
            return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)
        actualizado, mensajes, ruta_rel = comparar_sbom(raiz, exclusiones_sbom, ruta_rel)
        resultado = build_result(
            tipo="seguridad",
            estado="ok" if actualizado else "incidencias",
            resumen={
                "verificados": 1,
                "superados": 1 if actualizado else 0,
                "fallidos": 0 if actualizado else 1,
                "advertencias": 0,
            },
            incidencias=[] if actualizado else [
                {
                    "identificador": "SEC-SUP-002",
                    "tipo": "sbom",
                    "severidad": "error",
                    "referencia": ruta_rel,
                    "detalle": msg,
                }
                for msg in mensajes
            ],
            evidencia={"accion": accion, "ruta": ruta_rel, "actualizado": actualizado},
        )
        return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)

    if args.comando == "roadmap":
        sub = getattr(args, "sub", None)
        if sub == "sync":
            if getattr(args, "check_only", False):
                roadmap_ok, changelog_ok = check_sync(Path(repo))
                resultado = build_result(
                    tipo="roadmap_sync",
                    estado="ok" if (roadmap_ok and changelog_ok) else "incidencias",
                    resumen={
                        "verificados": 2 if (roadmap_ok and changelog_ok) else 1,
                        "superados": 2 if (roadmap_ok and changelog_ok) else 1,
                        "fallidos": 0 if (roadmap_ok and changelog_ok) else 1,
                        "advertencias": 0,
                    },
                    incidencias=[] if (roadmap_ok and changelog_ok) else [
                        {
                            "identificador": "ROADMAP-SYNC-001",
                            "tipo": "roadmap",
                            "severidad": "error",
                            "referencia": "ROADMAP.md/CHANGELOG.md",
                            "detalle": f"Deriva detectada: ROADMAP={'OK' if roadmap_ok else 'FALLO'}, CHANGELOG={'OK' if changelog_ok else 'FALLO'}",
                        }
                    ],
                    evidencia={
                        "check_only": True,
                        "roadmap_ok": roadmap_ok,
                        "changelog_ok": changelog_ok,
                    },
                )
                return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)
            else:
                r_changed, c_changed = sync_all(Path(repo))
                resultado = build_result(
                    tipo="roadmap_sync",
                    estado="ok",
                    resumen={
                        "verificados": 2,
                        "superados": 2,
                        "fallidos": 0,
                        "advertencias": 0,
                    },
                    incidencias=[],
                    evidencia={
                        "roadmap_changed": r_changed,
                        "changelog_changed": c_changed,
                    },
                )
                return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)

    if args.comando == "normativa":
        sub = getattr(args, "sub", None)
        if sub == "listar":
            return _salida(listar_fuentes(), args.modo, None, compact=compact, pretty=pretty)
        if sub == "comprobar":
            return _salida(
                comprobar_normativa(forzar=bool(getattr(args, "forzar", False))),
                args.modo,
                None,
                compact=compact,
                pretty=pretty,
            )
        if sub == "agregar":
            return _salida(
                agregar_fuente(
                    args.fuente_id,
                    args.nombre,
                    args.url,
                    jurisdiccion=args.jurisdiccion,
                    notas=args.notas,
                ),
                args.modo,
                None,
                compact=compact,
                pretty=pretty,
            )
        if sub == "activar":
            return _salida(
                establecer_activa(args.fuente_id, True),
                args.modo,
                None,
                compact=compact,
                pretty=pretty,
            )
        if sub == "desactivar":
            return _salida(
                establecer_activa(args.fuente_id, False),
                args.modo,
                None,
                compact=compact,
                pretty=pretty,
            )
        if sub == "marcar-adaptada":
            return _salida(
                marcar_adaptada(args.fuente_id, hash_valor=args.hash_valor),
                args.modo,
                None,
                compact=compact,
                pretty=pretty,
            )

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
