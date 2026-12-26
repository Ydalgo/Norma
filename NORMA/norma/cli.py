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


def _resultado_actualizacion(info: dict) -> dict:
    """Convierte la salida del actualizador al contrato comun norma/v1."""
    incidencias = []
    faltantes = list(info.get("pilares_faltantes") or [])
    pendientes = list(info.get("integraciones_pendientes") or [])
    errores = 0
    for nombre, datos in (info.get("pilares") or {}).items():
        if not datos.get("ok", True):
            errores += 1
            incidencias.append(
                {
                    "identificador": "ACT-001",
                    "tipo": "actualizacion",
                    "severidad": "error",
                    "referencia": nombre,
                    "detalle": str(datos.get("error") or datos.get("estado") or "fallo del pilar"),
                }
            )
        elif not datos.get("instalada"):
            incidencias.append(
                {
                    "identificador": "ACT-002",
                    "tipo": "actualizacion",
                    "severidad": "advertencia",
                    "referencia": nombre,
                    "detalle": f"pilar no instalado en PATH (estado: {datos.get('estado')})",
                }
            )
    for item in info.get("integraciones") or []:
        if item.get("accion") == "error":
            errores += 1
            incidencias.append(
                {
                    "identificador": "ACT-003",
                    "tipo": "actualizacion",
                    "severidad": "error",
                    "referencia": item.get("agente", "agente"),
                    "detalle": str(item.get("error") or "no se pudo integrar la regla de NORMA"),
                }
            )
        elif item.get("detectado") and not item.get("al_dia"):
            incidencias.append(
                {
                    "identificador": "ACT-004",
                    "tipo": "actualizacion",
                    "severidad": "advertencia",
                    "referencia": item.get("agente", "agente"),
                    "detalle": "regla de uso obligatorio de NORMA pendiente de instalar o actualizar",
                }
            )
    git_info = info.get("git") or {}
    if not git_info.get("ok", True) and not git_info.get("skipped"):
        errores += 1
        incidencias.append(
            {
                "identificador": "ACT-005",
                "tipo": "actualizacion",
                "severidad": "error",
                "referencia": "git",
                "detalle": str(git_info.get("error") or "no se pudo actualizar el repositorio"),
            }
        )
    reinst_info = info.get("reinstalacion") or {}
    if not reinst_info.get("ok", True) and not reinst_info.get("skipped"):
        errores += 1
        incidencias.append(
            {
                "identificador": "ACT-006",
                "tipo": "actualizacion",
                "severidad": "error",
                "referencia": "paquete",
                "detalle": str(
                    reinst_info.get("error") or "no se pudo reinstalar el paquete global"
                ),
            }
        )

    verificados = (
        (0 if git_info.get("skipped") else 1)
        + (0 if reinst_info.get("skipped") else 1)
        + len(info.get("pilares") or {})
        + len(info.get("integraciones") or [])
    )
    advertencias = len([i for i in incidencias if i["severidad"] == "advertencia"])
    estado = "error" if errores else ("incidencias" if advertencias else "ok")
    return build_result(
        tipo="actualizacion",
        estado=estado,
        resumen={
            "verificados": max(verificados, 1),
            "superados": max(verificados - errores - advertencias, 0),
            "fallidos": errores,
            "advertencias": advertencias,
        },
        incidencias=incidencias,
        evidencia=info,
    )


def _resultado_setup(info: dict) -> dict:
    """Convierte la salida de `norma setup` al contrato comun norma/v1."""
    incidencias = []
    errores = 0
    inst = info.get("instalacion") or {}
    if not inst.get("ok", True) and not inst.get("skipped"):
        errores += 1
        incidencias.append(
            {
                "identificador": "SET-001",
                "tipo": "configuracion",
                "severidad": "error",
                "referencia": "paquete",
                "detalle": str(inst.get("error") or "no se pudo instalar el paquete global"),
            }
        )
    for item in info.get("integraciones") or []:
        if item.get("accion") == "error":
            errores += 1
            incidencias.append(
                {
                    "identificador": "SET-002",
                    "tipo": "configuracion",
                    "severidad": "error",
                    "referencia": item.get("agente", "agente"),
                    "detalle": str(item.get("error") or "no se pudo integrar la regla"),
                }
            )
    verificados = (0 if inst.get("skipped") else 1) + len(info.get("integraciones") or [])
    estado = "error" if errores else "ok"
    return build_result(
        tipo="configuracion",
        estado=estado,
        resumen={
            "verificados": max(verificados, 1),
            "superados": max(verificados - errores, 0),
            "fallidos": errores,
            "advertencias": 0,
        },
        incidencias=incidencias,
        evidencia=info,
    )


def _resultado_desinstalacion(info: dict) -> dict:
    """Convierte la salida de `norma uninstall` al contrato comun norma/v1."""
    incidencias = []
    errores = 0
    for item in info.get("integraciones") or []:
        if item.get("accion") == "error":
            errores += 1
            incidencias.append(
                {
                    "identificador": "UNI-001",
                    "tipo": "desinstalacion",
                    "severidad": "error",
                    "referencia": item.get("agente", "agente"),
                    "detalle": str(item.get("error") or "no se pudo eliminar la integracion"),
                }
            )
    for clave, codigo in (("puntero", "UNI-002"), ("datos", "UNI-003"), ("paquete", "UNI-004")):
        bloque = info.get(clave) or {}
        if bloque.get("accion") == "error":
            errores += 1
            incidencias.append(
                {
                    "identificador": codigo,
                    "tipo": "desinstalacion",
                    "severidad": "error",
                    "referencia": clave,
                    "detalle": str(bloque.get("error") or f"error al limpiar {clave}"),
                }
            )
    verificados = (
        len(info.get("integraciones") or [])
        + 2
        + (0 if (info.get("paquete") or {}).get("skipped") else 1)
    )
    estado = "error" if errores else "ok"
    return build_result(
        tipo="desinstalacion",
        estado=estado,
        resumen={
            "verificados": max(verificados, 1),
            "superados": max(verificados - errores, 0),
            "fallidos": errores,
            "advertencias": 0,
        },
        incidencias=incidencias,
        evidencia=info,
    )


def _resultado_integracion(integraciones: list, check_only: bool) -> dict:
    """Convierte la sincronizacion de integraciones al contrato norma/v1."""
    incidencias = []
    fallidos = 0
    advertencias = 0
    superados = 0
    for item in integraciones:
        if item.get("accion") == "error":
            fallidos += 1
            incidencias.append(
                {
                    "identificador": "INT-001",
                    "tipo": "integracion",
                    "severidad": "error",
                    "referencia": item.get("agente", "agente"),
                    "detalle": str(item.get("error") or "no se pudo escribir la regla"),
                }
            )
            continue
        if item.get("detectado") and item.get("al_dia"):
            superados += 1
            continue
        if item.get("detectado"):
            advertencias += 1
            incidencias.append(
                {
                    "identificador": "INT-002",
                    "tipo": "integracion",
                    "severidad": "advertencia",
                    "referencia": item.get("agente", "agente"),
                    "detalle": (
                        "regla de uso obligatorio pendiente (check)"
                        if check_only
                        else "regla de uso obligatorio no instalada"
                    ),
                }
            )
    estado = "error" if fallidos else ("incidencias" if advertencias else "ok")
    return build_result(
        tipo="integracion",
        estado=estado,
        resumen={
            "verificados": max(len(integraciones), 1),
            "superados": superados,
            "fallidos": fallidos,
            "advertencias": advertencias,
        },
        incidencias=incidencias,
        evidencia={"check_only": check_only, "integraciones": integraciones},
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

    parser = argparse.ArgumentParser(prog="norma")
    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
        help="muestra la version de norma y sale",
    )
    parser.add_argument(
        "--modo",
        choices=MODOS,
        default="vibecoding",
        help="modo operativo: vibecoding u governance",
    )
    parser.add_argument(
        "--compact",
        action="store_true",
        help="emite JSON compacto en una sola linea para ahorro maximo de tokens",
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="emite JSON indentado para lectura humana",
    )
    parser.add_argument(
        "--envelope",
        action="store_true",
        help="fuerza el sobre norma/v1 (activo por defecto)",
    )
    parser.add_argument(
        "--repo",
        default=".",
        help="repositorio objetivo global para los subcomandos",
    )
    subparsers = parser.add_subparsers(dest="comando")

    parser_version = subparsers.add_parser(
        "version", help="Muestra la version y disponibilidad del ecosistema"
    )
    _add_repo(parser_version)

    parser_versionar = subparsers.add_parser(
        "versionar",
        help="Incrementa o comprueba la version X.Y.Z (arrastre 0-99 por defecto)",
    )
    parser_versionar.add_argument(
        "nivel",
        nargs="?",
        choices=NIVELES_VALIDOS,
        default="parche",
        help="nivel a incrementar: parche (commit), menor (cambio grande) o mayor",
    )
    parser_versionar.add_argument(
        "--dry-run", action="store_true", help="calcula la nueva version sin escribir archivos"
    )
    parser_versionar.add_argument(
        "--comprobar", action="store_true", help="solo valida formato X.Y.Z y sincronizacion"
    )
    _add_repo(parser_versionar)

    parser_doctor = subparsers.add_parser(
        "doctor", help="Diagnostica Python, .norma/, migraciones y herramientas"
    )
    _add_repo(parser_doctor)

    parser_setup = subparsers.add_parser(
        "setup",
        help="Guarda project_root, instala el paquete global no-editable e integra agentes",
    )
    parser_setup.add_argument(
        "--project-root",
        default=None,
        help="Ruta al clon origen de NORMA (por defecto --repo si es valido)",
    )
    parser_setup.add_argument(
        "--no-install", action="store_true", help="No instala el paquete global"
    )
    parser_setup.add_argument(
        "--no-integrations", action="store_true", help="No sincroniza integraciones en agentes"
    )
    parser_setup.add_argument(
        "--home", default=None, help="Home alternativo (pruebas/entornos aislados)"
    )
    _add_repo(parser_setup)

    parser_update = subparsers.add_parser(
        "update", help="Comprueba o actualiza NORMA, sus pilares e integra agentes"
    )
    parser_update.add_argument("--check", action="store_true", help="Solo comprueba, sin modificar")
    parser_update.add_argument("--no-pull", action="store_true", help="No ejecuta git pull")
    parser_update.add_argument(
        "--no-reinstall",
        action="store_true",
        help="No reinstala el paquete global tras git pull",
    )
    parser_update.add_argument(
        "--save-root",
        action="store_true",
        help="Guarda --repo como puntero al clon origen de NORMA",
    )
    parser_update.add_argument(
        "--no-integrations", action="store_true", help="No sincroniza integraciones en agentes"
    )
    parser_update.add_argument(
        "--install-missing", action="store_true", help="Clona e instala pilares ausentes"
    )
    parser_update.add_argument(
        "--sync-ecosystem", action="store_true", help="Actualiza repositorios de pilares existentes"
    )
    parser_update.add_argument("--tools-dir", default=None, help="Carpeta de pilares del ecosistema")
    _add_repo(parser_update)

    parser_uninstall = subparsers.add_parser(
        "uninstall",
        help="Elimina el paquete global e integraciones gestionadas (preserva datos salvo --purge)",
    )
    parser_uninstall.add_argument(
        "--check", action="store_true", help="Solo muestra que se eliminaria, sin borrar"
    )
    parser_uninstall.add_argument(
        "--dry-run", action="store_true", help="Alias de --check: no borra ni ejecuta pip uninstall"
    )
    parser_uninstall.add_argument(
        "--no-integrations", action="store_true", help="No elimina integraciones en agentes"
    )
    parser_uninstall.add_argument(
        "--no-package", action="store_true", help="No desinstala el paquete Python global"
    )
    parser_uninstall.add_argument(
        "--keep-package", action="store_true", help="Alias de --no-package: conserva el paquete global"
    )
    parser_uninstall.add_argument(
        "--purge", action="store_true", help="Elimina tambien la carpeta de datos global (~/.norma)"
    )
    parser_uninstall.add_argument(
        "--home", default=None, help="Home alternativo (pruebas/entornos aislados)"
    )
    _add_repo(parser_uninstall)

    parser_integrar = subparsers.add_parser(
        "integrar", help="Instala la regla de uso obligatorio de NORMA en agentes detectados"
    )
    parser_integrar.add_argument("--check", action="store_true", help="Solo comprueba, sin escribir")
    parser_integrar.add_argument(
        "--save-root", action="store_true", help="Guarda --repo como puntero al clon origen de NORMA"
    )
    parser_integrar.add_argument("--home", default=None, help="Home alternativo (pruebas/entornos aislados)")
    _add_repo(parser_integrar)

    parser_cambios = subparsers.add_parser(
        "cambios", help="Analiza los cambios con git y emite el esquema v1"
    )
    _add_repo(parser_cambios)

    parser_estado = subparsers.add_parser(
        "estado", help="Reporta el estado del repositorio"
    )
    _add_repo(parser_estado)

    parser_renombrar = subparsers.add_parser(
        "renombrar", help="Renombra rutas de forma masiva y recodifica referencias"
    )
    parser_renombrar.add_argument("--map", required=True, help="JSON con operaciones {anterior, nuevo}")
    parser_renombrar.add_argument("--root", default=argparse.SUPPRESS)
    _add_repo(parser_renombrar)
    parser_renombrar.add_argument("--dry-run", action="store_true")
    parser_renombrar.add_argument("--out", default=None)

    parser_contexto = subparsers.add_parser(
        "contexto", help="Genera contexto resumido del proyecto"
    )
    _add_repo(parser_contexto)

    parser_verificar = subparsers.add_parser(
        "verificar", help="Verifica los cambios y emite el veredicto (esquema v1)"
    )
    _add_repo(parser_verificar)

    parser_auditar = subparsers.add_parser(
        "auditar", help="Auditar documentos, seguridad y codigo"
    )
    sub_auditar = parser_auditar.add_subparsers(dest="area")
    parser_auditar_documentacion = sub_auditar.add_parser(
        "documentacion", help="Auditar integridad documental"
    )
    _add_repo(parser_auditar_documentacion)

    parser_auditar_seguridad = sub_auditar.add_parser(
        "seguridad", help="Auditar seguridad"
    )
    _add_repo(parser_auditar_seguridad)

    parser_auditar_codigo = sub_auditar.add_parser(
        "codigo", help="Auditar duplicacion entre ficheros (fuente unica)"
    )
    _add_repo(parser_auditar_codigo)

    parser_auditar_arquitectura = sub_auditar.add_parser(
        "arquitectura", help="Auditar modularidad, trinquete de deuda, ciclos y tests"
    )
    parser_auditar_arquitectura.add_argument(
        "--generar-baseline",
        action="store_true",
        help="crea o encoge .norma/baseline_arquitectura.json (nunca permite crecer deuda)",
    )
    _add_repo(parser_auditar_arquitectura)

    parser_diagnostico = subparsers.add_parser(
        "diagnostico", help="Analizar errores y logs"
    )
    parser_diagnostico.add_argument("--log", required=True)
    _add_repo(parser_diagnostico)

    parser_pruebas = subparsers.add_parser(
        "pruebas", help="Ejecuta baterias predefinidas"
    )
    parser_pruebas.add_argument("--bateria", required=True)
    _add_repo(parser_pruebas)

    parser_preparar = subparsers.add_parser(
        "preparar", help="Prepara la entrega de cambios verificados"
    )
    sub_preparar = parser_preparar.add_subparsers(dest="accion")
    parser_preparar_entrega = sub_preparar.add_parser(
        "entrega", help="Ejecuta el gate de entrega"
    )
    _add_repo(parser_preparar_entrega)

    parser_documentar = subparsers.add_parser(
        "documentar", help="Genera o audita la documentacion del proyecto"
    )
    _add_repo(parser_documentar)

    parser_comparar = subparsers.add_parser(
        "comparar", help="Compara cambios entre dos puntos del repositorio"
    )
    _add_repo(parser_comparar)
    parser_comparar.add_argument("--base", default="HEAD")
    parser_comparar.add_argument("--head", default="HEAD")

    parser_personalizar = subparsers.add_parser(
        "personalizar", help="Configura la capa de personalizacion por proyecto"
    )
    parser_personalizar.add_argument("--proyecto", default="proyecto")
    _add_repo(parser_personalizar)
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
    _add_repo(parser_generar_documento)

    parser_tokens = subparsers.add_parser(
        "tokens", help="Mide el ahorro de tokens de las operaciones"
    )
    _add_repo(parser_tokens)
    parser_tokens.add_argument("--operacion", default="contexto")

    parser_beneficios = subparsers.add_parser(
        "beneficios",
        help="Resume beneficios (fallos, advertencias, reglas) frente al coste (tokens/tiempo)",
    )
    _add_repo(parser_beneficios)
    parser_beneficios.add_argument("--dias", type=int, default=None, help="Filtra ultimos N dias")
    parser_beneficios.add_argument("--proyecto", default=None, help="Filtra por nombre de proyecto")
    parser_beneficios.add_argument(
        "--global",
        dest="solo_global",
        action="store_true",
        help="Usa solo metricas globales (sin respaldo de .norma/runs.jsonl)",
    )

    parser_jobs = subparsers.add_parser(
        "jobs",
        help="Gestiona jobs asincronos no bloqueantes (--async) e inbox de resultados",
    )
    sub_jobs = parser_jobs.add_subparsers(dest="accion_jobs")
    p_jobs_listar = sub_jobs.add_parser("listar", help="Lista jobs recientes")
    p_jobs_listar.add_argument("--limit", type=int, default=20)
    _add_repo(p_jobs_listar)
    p_jobs_ver = sub_jobs.add_parser("ver", help="Muestra el estado y resultado de un job")
    p_jobs_ver.add_argument("job_id")
    _add_repo(p_jobs_ver)
    p_jobs_inbox = sub_jobs.add_parser("inbox", help="Recoge avisos de jobs terminados")
    p_jobs_inbox.add_argument("--clean", action="store_true", help="Limpia el inbox tras leer")
    _add_repo(p_jobs_inbox)
    _add_repo(parser_jobs)

    parser_licencia = subparsers.add_parser(
        "licencia", help="Gestiona la licencia del proyecto (presets)"
    )
    sub_licencia = parser_licencia.add_subparsers(dest="accion")
    parser_licencia_listar = sub_licencia.add_parser(
        "listar", help="Lista los presets de licencia disponibles"
    )
    _add_repo(parser_licencia_listar)
    parser_licencia_aplicar = sub_licencia.add_parser(
        "aplicar", help="Aplica un preset de licencia al repositorio"
    )
    parser_licencia_aplicar.add_argument("preset", nargs="?", default=PRESET_POR_DEFECTO)
    _add_repo(parser_licencia_aplicar)
    parser_licencia_aplicar.add_argument("--force", action="store_true")

    parser_estructura = subparsers.add_parser(
        "estructura", help="Estructura estandar de git y GitHub"
    )
    sub_estructura = parser_estructura.add_subparsers(dest="accion")
    parser_estructura_aplicar = sub_estructura.add_parser(
        "aplicar", help="Crea los ficheros base del repositorio"
    )
    _add_repo(parser_estructura_aplicar)
    parser_estructura_aplicar.add_argument("--force", action="store_true")

    parser_adoptar = subparsers.add_parser(
        "adoptar", help="Normaliza un proyecto ya empezado hacia el estandar NORMA"
    )
    _add_repo(parser_adoptar)
    parser_adoptar.add_argument("--dry-run", action="store_true")
    parser_adoptar.add_argument("--force", action="store_true")
    parser_adoptar.add_argument(
        "--detallado", action="store_true", help="Incluye el listado completo del plan"
    )

    parser_preferencias = subparsers.add_parser(
        "preferencias",
        help="Gestiona preferencias editables (idioma, pais, licencia, autor, puerto)",
    )
    sub_preferencias = parser_preferencias.add_subparsers(dest="accion")
    parser_pref_mostrar = sub_preferencias.add_parser(
        "mostrar", help="Muestra las preferencias efectivas o de un ambito"
    )
    parser_pref_mostrar.add_argument(
        "--ambito", choices=("efectivo", *AMBITOS_VALIDOS), default="efectivo"
    )
    _add_repo(parser_pref_mostrar)
    parser_pref_init = sub_preferencias.add_parser(
        "init", help="Crea preferencias.json editable con los valores por defecto"
    )
    parser_pref_init.add_argument("--ambito", choices=AMBITOS_VALIDOS, default="proyecto")
    parser_pref_init.add_argument("--force", action="store_true")
    _add_repo(parser_pref_init)
    parser_pref_fijar = sub_preferencias.add_parser(
        "fijar", help="Cambia una preferencia concreta en preferencias.json"
    )
    parser_pref_fijar.add_argument("--clave", required=True, choices=CLAVES_EDITABLES)
    parser_pref_fijar.add_argument("--valor", required=True)
    parser_pref_fijar.add_argument("--ambito", choices=AMBITOS_VALIDOS, default="proyecto")
    _add_repo(parser_pref_fijar)
    parser_pref_reset = sub_preferencias.add_parser(
        "restablecer", help="Restablece preferencias.json a los valores por defecto"
    )
    parser_pref_reset.add_argument("--ambito", choices=AMBITOS_VALIDOS, default="proyecto")
    _add_repo(parser_pref_reset)

    parser_puerto = subparsers.add_parser(
        "puerto", help="Resuelve un puerto local libre respetando preferencias"
    )
    sub_puerto = parser_puerto.add_subparsers(dest="accion")
    parser_puerto_resolver = sub_puerto.add_parser(
        "resolver", help="Devuelve el puerto preferido si esta libre u otro libre"
    )
    parser_puerto_resolver.add_argument("--preferido", type=int, default=None)
    parser_puerto_resolver.add_argument("--host", default="127.0.0.1")
    _add_repo(parser_puerto_resolver)

    parser_sello = subparsers.add_parser(
        "sello",
        help="Genera y verifica sellos de integridad y procedencia (sello/v1)",
    )
    sub_sello = parser_sello.add_subparsers(dest="accion")
    parser_sello_generar = sub_sello.add_parser(
        "generar", help="Genera el manifiesto sello/v1 del repositorio"
    )
    parser_sello_generar.add_argument("--salida", default=None, help="Ruta de salida del manifiesto JSON")
    _add_repo(parser_sello_generar)
    parser_sello_verificar = sub_sello.add_parser(
        "verificar", help="Verifica integridad, deriva y firma opcional del sello"
    )
    parser_sello_verificar.add_argument("--archivo", default=None, help="Ruta del manifiesto JSON a verificar")
    _add_repo(parser_sello_verificar)

    parser_sbom = subparsers.add_parser(
        "sbom",
        help="Genera y comprueba el SBOM SPDX 2.3 del proyecto (SEC-SUP-001/002/003)",
    )
    sub_sbom = parser_sbom.add_subparsers(dest="accion")
    parser_sbom_generar = sub_sbom.add_parser(
        "generar", help="Genera o actualiza el SBOM SPDX 2.3 del proyecto"
    )
    parser_sbom_generar.add_argument(
        "--salida", default=None, help="Ruta del SBOM relativa a la raiz del proyecto"
    )
    _add_repo(parser_sbom_generar)
    parser_sbom_comprobar = sub_sbom.add_parser(
        "comprobar", help="Compara el SBOM versionado con el generado en memoria"
    )
    parser_sbom_comprobar.add_argument(
        "--salida", default=None, help="Ruta del SBOM relativa a la raiz del proyecto"
    )
    _add_repo(parser_sbom_comprobar)

    parser_roadmap = subparsers.add_parser(
        "roadmap", help="Sincroniza docs/ROADMAP.md y CHANGELOG.md desde la base de datos"
    )
    sub_roadmap = parser_roadmap.add_subparsers(dest="sub")
    parser_roadmap_sync = sub_roadmap.add_parser(
        "sync", help="Sincroniza artefactos (o verifica con --check-only)"
    )
    _add_repo(parser_roadmap_sync)
    parser_roadmap_sync.add_argument("--check-only", action="store_true", help="Solo verifica, no modifica")

    parser_normativa = subparsers.add_parser(
        "normativa", help="Gestiona y comprueba fuentes normativas (TTL 24h) en BD SQLite"
    )
    sub_normativa = parser_normativa.add_subparsers(dest="sub")
    sub_normativa.add_parser("listar", help="Lista las fuentes normativas registradas")
    parser_norm_check = sub_normativa.add_parser(
        "comprobar", help="Comprueba cambios en fuentes activas (cada 24h salvo --forzar)"
    )
    parser_norm_check.add_argument("--forzar", action="store_true", help="Ignora la ventana de 24h")
    parser_norm_add = sub_normativa.add_parser("agregar", help="Agrega o reemplaza una fuente normativa")
    parser_norm_add.add_argument("--id", required=True, dest="fuente_id")
    parser_norm_add.add_argument("--nombre", required=True)
    parser_norm_add.add_argument("--url", required=True)
    parser_norm_add.add_argument("--jurisdiccion", default="EU")
    parser_norm_add.add_argument("--notas", default="")
    parser_norm_on = sub_normativa.add_parser("activar", help="Activa una fuente normativa")
    parser_norm_on.add_argument("--id", required=True, dest="fuente_id")
    parser_norm_off = sub_normativa.add_parser("desactivar", help="Desactiva una fuente normativa")
    parser_norm_off.add_argument("--id", required=True, dest="fuente_id")
    parser_norm_adapt = sub_normativa.add_parser("marcar-adaptada", help="Marca el hash detectado como adaptado")
    parser_norm_adapt.add_argument("--id", required=True, dest="fuente_id")
    parser_norm_adapt.add_argument("--hash", default=None, dest="hash_valor")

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
