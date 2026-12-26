# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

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
import sqlite3
from pathlib import Path

from .analyzers.changes import analyze
from .analyzers.arquitectura import auditar_arquitectura
from .core.comandos import ejecutar_comandos, limite_timeout
from .core.config import leer_config
from .core.herramientas_dev import detectar_herramientas_dev
from .core.output import build_result
from .core.versionado import verificar_versionado
from .contexto import _tecnologias
from .dependencias import ruta_db_proyecto
from .reporting.roadmap_sync import AUTO_START, check_sync

TIPO = "verificacion"


def _incidencia(identificador: str, referencia: str, detalle: str, severidad: str = "error") -> dict:
    return {
        "identificador": identificador,
        "tipo": TIPO,
        "severidad": severidad,
        "referencia": referencia,
        "detalle": detalle,
    }


def _roadmap_vivo_sin_tareas_db(repo_root: Path, archivo: str = "docs/ROADMAP.md") -> bool:
    """True si existe un ROADMAP.md manual (sin NORMA:AUTO) y project.db no tiene tareas."""
    roadmap_path = repo_root / archivo
    if not roadmap_path.is_file():
        return False
    try:
        contenido = roadmap_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return False
    if AUTO_START in contenido:
        return False
    db_path = ruta_db_proyecto(repo_root)
    if not db_path.is_file():
        return True
    try:
        conn = sqlite3.connect(db_path)
        try:
            fila = conn.execute("SELECT COUNT(*) FROM roadmap_tasks").fetchone()
            return fila is None or int(fila[0]) == 0
        finally:
            conn.close()
    except sqlite3.Error:
        return False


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

    roadmap_cfg = config.get("roadmap") if isinstance(config.get("roadmap"), dict) else {}
    roadmap_modo = str(roadmap_cfg.get("modo") or "").strip().lower()
    roadmap_archivo = (
        roadmap_cfg.get("archivo")
        if isinstance(roadmap_cfg.get("archivo"), str) and roadmap_cfg.get("archivo").strip()
        else "docs/ROADMAP.md"
    )
    roadmap_solo_lectura = (
        roadmap_cfg.get("solo_lectura") is True
        or roadmap_cfg.get("sync_activo") is False
        or roadmap_modo == "externo"
    )

    roadmap_ok, changelog_ok = check_sync(repo_root)
    advertencias_extra = 0
    if not (roadmap_ok and changelog_ok):
        es_vivo_sin_tareas = (
            not roadmap_ok
            and changelog_ok
            and _roadmap_vivo_sin_tareas_db(repo_root, roadmap_archivo)
        )
        if roadmap_solo_lectura or es_vivo_sin_tareas:
            motivo = (
                "modo solo-lectura configurado"
                if roadmap_solo_lectura
                else "ROADMAP.md manual vivo y project.db sin tareas"
            )
            incidencias.append(_incidencia(
                "VER-006", "ROADMAP.md/CHANGELOG.md",
                (
                    f"roadmap-sync en modo aviso ({motivo}): "
                    f"ROADMAP={'OK' if roadmap_ok else 'MANUAL'}, "
                    f"CHANGELOG={'OK' if changelog_ok else 'FALLO'}"
                ),
                severidad="advertencia",
            ))
            advertencias_extra = 1
        else:
            incidencias.append(_incidencia(
                "VER-006", "ROADMAP.md/CHANGELOG.md",
                f"Deriva roadmap-sync: ROADMAP={'OK' if roadmap_ok else 'FALLO'}, CHANGELOG={'OK' if changelog_ok else 'FALLO'}"
            ))

    version_ok, version_inc, version_datos = verificar_versionado(repo_root)
    version_verificados = 1 if version_datos.get("fuentes") else 0
    version_superados = 1 if (version_verificados and version_ok) else 0
    version_fallidos = len(version_inc)
    if version_inc:
        incidencias.extend(version_inc)

    arq_res = auditar_arquitectura(str(root))
    arq_inc = arq_res.get("incidencias") or []
    arq_resumen = arq_res.get("resumen") or {}
    if arq_inc:
        incidencias.extend(arq_inc)

    resumen_base = analisis["resumen"]
    resumen = {
        "verificados": resumen_base["verificados"] + len(ejecutados) + version_verificados + int(arq_resumen.get("verificados", 0)),
        "superados": resumen_base["superados"] + superados_extra + version_superados + int(arq_resumen.get("superados", 0)),
        "fallidos": resumen_base["fallidos"] + fallos_extra + version_fallidos + int(arq_resumen.get("fallidos", 0)),
        "advertencias": resumen_base["advertencias"] + advertencias_extra + int(arq_resumen.get("advertencias", 0)),
    }
    if analisis["estado"] == "error" and not ejecutados:
        estado = "error"
    elif incidencias:
        estado = "incidencias"
    else:
        estado = "ok"

    cambios_ev = analisis["evidencia"]
    if isinstance(cambios_ev, str):
        try:
            cambios_ev = json.loads(cambios_ev)
        except (json.JSONDecodeError, TypeError):
            pass

    return build_result(
        tipo=TIPO,
        estado=estado,
        resumen=resumen,
        incidencias=incidencias,
        evidencia={
            "cambios": cambios_ev,
            "comandos_configurados": isinstance(comandos_cfg, list),
            "comandos": ejecutados,
            "herramientas_dev": detectar_herramientas_dev(_tecnologias(root)),
            "arquitectura": arq_res.get("evidencia"),
        },
    )
