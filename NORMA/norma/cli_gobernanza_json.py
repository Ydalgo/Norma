# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Subcomandos CLI de gobernanza JSON-first (F5.3).

`norma idea`, `norma adr`, `norma excepcion`, `norma memoria` y
`norma render` operan sobre la fuente declarativa JSON de `.norma/` y
regeneran las vistas Markdown bajo demanda.
"""

from __future__ import annotations

from pathlib import Path

from .core.ast_multilenguaje import extraer_funciones_multilenguaje
from .core.config_esquema import evaluar_reglas_locales, fijar_clave_config, validar_config
from .core.sbom_cve import escanear_cves_pip_audit
from .core.gobernanza_json import (
    crear_idea,
    descartar_idea,
    listar_adrs,
    listar_excepciones,
    listar_ideas,
    promover_idea,
    registrar_adr,
    registrar_excepcion,
    sustituir_adr,
)
from .core.memoria_vibecoding import consultar_memoria, exportar_memoria, registrar_entrada_vibecoding
from .core.output import build_result
from .core.render_md import renderizar_todo

COMANDOS = ("idea", "adr", "excepcion", "memoria", "render", "config", "cves", "funciones")


def _registrar_parsers_idea_adr(subparsers) -> tuple:
    p_idea = subparsers.add_parser("idea", help="Gestiona ideas en .norma/ideas.json")
    s_idea = p_idea.add_subparsers(dest="accion")
    c = s_idea.add_parser("crear", help="Registra una idea sin comprometerla en el roadmap")
    c.add_argument("--titulo", required=True)
    for flag in ("prioridad", "area", "origen", "necesidad", "propuesta", "alternativas", "criterio"):
        c.add_argument(f"--{flag}", default="MEDIA" if flag == "prioridad" else "")
    for flag in ("beneficio", "riesgo"):
        c.add_argument(f"--{flag}", action="append", default=[])
    p_lst = s_idea.add_parser("listar", help="Lista ideas")
    p_lst.add_argument("--estado", default=None)
    pr = s_idea.add_parser("promover", help="Promueve una idea a tarea del roadmap")
    pr.add_argument("id")
    pr.add_argument("--fase", required=True)
    pr.add_argument("--prioridad", type=int, default=80)
    de = s_idea.add_parser("descartar", help="Descarta una idea conservando el motivo")
    de.add_argument("id")
    de.add_argument("--motivo", required=True)

    p_adr = subparsers.add_parser("adr", help="Gestiona decisiones en .norma/adrs.json")
    s_adr = p_adr.add_subparsers(dest="accion")
    ac = s_adr.add_parser("crear", help="Registra un ADR")
    ac.add_argument("--titulo", required=True)
    ac.add_argument("--resumen", default="")
    ac.add_argument("--estado", default="ACEPTADO")
    ac.add_argument("--archivo", default="")
    al = s_adr.add_parser("listar", help="Lista ADRs")
    asu = s_adr.add_parser("sustituir", help="Marca un ADR como sustituido")
    asu.add_argument("id")
    asu.add_argument("--por", required=True)
    return (p_idea, p_adr), (c, p_lst, pr, de, ac, al, asu)


def _registrar_parsers_exc_mem(subparsers) -> tuple:
    p_exc = subparsers.add_parser("excepcion", help="Gestiona excepciones en .norma/excepciones.json")
    s_exc = p_exc.add_subparsers(dest="accion")
    er = s_exc.add_parser("registrar", help="Registra una excepcion de seguridad auditable")
    for campo in ("requisito", "justificacion", "riesgo", "compensatorios", "responsable", "caducidad", "plan"):
        er.add_argument(f"--{campo}", required=True)
    el = s_exc.add_parser("listar", help="Lista excepciones")

    p_mem = subparsers.add_parser("memoria", help="Bitacora de vibecoding y memoria del proyecto")
    s_mem = p_mem.add_subparsers(dest="accion")
    mr = s_mem.add_parser("registrar", help="Añade una entrada sanitizada a la bitacora")
    mr.add_argument("--app", required=True)
    for flag in ("proveedor", "modelo", "intencion", "prompt", "hito"):
        mr.add_argument(f"--{flag}", default="")
    mr.add_argument("--resultado", default="ok")
    for flag in ("operacion", "archivo", "decision"):
        mr.add_argument(f"--{flag}", action="append", default=[])
    mc = s_mem.add_parser("consultar", help="Consulta memoria y ultimas entradas")
    mc.add_argument("--limit", type=int, default=20)
    me = s_mem.add_parser("exportar", help="Exporta memoria completa a JSON")
    me.add_argument("--destino", default=".norma/memoria_export.json")
    return (p_exc, p_mem), (er, el, mr, mc, me)


def _registrar_parsers_config(subparsers) -> tuple:
    p_cfg = subparsers.add_parser("config", help="Valida y gestiona .norma/config.json y preferencias")
    s_cfg = p_cfg.add_subparsers(dest="accion")
    cv = s_cfg.add_parser("validar", help="Valida esquema, perfil y reglas locales")
    cm = s_cfg.add_parser("mostrar", help="Muestra config, perfil y preferencias efectivas")
    cf = s_cfg.add_parser("fijar", help="Fija una clave (notacion con punto) de forma segura")
    cf.add_argument("clave")
    cf.add_argument("valor")
    return (p_cfg,), (cv, cm, cf)


def registrar_parsers(subparsers, add_repo) -> None:
    """Añade los subcomandos de gobernanza JSON-first al parser principal."""
    padres1, hojas1 = _registrar_parsers_idea_adr(subparsers)
    padres2, hojas2 = _registrar_parsers_exc_mem(subparsers)
    padres3, hojas3 = _registrar_parsers_config(subparsers)
    p_ren = subparsers.add_parser("render", help="Regenera Markdown desde la fuente JSON de .norma/")
    p_cves = subparsers.add_parser("cves", help="Escaneo opcional de CVEs con pip-audit (opt-in)")
    p_cves.add_argument("--timeout", type=int, default=120)
    p_fun = subparsers.add_parser("funciones", help="Extrae funciones multilenguaje (tree-sitter opcional)")
    p_fun.add_argument("archivo")
    for p in (*padres1, *padres2, *padres3, *hojas1, *hojas2, *hojas3, p_ren, p_cves, p_fun):
        add_repo(p)


def _ok(tipo: str, evidencia) -> dict:
    return build_result(
        tipo=tipo,
        estado="ok",
        resumen={"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0},
        incidencias=[],
        evidencia=evidencia,
    )


def _error(tipo: str, ident: str, ref: str, detalle: str) -> dict:
    return build_result(
        tipo=tipo,
        estado="error",
        resumen={"verificados": 1, "superados": 0, "fallidos": 1, "advertencias": 0},
        incidencias=[{"identificador": ident, "tipo": tipo, "severidad": "error", "referencia": ref, "detalle": detalle}],
        evidencia={},
    )


def _ejecutar_idea(args, root: Path) -> dict:
    if args.accion == "crear":
        idea = crear_idea(
            root, args.titulo, prioridad=args.prioridad, area=args.area, origen=args.origen,
            necesidad=args.necesidad, propuesta=args.propuesta, beneficios=args.beneficio,
            riesgos=args.riesgo, alternativas=args.alternativas, criterio_activacion=args.criterio,
        )
        return _ok("gobernanza", {"idea": idea})
    if args.accion == "promover":
        return _ok("gobernanza", {"idea": promover_idea(root, args.id, args.fase, prioridad=args.prioridad)})
    if args.accion == "descartar":
        return _ok("gobernanza", {"idea": descartar_idea(root, args.id, args.motivo)})
    return _ok("gobernanza", {"ideas": listar_ideas(root, getattr(args, "estado", None))})


def _ejecutar_adr_exc(args, root: Path) -> dict:
    if args.comando == "adr":
        if args.accion == "crear":
            return _ok("gobernanza", {"adr": registrar_adr(root, args.titulo, resumen=args.resumen, estado=args.estado, archivo=args.archivo)})
        if args.accion == "sustituir":
            return _ok("gobernanza", {"adr": sustituir_adr(root, args.id, args.por)})
        return _ok("gobernanza", {"adrs": listar_adrs(root)})
    if args.accion == "registrar":
        exc = registrar_excepcion(
            root, args.requisito, args.justificacion, args.riesgo, args.compensatorios,
            args.responsable, args.caducidad, args.plan,
        )
        return _ok("gobernanza", {"excepcion": exc})
    return _ok("gobernanza", {"excepciones": listar_excepciones(root)})


def _ejecutar_memoria(args, root: Path) -> dict:
    if args.accion == "registrar":
        entrada = registrar_entrada_vibecoding(
            root, app=args.app, proveedor=args.proveedor, modelo=args.modelo, intencion=args.intencion,
            prompt=args.prompt, operaciones=args.operacion, archivos=args.archivo,
            decisiones=args.decision, resultado=args.resultado, hito=args.hito,
        )
        return _ok("memoria", {"entrada_id": entrada["id"]})
    if args.accion == "exportar":
        destino = root / args.destino
        datos = exportar_memoria(root, destino)
        return _ok("memoria", {"destino": str(destino), "entradas": len(datos["entradas"])})
    return _ok("memoria", consultar_memoria(root, limit=int(getattr(args, "limit", 20))))


def _ejecutar_config(args, root: Path) -> dict:
    if args.accion == "fijar":
        return fijar_clave_config(root, args.clave, args.valor)
    res = validar_config(root)
    reglas_inc = evaluar_reglas_locales(root)
    if reglas_inc:
        res["incidencias"].extend(reglas_inc)
        res["resumen"]["fallidos"] += sum(1 for i in reglas_inc if i["severidad"] == "error")
        res["resumen"]["advertencias"] += sum(1 for i in reglas_inc if i["severidad"] == "advertencia")
        if res["resumen"]["fallidos"] > 0:
            res["estado"] = "error"
            res["ok"] = False
        elif res["estado"] == "ok":
            res["estado"] = "incidencias"
    return res


def despachar_gobernanza_json(args, repo: str, compact: bool, pretty: bool, _salida):
    """Despacha `idea`, `adr`, `excepcion`, `memoria`, `render` y `config`; None si no aplica."""
    if getattr(args, "comando", None) not in COMANDOS:
        return None
    root = Path(repo).resolve()
    try:
        if args.comando == "render":
            resultado = renderizar_todo(root)
        elif args.comando == "cves":
            resultado = escanear_cves_pip_audit(timeout_s=int(getattr(args, "timeout", 120)))
        elif args.comando == "funciones":
            ruta_f = (root / args.archivo).resolve()
            if not ruta_f.is_file():
                resultado = _error("estado", "AST-001", str(args.archivo), "archivo no encontrado")
            else:
                ev = extraer_funciones_multilenguaje(ruta_f, ruta_f.read_text(encoding="utf-8", errors="ignore"))
                resultado = _ok("estado", ev)
        elif args.comando == "config":
            resultado = _ejecutar_config(args, root)
        elif args.comando == "idea":
            resultado = _ejecutar_idea(args, root)
        elif args.comando == "memoria":
            resultado = _ejecutar_memoria(args, root)
        else:
            resultado = _ejecutar_adr_exc(args, root)
        if args.comando not in ("render", "memoria", "config", "cves", "funciones") and getattr(args, "accion", None) not in (None, "listar"):
            renderizar_todo(root)
    except KeyError as exc:
        resultado = _error("gobernanza", "GOB-001", str(args.comando), str(exc).strip("'\""))
    return _salida(resultado, args.modo, repo, compact=compact, pretty=pretty)
