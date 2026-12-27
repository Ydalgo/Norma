# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Motor determinista JSON-first -> Markdown autogenerado (F5.3).

Renderiza bajo demanda (o al publicar) las vistas humanas `.md` directamente
desde los ficheros JSON de `.norma/`, sin requerir SQLite.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .gobernanza_json import (
    RUTA_ADRS_JSON,
    RUTA_EXCEPCIONES_JSON,
    RUTA_IDEAS_JSON,
    slugificar,
)
from .roadmap_fuente import RUTA_ROADMAP_JSON

AUTO_START = "<!-- NORMA:AUTO:START -->"
AUTO_END = "<!-- NORMA:AUTO:END -->"
_ESTADOS_ACTIVOS = {"PENDING", "IN_PROGRESS", "BLOCKED"}


def _leer_lista(root: Path, rel: str, clave: str) -> list[dict[str, Any]]:
    ruta = Path(root).resolve() / rel
    if not ruta.is_file():
        return []
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    items = datos.get(clave) if isinstance(datos, dict) else None
    return items if isinstance(items, list) else []


def _escribir_si_cambia(ruta: Path, contenido: str) -> bool:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    if ruta.is_file() and ruta.read_text(encoding="utf-8") == contenido:
        return False
    ruta.write_text(contenido, encoding="utf-8")
    return True


def _reemplazar_bloque_auto(texto: str, bloque: str) -> str:
    nuevo = f"{AUTO_START}\n{bloque.strip()}\n{AUTO_END}"
    if AUTO_START in texto and AUTO_END in texto:
        pat = re.compile(re.escape(AUTO_START) + r".*?" + re.escape(AUTO_END), re.DOTALL)
        return pat.sub(nuevo, texto, count=1)
    if texto.strip():
        return texto.rstrip() + "\n\n" + nuevo + "\n"
    return "# Roadmap\n\n" + nuevo + "\n"


def renderizar_roadmap_desde_json(root: Path) -> bool:
    """Actualiza el bloque automático de `docs/ROADMAP.md` directo desde `.norma/roadmap.json`."""
    raiz = Path(root).resolve()
    ruta_json = raiz / RUTA_ROADMAP_JSON
    if not ruta_json.is_file():
        return False
    try:
        datos = json.loads(ruta_json.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    fases = sorted(datos.get("fases") or [], key=lambda f: int(f.get("orden", 0)))
    tareas = datos.get("tareas") or []
    activas = [t for t in tareas if str(t.get("estado", "PENDING")).upper() in _ESTADOS_ACTIVOS]

    lineas = ["## 2. Fases", ""]
    for fase in fases:
        fid = str(fase.get("id") or "")
        del_grupo = sorted(
            [t for t in activas if t.get("fase_id") == fid],
            key=lambda t: -int(t.get("prioridad", 0)),
        )
        if not del_grupo:
            continue
        lineas.append(f"### {fase.get('nombre', fid)}")
        if fase.get("descripcion"):
            lineas.extend([f">{fase['descripcion']}", ""])
        for t in del_grupo:
            est = str(t.get("estado", "PENDING")).upper()
            sufijo = f" ({est})" if est != "PENDING" else ""
            crit = t.get("criticidad", "MEDIA")
            lineas.append(f"- [ ] {t.get('titulo', '')} ({crit}) [phase: {fid}]{sufijo}")
        lineas.append("")
    if len(lineas) == 2:
        lineas.extend(["*Sin tareas pendientes en el roadmap.*", ""])

    lineas.extend(["## Activos", ""])
    if not activas:
        lineas.append("*Sin tareas activas*")
    else:
        for t in sorted(activas, key=lambda x: -int(x.get("prioridad", 0))):
            est = str(t.get("estado", "PENDING")).upper()
            sufijo = f" ({est})" if est != "PENDING" else ""
            lineas.append(f"- [ ] {t.get('titulo', '')} ({t.get('criticidad', 'MEDIA')}) [phase: {t.get('fase_id', '')}]{sufijo}")

    roadmap_md = raiz / "docs" / "ROADMAP.md"
    actual = roadmap_md.read_text(encoding="utf-8") if roadmap_md.is_file() else ""
    return _escribir_si_cambia(roadmap_md, _reemplazar_bloque_auto(actual, "\n".join(lineas)))


def _formatear_ficha_idea(idea: dict[str, Any]) -> str:
    beneficios = "\n".join(f"- {b}" for b in (idea.get("beneficios") or [])) or "- (por detallar)"
    riesgos = "\n".join(f"- {r}" for r in (idea.get("riesgos") or [])) or "- (por detallar)"
    return (
        f"# {idea.get('id')} — {idea.get('titulo')}\n\n"
        f"- **Fecha de propuesta:** {idea.get('fecha', '')}\n"
        f"- **Estado:** {idea.get('estado', 'PROPUESTA')}\n"
        f"- **Prioridad estimada:** {idea.get('prioridad', 'MEDIA')}\n"
        f"- **Área afectada:** {idea.get('area') or '—'}\n"
        f"- **Tarea vinculada:** {idea.get('tarea_id') or '—'}\n"
        f"- **Versión de entrega:** {idea.get('release_version') or '—'}\n\n"
        f"## Origen y necesidad\n\n{idea.get('origen') or '—'}\n\n{idea.get('necesidad') or '—'}\n\n"
        f"## Propuesta\n\n{idea.get('propuesta') or '—'}\n\n"
        f"## Beneficios esperados\n\n{beneficios}\n\n"
        f"## Riesgos, coste y dependencias\n\n{riesgos}\n\n"
        f"## Alternativas\n\n{idea.get('alternativas') or '—'}\n\n"
        f"## Criterio de activación o cierre\n\n{idea.get('criterio_activacion') or '—'}\n"
        f"{('**Motivo de cierre:** ' + idea['motivo_cierre'] + chr(10)) if idea.get('motivo_cierre') else ''}"
    )


def renderizar_ideas_md(root: Path) -> int:
    """Genera `docs/IDEAS/<ID>-<slug>.md` y `docs/IDEAS/README.md` desde `.norma/ideas.json`."""
    ideas = _leer_lista(root, RUTA_IDEAS_JSON, "ideas")
    if not ideas:
        return 0
    carpeta = Path(root).resolve() / "docs" / "IDEAS"
    cambios = 0
    filas = ["| ID | Título | Estado | Prioridad | Tarea |", "|---|---|---|---|---|"]
    for idea in ideas:
        iid = str(idea.get("id") or "IDEA")
        slug = str(idea.get("slug") or slugificar(str(idea.get("titulo") or "idea")))
        archivo = f"{iid}-{slug}.md"
        if _escribir_si_cambia(carpeta / archivo, _formatear_ficha_idea(idea)):
            cambios += 1
        filas.append(f"| [{iid}]({archivo}) | {idea.get('titulo', '')} | {idea.get('estado', '')} | {idea.get('prioridad', '')} | {idea.get('tarea_id') or '—'} |")
    indice = "# Índice de ideas\n\n*Generado automáticamente desde `.norma/ideas.json`.*\n\n" + "\n".join(filas) + "\n"
    if _escribir_si_cambia(carpeta / "README.md", indice):
        cambios += 1
    return cambios


def renderizar_adrs_index(root: Path) -> bool:
    """Genera `docs/DECISIONES/README.md` desde `.norma/adrs.json`."""
    adrs = _leer_lista(root, RUTA_ADRS_JSON, "adrs")
    if not adrs:
        return False
    filas = ["| ID | Título | Estado | Fecha | Sustituido por |", "|---|---|---|---|---|"]
    for a in adrs:
        arch = a.get("archivo") or ""
        titulo = f"[{a.get('titulo', '')}]({arch})" if arch else str(a.get("titulo", ""))
        filas.append(f"| {a.get('id', '')} | {titulo} | {a.get('estado', '')} | {a.get('fecha', '')} | {a.get('sustituido_por') or '—'} |")
    texto = "# Decisiones arquitectónicas (ADR)\n\n*Generado automáticamente desde `.norma/adrs.json`.*\n\n" + "\n".join(filas) + "\n"
    return _escribir_si_cambia(Path(root).resolve() / "docs" / "DECISIONES" / "README.md", texto)


def renderizar_excepciones_md(root: Path) -> bool:
    """Genera `docs/seguridad/excepciones.md` desde `.norma/excepciones.json`."""
    excs = _leer_lista(root, RUTA_EXCEPCIONES_JSON, "excepciones")
    if not excs:
        return False
    filas = [
        "| ID | Requisito | Justificación | Riesgo residual | Compensatorios | Responsable | Caducidad | Plan |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for e in excs:
        filas.append(
            f"| {e.get('id', '')} | {e.get('requisito', '')} | {e.get('justificacion', '')} | "
            f"{e.get('riesgo_residual', '')} | {e.get('compensatorios', '')} | {e.get('responsable', '')} | "
            f"{e.get('caducidad', '')} | {e.get('plan', '')} |"
        )
    texto = "# Registro de excepciones de seguridad\n\n*Generado automáticamente desde `.norma/excepciones.json`.*\n\n" + "\n".join(filas) + "\n"
    return _escribir_si_cambia(Path(root).resolve() / "docs" / "seguridad" / "excepciones.md", texto)


def renderizar_todo(root: Path) -> dict[str, Any]:
    """Ejecuta el render completo JSON -> Markdown y devuelve un informe `norma/v1`."""
    from .output import build_result

    raiz = Path(root).resolve()
    rm = renderizar_roadmap_desde_json(raiz)
    ideas = renderizar_ideas_md(raiz)
    adrs = renderizar_adrs_index(raiz)
    excs = renderizar_excepciones_md(raiz)
    ev = {"roadmap_actualizado": rm, "ideas_actualizadas": ideas, "adrs_actualizado": adrs, "excepciones_actualizado": excs}
    return build_result(
        tipo="documentacion",
        estado="ok",
        resumen={"verificados": 4, "superados": 4, "fallidos": 0, "advertencias": 0},
        incidencias=[],
        evidencia=ev,
    )
