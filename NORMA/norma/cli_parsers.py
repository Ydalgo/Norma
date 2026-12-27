# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Definicion de subparsers y argumentos CLI de NORMA."""

import argparse

from . import __version__
from .core.flujos import FLUJOS_VALIDOS
from .core.output import DETALLES_VALIDOS
from .core.preferencias import AMBITOS_VALIDOS, CLAVES_EDITABLES
from .core.versionado import NIVELES_VALIDOS
from .cli_gobernanza_json import registrar_parsers as _registrar_gobernanza_json
from .licencias import PRESET_POR_DEFECTO

MODOS = ("vibecoding", "governance")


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


def construir_parser() -> argparse.ArgumentParser:
    """Construye y devuelve el parser principal con todos los subcomandos."""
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
        "--detalle",
        choices=DETALLES_VALIDOS,
        default="completo",
        help="nivel de detalle del contenido emitido: minimo, resumen o completo",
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

    parser_doctec = subparsers.add_parser(
        "doc-tecnico", help="Genera el documento tecnico completo local oculto de GitHub"
    )
    sub_doctec = parser_doctec.add_subparsers(dest="sub")
    parser_doctec_gen = sub_doctec.add_parser(
        "generar", help="Regenera docs/DOCUMENTO_TECNICO_LOCAL.md desde el repo real"
    )
    _add_repo(parser_doctec_gen)
    parser_doctec_gen.add_argument(
        "--salida", default="docs/DOCUMENTO_TECNICO_LOCAL.md", help="ruta relativa de salida"
    )

    parser_preflight = subparsers.add_parser(
        "preflight", help="Emite contrato previo corto de reglas aplicables antes de programar"
    )
    _add_repo(parser_preflight)
    parser_preflight.add_argument("--tarea", default="", help="descripcion breve de la tarea")
    parser_preflight.add_argument(
        "--archivos", nargs="*", default=None, help="rutas previstas a crear o modificar"
    )
    parser_preflight.add_argument("--max-reglas", type=int, default=8, dest="max_reglas")
    parser_preflight.add_argument(
        "--secciones", nargs="*", default=None, help="filtra por secciones LANG-001..LANG-014"
    )

    parser_ejecutar = subparsers.add_parser("ejecutar", help="Ejecuta un flujo determinista (DAG)")
    _add_repo(parser_ejecutar)
    parser_ejecutar.add_argument("--flujo", choices=FLUJOS_VALIDOS, default="cambios", help="flujo DAG")

    parser_resultados = subparsers.add_parser("resultados", help="Consulta ejecuciones en .norma/runs.jsonl")
    parser_resultados.add_argument("run_id", nargs="?", default="", help="ID (o prefijo único) del run")
    parser_resultados.add_argument("--limit", type=int, default=20, help="máximo de runs al listar")
    parser_resultados.add_argument("--incidencia", default=None, help="filtra por ID de incidencia")
    parser_resultados.add_argument("--verificar-cadena", action="store_true", help="verifica cadena SHA-256 local")
    _add_repo(parser_resultados)
    _registrar_gobernanza_json(subparsers, _add_repo)

    return parser
