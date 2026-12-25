# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Version, diagnostico de salud y contrato comun `norma/v1` del ecosistema."""

from __future__ import annotations

import json
import platform
from pathlib import Path
from typing import Any

from . import __version__
from .actualizador import info_instalacion, resolver_raiz_proyecto
from .core.output import build_result
from .dependencias import (
    APP_SLUG,
    PYTHON_MINIMO_TEXTO,
    SCHEMA,
    directorio_datos_usuario,
    disponibilidad_herramientas,
    es_archivo_seguro,
    es_dir_seguro,
    es_escribible,
    python_ok,
    python_version,
    ruta_capa_norma,
    ruta_config,
    ruta_config_usuario,
    ruta_db_global_defecto,
    ruta_db_proyecto,
    ruta_runs,
)
from .persistence.migrations import get_migration_status_readonly

SCHEMA_ECOSISTEMA = SCHEMA


def obtener_version_info(repo: str = ".") -> dict:
    """Resultado `norma version`: version, Python, plataforma y ecosistema."""
    herramientas = disponibilidad_herramientas()
    ecosistema = {nombre: datos["disponible"] for nombre, datos in herramientas.items()}
    root = Path(repo).resolve()
    return build_result(
        tipo="version",
        estado="ok",
        resumen={
            "verificados": 1,
            "superados": 1,
            "fallidos": 0,
            "advertencias": 0,
        },
        incidencias=[],
        evidencia={
            "tool": APP_SLUG,
            "version": __version__,
            "schema": SCHEMA_ECOSISTEMA,
            "python": python_version(),
            "plataforma": platform.system(),
            "repo": str(root),
            "ecosistema": ecosistema,
            "herramientas": herramientas,
        },
    )


def diagnosticar_entorno(repo: str = ".") -> dict:
    """Resultado `norma doctor`: salud local, .norma/, migraciones y pilares.

    Es una inspeccion de solo lectura: no crea `.norma/` ni inicializa o migra
    bases de datos SQLite.
    """
    root = Path(repo).resolve()
    repo_existe = es_dir_seguro(root)
    capa = ruta_capa_norma(root)
    capa_existe = es_dir_seguro(capa)
    config_path = ruta_config(root)
    db_path = ruta_db_proyecto(root)
    runs_path = ruta_runs(root)

    escritura_base = capa if capa_existe else root
    escribible = repo_existe and es_escribible(escritura_base)

    migraciones = {
        "project": get_migration_status_readonly(db_path, "project"),
        "global": get_migration_status_readonly(ruta_db_global_defecto(), "global"),
    }

    herramientas = disponibilidad_herramientas()
    ecosistema = {nombre: datos["disponible"] for nombre, datos in herramientas.items()}
    python_valido = python_ok()

    try:
        from .actualizador import detectar_integraciones_locales

        integraciones = detectar_integraciones_locales()
    except Exception:
        integraciones = []

    incidencias: list[dict[str, Any]] = []
    recomendaciones: list[str] = []

    if not repo_existe:
        incidencias.append(
            {
                "identificador": "ECO-001",
                "tipo": "doctor",
                "severidad": "error",
                "referencia": str(root),
                "detalle": "repositorio no encontrado",
            }
        )

    if not python_valido:
        incidencias.append(
            {
                "identificador": "ECO-002",
                "tipo": "doctor",
                "severidad": "error",
                "referencia": "python",
                "detalle": (
                    f"Python {python_version()} no cumple el minimo "
                    f"{PYTHON_MINIMO_TEXTO}"
                ),
            }
        )
        recomendaciones.append(
            f"Actualiza Python a {PYTHON_MINIMO_TEXTO} o superior."
        )

    for nombre in ("project", "global"):
        estado_mig = migraciones.get(nombre, {})
        if estado_mig.get("error"):
            incidencias.append(
                {
                    "identificador": "ECO-003",
                    "tipo": "doctor",
                    "severidad": "error",
                    "referencia": estado_mig.get("db", nombre),
                    "detalle": f"no se pudo inspeccionar la base de datos: {estado_mig['error']}",
                }
            )
        elif estado_mig.get("exists") and estado_mig.get("pending", 0) > 0:
            incidencias.append(
                {
                    "identificador": "ECO-004",
                    "tipo": "doctor",
                    "severidad": "advertencia",
                    "referencia": estado_mig.get("db", nombre),
                    "detalle": (
                        f"migraciones pendientes ({nombre}): "
                        f"{estado_mig.get('current_version', 0)}/"
                        f"{estado_mig.get('latest_version', 0)}"
                    ),
                }
            )
            recomendaciones.append(
                "Ejecuta una accion que inicialice la base de datos para aplicar "
                f"las migraciones pendientes ({nombre})."
            )

    config_valida = False
    if capa_existe and es_archivo_seguro(config_path):
        try:
            contenido = config_path.read_text(encoding="utf-8")
            config_valida = isinstance(json.loads(contenido), dict)
        except (OSError, ValueError):
            config_valida = False

    if not capa_existe:
        recomendaciones.append(
            "Aun no existe .norma/: se creara al configurar o ejecutar acciones que registran estado."
        )
    elif not escribible:
        recomendaciones.append(f"Verifica permisos de escritura en '{escritura_base}'.")

    agentes_pendientes = [
        item["agente"]
        for item in integraciones
        if item.get("detectado") and not item.get("al_dia")
    ]
    if agentes_pendientes:
        recomendaciones.append(
            "Ejecuta `norma integrar` para instalar la regla de uso obligatorio de "
            f"NORMA en: {', '.join(agentes_pendientes)}."
        )

    if not herramientas.get("git", {}).get("disponible"):
        recomendaciones.append("Instala o agrega 'git' al PATH para analizar cambios y estado.")
    if not herramientas.get("gt", {}).get("disponible"):
        recomendaciones.append(
            "Instala o agrega 'gt' al PATH para delegar medicion/ahorro de tokens."
        )
    if not herramientas.get("gtm", {}).get("disponible"):
        recomendaciones.append(
            "Instala o agrega 'gtm' al PATH para delegar autenticacion y operaciones Git/GitHub."
        )

    errores = [i for i in incidencias if i["severidad"] == "error"]
    advertencias = [i for i in incidencias if i["severidad"] == "advertencia"]
    fallidos = 1 if errores else 0
    if fallidos:
        estado = "error"
    elif incidencias:
        estado = "incidencias"
    else:
        estado = "ok"

    checks = (
        python_valido,
        repo_existe,
        escribible if repo_existe else False,
        (not migraciones["project"].get("exists")) or bool(migraciones["project"].get("up_to_date")),
        bool(herramientas.get("git", {}).get("disponible")),
        bool(herramientas.get("gt", {}).get("disponible")),
        bool(herramientas.get("gtm", {}).get("disponible")),
    )
    verificados = len(checks)
    superados = sum(1 for check in checks if check)

    return build_result(
        tipo="doctor",
        estado=estado,
        resumen={
            "verificados": verificados,
            "superados": superados,
            "fallidos": fallidos,
            "advertencias": len(advertencias),
        },
        incidencias=incidencias,
        evidencia={
            "tool": APP_SLUG,
            "version": __version__,
            "schema": SCHEMA_ECOSISTEMA,
            "python": python_version(),
            "python_minimo": PYTHON_MINIMO_TEXTO,
            "python_ok": python_valido,
            "plataforma": platform.system(),
            "repo": str(root),
            "project_root": str(resolver_raiz_proyecto()[0]),
            "project_root_origen": resolver_raiz_proyecto()[1],
            "instalacion": info_instalacion(),
            "rutas": {
                "config_usuario": str(ruta_config_usuario()),
                "config_existe": es_archivo_seguro(ruta_config_usuario()),
                "datos_usuario": str(directorio_datos_usuario()),
                "datos_existe": es_dir_seguro(directorio_datos_usuario()),
                "datos_escribible": es_escribible(directorio_datos_usuario())
                if es_dir_seguro(directorio_datos_usuario())
                else es_escribible(directorio_datos_usuario().parent),
                "db_global": str(ruta_db_global_defecto()),
                "db_global_existe": es_archivo_seguro(ruta_db_global_defecto()),
            },
            "norma_dir": {
                "ruta": str(capa),
                "existe": capa_existe,
                "config_existe": es_archivo_seguro(config_path),
                "config_valida": config_valida,
                "db_existe": es_archivo_seguro(db_path),
                "runs_existe": es_archivo_seguro(runs_path),
                "escribible": escribible,
            },
            "migraciones": migraciones,
            "herramientas": herramientas,
            "ecosistema": ecosistema,
            "integraciones": integraciones,
            "recomendaciones": recomendaciones,
        },
    )
