# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

from __future__ import annotations

import sys
import time
from dataclasses import dataclass

from .actualizador import (
    auto_sincronizar_integraciones_si_procede,
    ejecutar_auto_update_ttl,
)
from .cli_formatos import (  # noqa: F401 - reexportado por compatibilidad
    _resultado_actualizacion,
    _resultado_desinstalacion,
    _resultado_integracion,
    _resultado_setup,
)
from .cli_handlers import despachar_comando
from .cli_parsers import MODOS, _add_repo, construir_parser  # noqa: F401 - reexportado por compatibilidad
from .core.jobs import crear_job, ejecutar_worker_job, lanzar_worker_desacoplado
from .core.metricas import registrar_metrica_raw
from .core.output import aplicar_detalle, compactar, emit, inyectar_run_id
from .core.runs import registrar_run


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


@dataclass(frozen=True)
class ContextoSalida:
    """Contexto inmutable de emision CLI (sin estado global mutable, AUD-009)."""

    detalle: str = "completo"
    inicio_ns: int | None = None


def _salida(
    resultado: dict,
    modo: str,
    repo=None,
    compact: bool = False,
    pretty: bool = False,
    *,
    contexto: ContextoSalida | None = None,
) -> int:
    """Emite el resultado, compacta en vibecoding, inyecta run_id y registra metrica raw."""
    ctx = contexto or ContextoSalida()
    resultado_completo = resultado
    exit_code = _codigo_salida(resultado_completo)
    run_id = registrar_run(repo, resultado_completo, exit_code=exit_code) if repo else None
    if modo == "vibecoding":
        resultado = compactar(
            resultado,
            deduplicar_ejemplos=True,
            omitir_incidencias_en_resumen=(ctx.detalle != "minimo"),
            compactar_evidencia=True,
        )
    resultado_emitido = inyectar_run_id(aplicar_detalle(resultado, ctx.detalle), run_id)
    if pretty:
        texto = emit(resultado_emitido, pretty=True)
    elif compact or modo == "vibecoding":
        texto = emit(resultado_emitido, compact=True)
    else:
        texto = emit(resultado_emitido, pretty=True)
    bytes_salida = len(texto.encode("utf-8"))
    exit_code = _codigo_salida(resultado_emitido)
    duracion_ms = None
    if ctx.inicio_ns is not None:
        duracion_ms = max(0, int((time.perf_counter_ns() - ctx.inicio_ns) / 1_000_000))
    if resultado_emitido.get("tipo") != "beneficios":
        registrar_metrica_raw(
            resultado_emitido,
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
    inicio_ns = time.perf_counter_ns()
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
    ctx_salida = ContextoSalida(
        detalle=str(getattr(args, "detalle", "completo") or "completo"),
        inicio_ns=inicio_ns,
    )

    if args.comando not in ("version", "doctor", "setup", "update", "uninstall", "integrar", "jobs"):
        try:
            auto_sincronizar_integraciones_si_procede()
            ejecutar_auto_update_ttl()
        except Exception:
            pass

    def _emitir_con_ctx(resultado, modo, repo_arg=None, compact=False, pretty=False):
        return _salida(resultado, modo, repo_arg, compact=compact, pretty=pretty, contexto=ctx_salida)

    codigo = despachar_comando(args, repo, compact, pretty, _emitir_con_ctx)
    if codigo is not None:
        return codigo

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
