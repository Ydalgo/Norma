# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

import argparse
import json
from pathlib import Path

from .analyzers.changes import analyze
from .analyzers.documentation import auditar_documentacion
from .analyzers.diagnostico import diagnosticar
from .analyzers.security import auditar_seguridad
from .analyzers.estado import estado
from .comparar import comparar
from .personalizar import personalizar
from .tokens import medir_tokens
from .contexto import generar_contexto
from .generadores.documento import generar_documento
from .core.output import build_result, emit
from .renombrar import renombrar
from .runners.baterias import ejecutar_bateria
from .runners.entrega import preparar_entrega
from .documentar import documentar
from .verificar import verificar
from .licencias import aplicar_licencia, listar_presets, PRESET_POR_DEFECTO
from .estructura import aplicar_estructura
from .adoptar import adoptar

MODOS = ("vibecoding", "governance")


def _codigo_salida(resultado: dict) -> int:
    """Devuelve 1 si hay error o fallos verificados; 0 en caso contrario."""
    if resultado.get("estado") == "error":
        return 1
    if resultado.get("resumen", {}).get("fallidos", 0) > 0:
        return 1
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="norma")
    parser.add_argument(
        "--modo",
        choices=MODOS,
        default="vibecoding",
        help="modo operativo: vibecoding u governance",
    )
    subparsers = parser.add_subparsers(dest="comando")

    parser_cambios = subparsers.add_parser(
        "cambios", help="Analiza los cambios con git y emite el esquema v1"
    )
    parser_cambios.add_argument("--repo", default=".")

    parser_estado = subparsers.add_parser(
        "estado", help="Reporta el estado del repositorio"
    )
    parser_estado.add_argument("--repo", default=".")

    parser_renombrar = subparsers.add_parser(
        "renombrar", help="Renombra rutas de forma masiva y recodifica referencias"
    )
    parser_renombrar.add_argument("--map", required=True, help="JSON con operaciones {anterior, nuevo}")
    parser_renombrar.add_argument("--root", default=".")
    parser_renombrar.add_argument("--dry-run", action="store_true")
    parser_renombrar.add_argument("--out", default=None)

    parser_contexto = subparsers.add_parser(
        "contexto", help="Genera contexto resumido del proyecto"
    )
    parser_contexto.add_argument("--repo", default=".")

    parser_verificar = subparsers.add_parser(
        "verificar", help="Verifica los cambios y emite el veredicto (esquema v1)"
    )
    parser_verificar.add_argument("--repo", default=".")

    parser_auditar = subparsers.add_parser(
        "auditar", help="Auditar documentos y seguridad"
    )
    sub_auditar = parser_auditar.add_subparsers(dest="area")
    parser_auditar_documentacion = sub_auditar.add_parser(
        "documentacion", help="Auditar integridad documental"
    )
    parser_auditar_documentacion.add_argument("--repo", default=".")

    parser_auditar_seguridad = sub_auditar.add_parser(
        "seguridad", help="Auditar seguridad"
    )
    parser_auditar_seguridad.add_argument("--repo", default=".")

    parser_diagnostico = subparsers.add_parser(
        "diagnostico", help="Analizar errores y logs"
    )
    parser_diagnostico.add_argument("--log", required=True)
    parser_diagnostico.add_argument("--repo", default=".")

    parser_pruebas = subparsers.add_parser(
        "pruebas", help="Ejecuta baterias predefinidas"
    )
    parser_pruebas.add_argument("--bateria", required=True)
    parser_pruebas.add_argument("--repo", default=".")

    parser_preparar = subparsers.add_parser(
        "preparar", help="Prepara la entrega de cambios verificados"
    )
    sub_preparar = parser_preparar.add_subparsers(dest="accion")
    parser_preparar_entrega = sub_preparar.add_parser(
        "entrega", help="Ejecuta el gate de entrega"
    )
    parser_preparar_entrega.add_argument("--repo", default=".")

    parser_documentar = subparsers.add_parser(
        "documentar", help="Genera o audita la documentacion del proyecto"
    )
    parser_documentar.add_argument("--repo", default=".")

    parser_comparar = subparsers.add_parser(
        "comparar", help="Compara cambios entre dos puntos del repositorio"
    )
    parser_comparar.add_argument("--repo", default=".")
    parser_comparar.add_argument("--base", default="HEAD")
    parser_comparar.add_argument("--head", default="HEAD")

    parser_personalizar = subparsers.add_parser(
        "personalizar", help="Configura la capa de personalizacion por proyecto"
    )
    parser_personalizar.add_argument("--proyecto", default="proyecto")
    parser_personalizar.add_argument("--repo", default=".")
    parser_personalizar.add_argument("--config", default=None)

    parser_generar = subparsers.add_parser(
        "generar", help="Genera documentos y estructuras desde plantillas"
    )
    sub_generar = parser_generar.add_subparsers(dest="accion")
    parser_generar_documento = sub_generar.add_parser(
        "documento", help="Genera un documento desde plantilla"
    )
    parser_generar_documento.add_argument("--tipo", required=True)
    parser_generar_documento.add_argument("--destino", default="docs/")
    parser_generar_documento.add_argument("--contexto", default="")

    parser_tokens = subparsers.add_parser(
        "tokens", help="Mide el ahorro de tokens de las operaciones"
    )
    parser_tokens.add_argument("--repo", default=".")
    parser_tokens.add_argument("--operacion", default="contexto")

    parser_licencia = subparsers.add_parser(
        "licencia", help="Gestiona la licencia del proyecto (presets)"
    )
    sub_licencia = parser_licencia.add_subparsers(dest="accion")
    parser_licencia_listar = sub_licencia.add_parser(
        "listar", help="Lista los presets de licencia disponibles"
    )
    parser_licencia_listar.add_argument("--repo", default=".")
    parser_licencia_aplicar = sub_licencia.add_parser(
        "aplicar", help="Aplica un preset de licencia al repositorio"
    )
    parser_licencia_aplicar.add_argument("preset", nargs="?", default=PRESET_POR_DEFECTO)
    parser_licencia_aplicar.add_argument("--repo", default=".")
    parser_licencia_aplicar.add_argument("--force", action="store_true")

    parser_estructura = subparsers.add_parser(
        "estructura", help="Estructura estandar de git y GitHub"
    )
    sub_estructura = parser_estructura.add_subparsers(dest="accion")
    parser_estructura_aplicar = sub_estructura.add_parser(
        "aplicar", help="Crea los ficheros base del repositorio"
    )
    parser_estructura_aplicar.add_argument("--repo", default=".")
    parser_estructura_aplicar.add_argument("--force", action="store_true")

    parser_adoptar = subparsers.add_parser(
        "adoptar", help="Normaliza un proyecto ya empezado hacia el estandar NORMA"
    )
    parser_adoptar.add_argument("--repo", default=".")
    parser_adoptar.add_argument("--dry-run", action="store_true")
    parser_adoptar.add_argument("--force", action="store_true")

    args = parser.parse_args(argv)

    if args.comando == "cambios":
        resultado = analyze(args.repo)
        print(emit(resultado))
        return _codigo_salida(resultado)

    if args.comando == "estado":
        resultado = estado(args.repo)
        print(emit(resultado))
        return _codigo_salida(resultado)

    if args.comando == "contexto":
        resultado = generar_contexto(args.repo)
        print(emit(resultado))
        return _codigo_salida(resultado)

    if args.comando == "verificar":
        resultado = verificar(args.repo)
        print(emit(resultado))
        return _codigo_salida(resultado)

    if args.comando == "renombrar":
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
            print(emit(resultado))
            return 1
        informe = renombrar(args.root, operaciones, dry_run=args.dry_run)
        if args.out:
            Path(args.out).write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(informe, ensure_ascii=False, indent=2))
        return 0

    if args.comando == "auditar":
        if args.area == "documentacion":
            resultado = auditar_documentacion(args.repo)
            print(emit(resultado))
            return _codigo_salida(resultado)
        if args.area == "seguridad":
            resultado = auditar_seguridad(args.repo)
            print(emit(resultado))
            return _codigo_salida(resultado)

    if args.comando == "diagnostico":
        resultado = diagnosticar(args.log)
        print(emit(resultado))
        return _codigo_salida(resultado)

    if args.comando == "pruebas":
        resultado = ejecutar_bateria(args.bateria, args.repo)
        print(emit(resultado))
        return _codigo_salida(resultado)

    if args.comando == "generar" and args.accion == "documento":
        resultado = generar_documento(args.tipo, args.destino, args.contexto)
        print(emit(resultado))
        return _codigo_salida(resultado)

    if args.comando == "preparar" and args.accion == "entrega":
        resultado = preparar_entrega(args.repo)
        print(emit(resultado))
        return _codigo_salida(resultado)

    if args.comando == "documentar":
        resultado = documentar(args.repo)
        print(emit(resultado))
        return _codigo_salida(resultado)

    if args.comando == "comparar":
        resultado = comparar(args.repo, args.base, args.head)
        print(emit(resultado))
        return _codigo_salida(resultado)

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
                print(emit(resultado))
                return 1
        resultado = personalizar(args.proyecto, args.repo, configuracion)
        print(emit(resultado))
        return _codigo_salida(resultado)

    if args.comando == "tokens":
        resultado = medir_tokens(args.repo, args.operacion)
        print(emit(resultado))
        return _codigo_salida(resultado)

    if args.comando == "licencia" and args.accion == "listar":
        resultado = listar_presets(args.repo)
        print(emit(resultado))
        return _codigo_salida(resultado)

    if args.comando == "licencia" and args.accion == "aplicar":
        resultado = aplicar_licencia(args.preset, args.repo, force=args.force)
        print(emit(resultado))
        return _codigo_salida(resultado)

    if args.comando == "estructura" and args.accion == "aplicar":
        resultado = aplicar_estructura(args.repo, force=args.force)
        print(emit(resultado))
        return _codigo_salida(resultado)

    if args.comando == "adoptar":
        resultado = adoptar(args.repo, dry_run=args.dry_run, force=args.force)
        print(emit(resultado))
        return _codigo_salida(resultado)

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
