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


from .cli_handlers import despachar_comando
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

    codigo = despachar_comando(args, repo, compact, pretty, _salida)
    if codigo is not None:
        return codigo

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
