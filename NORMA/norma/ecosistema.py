# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Version, diagnostico de salud y contrato comun `norma/v1` del ecosistema."""

from __future__ import annotations

import json
import os
import platform
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .core.output import SCHEMA, build_result
from .dependencias import HERRAMIENTAS_EXTERNAS_OPCIONALES, ruta_ejecutable
from .persistence.migrations import get_migration_status_readonly

SCHEMA_ECOSISTEMA = SCHEMA
PYTHON_MINIMO = (3, 9)


def _python_version() -> str:
    return f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"


def _python_ok() -> bool:
    return sys.version_info >= PYTHON_MINIMO


def _es_dir_seguro(ruta: Path) -> bool:
    try:
        return ruta.is_dir()
    except OSError:
        return False


def _es_archivo_seguro(ruta: Path) -> bool:
    try:
        return ruta.is_file()
    except OSError:
        return False


def _escribible(ruta: Path) -> bool:
    try:
        return os.access(ruta, os.W_OK)
    except OSError:
        return False


def _disponibilidad_herramientas() -> dict[str, dict[str, Any]]:
    resultado: dict[str, dict[str, Any]] = {}
    for nombre, info in HERRAMIENTAS_EXTERNAS_OPCIONALES.items():
        ruta = ruta_ejecutable(nombre)
        resultado[nombre] = {
            "disponible": ruta is not None,
            "ruta": ruta,
            "delegacion": info["delegacion"],
        }
    return resultado


def obtener_version_info(repo: str = ".") -> dict:
    """Resultado `norma version`: version, Python, plataforma y ecosistema."""
    herramientas = _disponibilidad_herramientas()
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
            "tool": "norma",
            "version": __version__,
            "schema": SCHEMA_ECOSISTEMA,
            "python": _python_version(),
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
    repo_existe = _es_dir_seguro(root)
    capa = root / ".norma"
    capa_existe = _es_dir_seguro(capa)
    config_path = capa / "config.json"
    db_path = capa / "project.db"
    runs_path = capa / "runs.jsonl"

    escritura_base = capa if capa_existe else root
    escribible = repo_existe and _escribible(escritura_base)

    migraciones = {
        "project": get_migration_status_readonly(db_path, "project"),
        "global": get_migration_status_readonly(
            Path.home() / ".norma" / "global" / "norma_global.db", "global"
        ),
    }

    herramientas = _disponibilidad_herramientas()
    ecosistema = {nombre: datos["disponible"] for nombre, datos in herramientas.items()}
    python_ok = _python_ok()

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

    if not python_ok:
        incidencias.append(
            {
                "identificador": "ECO-002",
                "tipo": "doctor",
                "severidad": "error",
                "referencia": "python",
                "detalle": (
                    f"Python {_python_version()} no cumple el minimo "
                    f"{PYTHON_MINIMO[0]}.{PYTHON_MINIMO[1]}"
                ),
            }
        )
        recomendaciones.append(
            f"Actualiza Python a {PYTHON_MINIMO[0]}.{PYTHON_MINIMO[1]} o superior."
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
    if capa_existe and _es_archivo_seguro(config_path):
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
        python_ok,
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
            "tool": "norma",
            "version": __version__,
            "schema": SCHEMA_ECOSISTEMA,
            "python": _python_version(),
            "python_minimo": f"{PYTHON_MINIMO[0]}.{PYTHON_MINIMO[1]}",
            "python_ok": python_ok,
            "plataforma": platform.system(),
            "repo": str(root),
            "norma_dir": {
                "ruta": str(capa),
                "existe": capa_existe,
                "config_existe": _es_archivo_seguro(config_path),
                "config_valida": config_valida,
                "db_existe": _es_archivo_seguro(db_path),
                "runs_existe": _es_archivo_seguro(runs_path),
                "escribible": escribible,
            },
            "migraciones": migraciones,
            "herramientas": herramientas,
            "ecosistema": ecosistema,
            "integraciones": integraciones,
            "recomendaciones": recomendaciones,
        },
    )
