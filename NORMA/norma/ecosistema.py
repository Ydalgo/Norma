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


def _evaluar_migraciones(migraciones: dict[str, dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
    """Traduce el estado de migraciones de proyecto y global a incidencias y consejos."""
    incidencias: list[dict[str, Any]] = []
    recomendaciones: list[str] = []
    for nombre in ("project", "global"):
        estado_mig = migraciones.get(nombre, {})
        if estado_mig.get("error"):
            err_txt = str(estado_mig["error"]).lower()
            es_bloqueo_global = nombre == "global" and (
                "unable to open database file" in err_txt or "readonly" in err_txt
            )
            incidencias.append(
                {
                    "identificador": "ECO-003",
                    "tipo": "doctor",
                    "severidad": "advertencia" if es_bloqueo_global else "error",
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
    return incidencias, recomendaciones


def _validar_config_local(capa_existe: bool, config_path: Path) -> bool:
    """Comprueba en solo lectura si `.norma/config.json` contiene un objeto JSON."""
    if not (capa_existe and es_archivo_seguro(config_path)):
        return False
    try:
        contenido = config_path.read_text(encoding="utf-8")
        return isinstance(json.loads(contenido), dict)
    except (OSError, ValueError):
        return False


_MENSAJES_HERRAMIENTAS: tuple[tuple[str, str], ...] = (
    ("git", "Instala o agrega 'git' al PATH para analizar cambios y estado."),
    ("gt", "Instala o agrega 'gt' al PATH para delegar medicion/ahorro de tokens."),
    ("gtm", "Instala o agrega 'gtm' al PATH para delegar autenticacion y operaciones Git/GitHub."),
)


def _recomendar_herramientas(herramientas: dict[str, dict[str, Any]]) -> list[str]:
    return [
        mensaje
        for nombre, mensaje in _MENSAJES_HERRAMIENTAS
        if not herramientas.get(nombre, {}).get("disponible")
    ]


def _construir_evidencia_doctor(
    *,
    root: Path,
    capa: Path,
    capa_existe: bool,
    config_path: Path,
    config_valida: bool,
    db_path: Path,
    runs_path: Path,
    escribible: bool,
    python_valido: bool,
    migraciones: dict[str, dict[str, Any]],
    herramientas: dict[str, dict[str, Any]],
    integraciones: list[dict[str, Any]],
    recomendaciones: list[str],
) -> dict[str, Any]:
    project_root, project_root_origen = resolver_raiz_proyecto()
    datos_usuario = directorio_datos_usuario()
    db_global = ruta_db_global_defecto()
    cfg_usuario = ruta_config_usuario()
    return {
        "tool": APP_SLUG,
        "version": __version__,
        "schema": SCHEMA_ECOSISTEMA,
        "python": python_version(),
        "python_minimo": PYTHON_MINIMO_TEXTO,
        "python_ok": python_valido,
        "plataforma": platform.system(),
        "repo": str(root),
        "project_root": str(project_root),
        "project_root_origen": project_root_origen,
        "instalacion": info_instalacion(),
        "rutas": {
            "config_usuario": str(cfg_usuario),
            "config_existe": es_archivo_seguro(cfg_usuario),
            "datos_usuario": str(datos_usuario),
            "datos_existe": es_dir_seguro(datos_usuario),
            "datos_escribible": es_escribible(datos_usuario)
            if es_dir_seguro(datos_usuario)
            else es_escribible(datos_usuario.parent),
            "db_global": str(db_global),
            "db_global_existe": es_archivo_seguro(db_global),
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
        "ecosistema": {nombre: datos["disponible"] for nombre, datos in herramientas.items()},
        "integraciones": integraciones,
        "recomendaciones": recomendaciones,
    }


def _evaluar_entorno(
    root: Path,
    repo_existe: bool,
    capa_existe: bool,
    escritura_base: Path,
    escribible: bool,
    python_valido: bool,
    migraciones: dict[str, dict[str, Any]],
    herramientas: dict[str, dict[str, Any]],
    integraciones: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str]]:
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
                "detalle": f"Python {python_version()} no cumple el minimo {PYTHON_MINIMO_TEXTO}",
            }
        )
        recomendaciones.append(f"Actualiza Python a {PYTHON_MINIMO_TEXTO} o superior.")
    inc_mig, rec_mig = _evaluar_migraciones(migraciones)
    incidencias.extend(inc_mig)
    recomendaciones.extend(rec_mig)
    if not capa_existe:
        recomendaciones.append(
            "Aun no existe .norma/: se creara al configurar o ejecutar acciones que registran estado."
        )
    elif not escribible:
        recomendaciones.append(f"Verifica permisos de escritura en '{escritura_base}'.")
    agentes_pendientes = [i["agente"] for i in integraciones if i.get("detectado") and not i.get("al_dia")]
    if agentes_pendientes:
        recomendaciones.append(
            f"Ejecuta `norma integrar` para instalar la regla de uso obligatorio de NORMA en: {', '.join(agentes_pendientes)}."
        )
    recomendaciones.extend(_recomendar_herramientas(herramientas))
    return incidencias, recomendaciones


def diagnosticar_entorno(repo: str = ".") -> dict:
    """Resultado `norma doctor`: salud local, .norma/, migraciones y pilares.

    Es una inspeccion de solo lectura: no crea `.norma/` ni inicializa o migra
    bases de datos SQLite.
    """
    root = Path(repo).resolve()
    repo_existe = es_dir_seguro(root)
    capa = ruta_capa_norma(root)
    capa_existe = es_dir_seguro(capa)
    config_path, db_path, runs_path = ruta_config(root), ruta_db_proyecto(root), ruta_runs(root)
    escritura_base = capa if capa_existe else root
    escribible = repo_existe and es_escribible(escritura_base)
    migraciones = {
        "project": get_migration_status_readonly(db_path, "project"),
        "global": get_migration_status_readonly(ruta_db_global_defecto(), "global"),
    }
    herramientas = disponibilidad_herramientas()
    python_valido = python_ok()
    try:
        from .actualizador import detectar_integraciones_locales

        integraciones = detectar_integraciones_locales()
    except Exception:
        integraciones = []

    incidencias, recomendaciones = _evaluar_entorno(
        root, repo_existe, capa_existe, escritura_base, escribible,
        python_valido, migraciones, herramientas, integraciones,
    )
    config_valida = _validar_config_local(capa_existe, config_path)
    fallidos = 1 if any(i["severidad"] == "error" for i in incidencias) else 0
    advertencias = sum(1 for i in incidencias if i["severidad"] == "advertencia")
    estado = "error" if fallidos else ("incidencias" if incidencias else "ok")
    checks = (
        python_valido,
        repo_existe,
        escribible if repo_existe else False,
        (not migraciones["project"].get("exists")) or bool(migraciones["project"].get("up_to_date")),
        bool(herramientas.get("git", {}).get("disponible")),
        bool(herramientas.get("gt", {}).get("disponible")),
        bool(herramientas.get("gtm", {}).get("disponible")),
    )
    return build_result(
        tipo="doctor",
        estado=estado,
        resumen={
            "verificados": len(checks),
            "superados": sum(1 for check in checks if check),
            "fallidos": fallidos,
            "advertencias": advertencias,
        },
        incidencias=incidencias,
        evidencia=_construir_evidencia_doctor(
            root=root, capa=capa, capa_existe=capa_existe,
            config_path=config_path, config_valida=config_valida,
            db_path=db_path, runs_path=runs_path, escribible=escribible,
            python_valido=python_valido, migraciones=migraciones,
            herramientas=herramientas, integraciones=integraciones,
            recomendaciones=recomendaciones,
        ),
    )
