# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Handlers CLI de preferencias, sello, SBOM, roadmap y normativa."""

import json
from pathlib import Path

from .analyzers.security import (
    _exclusiones,
    _exclusiones_sbom,
    _ruta_sbom_config,
)
from .core.output import build_result
from .core.preferencias import (
    cargar_preferencias,
    crear_plantilla_preferencias,
    establecer_preferencia,
    restablecer_preferencias,
    ruta_preferencias,
)
from .core.puertos import resolver_puerto_servicio
from .core.sbom import (
    comparar as comparar_sbom,
    generar as generar_sbom,
    ruta_sbom_defecto,
)
from .core.sello import generar_sello, verificar_sello
from .core.actualizador_normativo import (
    agregar_fuente,
    comprobar_normativa,
    establecer_activa,
    listar_fuentes,
    marcar_adaptada,
)
from .reporting.roadmap_sync import sync_all, check_sync

from .cli_parsers import construir_parser


def _ayuda_subcomando(nombre: str) -> int:
    """Imprime la ayuda del subcomando indicado y devuelve código de salida 2."""
    parser = construir_parser()
    for accion in parser._actions:
        choices = getattr(accion, "choices", None)
        if isinstance(choices, dict) and nombre in choices:
            choices[nombre].print_help()
            return 2
    parser.print_help()
    return 2



def despachar_gobernanza(args, repo: str, compact: bool, pretty: bool, _salida):
    """Despacha los subcomandos de este dominio o devuelve None si no aplica."""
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
                return _ayuda_subcomando("preferencias")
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
            return _ayuda_subcomando("sello")
        return _salida(resultado, args.modo, None, compact=compact, pretty=pretty)

    if args.comando == "sbom":
        accion = getattr(args, "accion", None)
        if accion not in ("generar", "comprobar"):
            return _ayuda_subcomando("sbom")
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

    if args.comando == "doc-tecnico":
        sub = getattr(args, "sub", None)
        if sub != "generar":
            return _ayuda_subcomando("doc-tecnico")
        from .core.doc_tecnico import escribir_doc_tecnico_local

        salida_rel = getattr(args, "salida", "docs/DOCUMENTO_TECNICO_LOCAL.md")
        ruta_gen = escribir_doc_tecnico_local(repo, destino=salida_rel)
        resultado = build_result(
            tipo="documentacion",
            estado="ok",
            resumen={"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0},
            incidencias=[],
            evidencia={"accion": "doc_tecnico_generar", "archivo": str(ruta_gen)},
        )
        return _salida(resultado, args.modo, None, compact=compact, pretty=pretty)

    if args.comando == "preflight":
        from .core.preflight import generar_preflight

        resultado = generar_preflight(
            repo,
            tarea=getattr(args, "tarea", "") or "",
            archivos=getattr(args, "archivos", None),
            max_reglas=int(getattr(args, "max_reglas", 8)),
            secciones=getattr(args, "secciones", None),
        )
        return _salida(resultado, args.modo, None, compact=compact, pretty=pretty)

    if args.comando == "ejecutar":
        from .core.flujos import ejecutar_flujo

        resultado = ejecutar_flujo(repo, flujo=getattr(args, "flujo", "cambios"))
        return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)

    if args.comando == "resultados":
        from .core.runs import consultar_run, listar_runs, verificar_cadena_runs

        run_id = (getattr(args, "run_id", "") or "").strip()
        if getattr(args, "verificar_cadena", False):
            resultado = verificar_cadena_runs(repo)
        elif run_id:
            resultado = consultar_run(repo, run_id, incidencia_id=getattr(args, "incidencia", None))
        else:
            resultado = listar_runs(repo, limit=int(getattr(args, "limit", 20)))
        return _salida(resultado, args.modo, None, compact=compact, pretty=pretty)

    return None
