# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Ejecutor de verificacion real para DevTools.

Sin configuración: analiza los cambios git (comportamiento histórico).
Con `verificar.comandos` en `.norma/config.json` ejecuta además esos
comandos (listas de argumentos, sin shell, con timeout) en el repo y los
incorpora al veredicto. Todo lo ejecutable lo ejecuta el código; el modelo
no interpreta salidas.

Configuración:
{
  "verificar": {
    "comandos": [["python", "-m", "unittest", "discover", "-s", "tests"]],
    "timeout": 120
  }
}

Check `roadmap-sync`: verifica que docs/ROADMAP.md y CHANGELOG.md reflejen
el estado real de la base de datos (roadmap_tasks). Falla si hay deriva.
"""

import json
from pathlib import Path

from .analyzers.changes import analyze
from .core.comandos import ejecutar_comandos, limite_timeout
from .core.config import leer_config
from .core.output import build_result
from .reporting.roadmap_sync import check_sync

TIPO = "verificacion"


def _incidencia(identificador: str, referencia: str, detalle: str) -> dict:
    return {
        "identificador": identificador,
        "tipo": TIPO,
        "severidad": "error",
        "referencia": referencia,
        "detalle": detalle,
    }


def _error(identificador: str, referencia: str, detalle: str) -> dict:
    return build_result(
        tipo=TIPO,
        estado="error",
        resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
        incidencias=[_incidencia(identificador, referencia, detalle)],
        evidencia="verificacion",
    )


def verificar(repo: str = ".") -> dict:
    """Verifica el repositorio: cambios git más los comandos configurados."""
    root = Path(repo).resolve()
    if not root.is_dir():
        return _error("VER-001", str(repo), "repositorio no encontrado")

    analisis = analyze(str(root))
    config = leer_config(root)
    cfg = config.get("verificar") or {}
    if not isinstance(cfg, dict):
        cfg = {}
    comandos_cfg = cfg.get("comandos")
    limite = limite_timeout(cfg.get("timeout"))

    incidencias = list(analisis["incidencias"])
    ejecutados: list = []
    fallos_extra = 0
    superados_extra = 0

    if isinstance(comandos_cfg, list):
        ejecutados, inc_cmd, fallos_extra, superados_extra = ejecutar_comandos(
            comandos_cfg,
            root,
            limite,
            codigos={
                "invalido": "VER-002",
                "timeout": "VER-003",
                "noejecutable": "VER-004",
                "fallo": "VER-005",
            },
            tipo_incidencia=TIPO,
        )
        incidencias.extend(inc_cmd)

    # Check roadmap-sync (siempre se ejecuta, sin configuración)
    # Usar el raíz del repositorio (donde están docs/ROADMAP.md y CHANGELOG.md)
    # Buscar hacia arriba hasta encontrar ambos archivos (marca del repo root)
    repo_root = root
    while repo_root != repo_root.parent:
        has_roadmap = (repo_root / "docs" / "ROADMAP.md").exists()
        has_changelog = (repo_root / "CHANGELOG.md").exists()
        if has_roadmap and has_changelog:
            break
        repo_root = repo_root.parent
    # Si no se encuentra ambos, usar root como fallback
    if not ((repo_root / "docs" / "ROADMAP.md").exists() and (repo_root / "CHANGELOG.md").exists()):
        repo_root = root

    roadmap_ok, changelog_ok = check_sync(repo_root)
    if not (roadmap_ok and changelog_ok):
        incidencias.append(_incidencia(
            "VER-006", "ROADMAP.md/CHANGELOG.md",
            f"Deriva roadmap-sync: ROADMAP={'OK' if roadmap_ok else 'FALLO'}, CHANGELOG={'OK' if changelog_ok else 'FALLO'}"
        ))

    resumen_base = analisis["resumen"]
    resumen = {
        "verificados": resumen_base["verificados"] + len(ejecutados),
        "superados": resumen_base["superados"] + superados_extra,
        "fallidos": resumen_base["fallidos"] + fallos_extra,
        "advertencias": resumen_base["advertencias"],
    }
    if analisis["estado"] == "error" and not ejecutados:
        estado = "error"
    elif incidencias:
        estado = "incidencias"
    else:
        estado = "ok"

    try:
        cambios_ev = json.loads(analisis["evidencia"])
    except (json.JSONDecodeError, TypeError):
        cambios_ev = analisis["evidencia"]

    return build_result(
        tipo=TIPO,
        estado=estado,
        resumen=resumen,
        incidencias=incidencias,
        evidencia=json.dumps(
            {
                "cambios": cambios_ev,
                "comandos_configurados": isinstance(comandos_cfg, list),
                "comandos": ejecutados,
            },
            ensure_ascii=False,
        ),
    )
