# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Fuente declarativa JSON unificada para ideas, ADRs y excepciones (F5.3).

Todo reside bajo `.norma/` en JSON legible en `git diff` y sin dependencias
externas:
- `.norma/ideas.json`
- `.norma/adrs.json`
- `.norma/excepciones.json`
- `.norma/roadmap.json`
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from .roadmap_fuente import RUTA_ROADMAP_JSON

RUTA_IDEAS_JSON = ".norma/ideas.json"
RUTA_ADRS_JSON = ".norma/adrs.json"
RUTA_EXCEPCIONES_JSON = ".norma/excepciones.json"

ESTADOS_IDEA = ("PROPUESTA", "EN_ESTUDIO", "PLANIFICADA", "IMPLEMENTADA", "DESCARTADA")
ESTADOS_ADR = ("PROPUESTO", "ACEPTADO", "RECHAZADO", "SUSTITUIDO")


def _leer_json(root: Path, rel: str, clave: str) -> dict[str, Any]:
    ruta = Path(root).resolve() / rel
    if not ruta.is_file():
        return {"version": 1, clave: []}
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"version": 1, clave: []}
    if not isinstance(datos, dict) or not isinstance(datos.get(clave), list):
        return {"version": 1, clave: []}
    return datos


def _guardar_json(root: Path, rel: str, datos: dict[str, Any]) -> Path:
    ruta = Path(root).resolve() / rel
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return ruta


def slugificar(texto: str) -> str:
    """Convierte un título a un identificador seguro para nombres de fichero."""
    limpio = re.sub(r"[^a-z0-9]+", "-", texto.lower().strip()).strip("-")
    return limpio[:48] or "item"


def _siguiente_id(items: list[dict[str, Any]], prefijo: str, ancho: int = 3) -> str:
    max_num = 0
    patron = re.compile(rf"^{re.escape(prefijo)}-(\d+)$")
    for item in items:
        m = patron.match(str(item.get("id") or ""))
        if m:
            max_num = max(max_num, int(m.group(1)))
    return f"{prefijo}-{max_num + 1:0{ancho}d}"


def crear_idea(
    root: Path,
    titulo: str,
    *,
    prioridad: str = "MEDIA",
    area: str = "",
    origen: str = "",
    necesidad: str = "",
    propuesta: str = "",
    beneficios: list[str] | None = None,
    riesgos: list[str] | None = None,
    alternativas: str = "",
    criterio_activacion: str = "",
) -> dict[str, Any]:
    """Registra una nueva idea en `.norma/ideas.json` (sin tocar roadmap)."""
    datos = _leer_json(root, RUTA_IDEAS_JSON, "ideas")
    idea_id = _siguiente_id(datos["ideas"], "IDEA", 3)
    idea = {
        "id": idea_id,
        "titulo": titulo.strip(),
        "slug": slugificar(titulo),
        "fecha": date.today().isoformat(),
        "estado": "PROPUESTA",
        "prioridad": prioridad.upper(),
        "area": area.strip(),
        "origen": origen.strip(),
        "necesidad": necesidad.strip(),
        "propuesta": propuesta.strip(),
        "beneficios": list(beneficios or []),
        "riesgos": list(riesgos or []),
        "alternativas": alternativas.strip(),
        "criterio_activacion": criterio_activacion.strip(),
        "tarea_id": None,
        "release_version": None,
        "motivo_cierre": "",
    }
    datos["ideas"].append(idea)
    _guardar_json(root, RUTA_IDEAS_JSON, datos)
    return idea


def listar_ideas(root: Path, estado: str | None = None) -> list[dict[str, Any]]:
    """Lista las ideas registradas, opcionalmente filtradas por estado."""
    ideas = _leer_json(root, RUTA_IDEAS_JSON, "ideas")["ideas"]
    if not estado:
        return ideas
    est = estado.strip().upper()
    return [i for i in ideas if str(i.get("estado", "")).upper() == est]


def promover_idea(root: Path, idea_id: str, fase_id: str, *, prioridad: int = 80) -> dict[str, Any]:
    """Promueve una idea a `PLANIFICADA` y crea su tarea vinculada en `.norma/roadmap.json`."""
    datos_ideas = _leer_json(root, RUTA_IDEAS_JSON, "ideas")
    objetivo = next((i for i in datos_ideas["ideas"] if i.get("id") == idea_id), None)
    if objetivo is None:
        raise KeyError(f"Idea no encontrada: {idea_id}")

    datos_rm = _leer_json(root, RUTA_ROADMAP_JSON, "tareas")
    datos_rm.setdefault("fases", [])
    tarea_id = objetivo.get("tarea_id") or f"TSK-{idea_id}"
    if not any(t.get("id") == tarea_id for t in datos_rm["tareas"]):
        datos_rm["tareas"].append(
            {
                "id": tarea_id,
                "fase_id": fase_id,
                "titulo": objetivo["titulo"],
                "estado": "PENDING",
                "criticidad": objetivo.get("prioridad") or "MEDIA",
                "prioridad": int(prioridad),
                "idea_id": idea_id,
            }
        )
        _guardar_json(root, RUTA_ROADMAP_JSON, datos_rm)

    objetivo["estado"] = "PLANIFICADA"
    objetivo["tarea_id"] = tarea_id
    _guardar_json(root, RUTA_IDEAS_JSON, datos_ideas)
    return objetivo


def descartar_idea(root: Path, idea_id: str, motivo: str) -> dict[str, Any]:
    """Marca una idea como `DESCARTADA` conservando su motivo para no re-debatirla."""
    datos = _leer_json(root, RUTA_IDEAS_JSON, "ideas")
    objetivo = next((i for i in datos["ideas"] if i.get("id") == idea_id), None)
    if objetivo is None:
        raise KeyError(f"Idea no encontrada: {idea_id}")
    objetivo["estado"] = "DESCARTADA"
    objetivo["motivo_cierre"] = motivo.strip()
    _guardar_json(root, RUTA_IDEAS_JSON, datos)
    return objetivo


def registrar_adr(
    root: Path,
    titulo: str,
    *,
    resumen: str = "",
    estado: str = "ACEPTADO",
    archivo: str = "",
) -> dict[str, Any]:
    """Registra una decisión arquitectónica (ADR) en `.norma/adrs.json`."""
    datos = _leer_json(root, RUTA_ADRS_JSON, "adrs")
    adr_id = _siguiente_id(datos["adrs"], "ADR", 4)
    slug = slugificar(titulo)
    item = {
        "id": adr_id,
        "titulo": titulo.strip(),
        "estado": estado.upper() if estado.upper() in ESTADOS_ADR else "ACEPTADO",
        "fecha": date.today().isoformat(),
        "archivo": archivo.strip() or f"{adr_id}-{slug}.md",
        "resumen": resumen.strip(),
        "sustituido_por": None,
    }
    datos["adrs"].append(item)
    _guardar_json(root, RUTA_ADRS_JSON, datos)
    return item


def listar_adrs(root: Path) -> list[dict[str, Any]]:
    """Lista las decisiones registradas en `.norma/adrs.json`."""
    return _leer_json(root, RUTA_ADRS_JSON, "adrs")["adrs"]


def sustituir_adr(root: Path, adr_id: str, nuevo_id: str) -> dict[str, Any]:
    """Marca un ADR como `SUSTITUIDO` apuntando al nuevo identificador."""
    datos = _leer_json(root, RUTA_ADRS_JSON, "adrs")
    objetivo = next((a for a in datos["adrs"] if a.get("id") == adr_id), None)
    if objetivo is None:
        raise KeyError(f"ADR no encontrado: {adr_id}")
    objetivo["estado"] = "SUSTITUIDO"
    objetivo["sustituido_por"] = nuevo_id.strip()
    _guardar_json(root, RUTA_ADRS_JSON, datos)
    return objetivo


def registrar_excepcion(
    root: Path,
    requisito: str,
    justificacion: str,
    riesgo_residual: str,
    compensatorios: str,
    responsable: str,
    caducidad: str,
    plan: str,
) -> dict[str, Any]:
    """Registra una excepción de seguridad auditable en `.norma/excepciones.json`."""
    datos = _leer_json(root, RUTA_EXCEPCIONES_JSON, "excepciones")
    exc_id = _siguiente_id(datos["excepciones"], "EXC", 3)
    item = {
        "id": exc_id,
        "requisito": requisito.strip(),
        "justificacion": justificacion.strip(),
        "riesgo_residual": riesgo_residual.strip(),
        "compensatorios": compensatorios.strip(),
        "responsable": responsable.strip(),
        "caducidad": caducidad.strip(),
        "plan": plan.strip(),
        "creada_en": date.today().isoformat(),
    }
    datos["excepciones"].append(item)
    _guardar_json(root, RUTA_EXCEPCIONES_JSON, datos)
    return item


def listar_excepciones(root: Path) -> list[dict[str, Any]]:
    """Lista las excepciones de seguridad registradas en `.norma/excepciones.json`."""
    return _leer_json(root, RUTA_EXCEPCIONES_JSON, "excepciones")["excepciones"]
