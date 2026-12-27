# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Bitácora estructurada de vibecoding y memoria del proyecto (F5.3).

Registra en JSON versionable (`.norma/memoria.json` y
`.norma/bitacora_vibecoding.jsonl`) la procedencia de cambios, aplicaciones de
vibecoding (Antigravity, OpenCode, Codex, etc.), proveedores/modelos,
intenciones, prompts sanitizados, operaciones y decisiones.

La sanitización elimina secretos, tokens, claves API y rutas de usuario antes
de escribir cualquier registro.
"""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path
from typing import Any

from ..dependencias import ahora_utc_iso

RUTA_MEMORIA_JSON = ".norma/memoria.json"
RUTA_BITACORA_JSONL = ".norma/bitacora_vibecoding.jsonl"

_PATRONES_REDACCION: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTADO:AWS]"),
    (re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{20,}\b"), "[REDACTADO:GH]"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"), "[REDACTADO:GH_PAT]"),
    (re.compile(r"\bsk-[A-Za-z0-9\-_]{16,}\b"), "[REDACTADO:KEY]"),
    (re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}\b"), "[REDACTADO:GCP]"),
    (
        re.compile(r"(?i)\b(password|passwd|secret|token|api_key|apikey)\s*[:=]\s*['\"]?[^\s'\"]+"),
        r"\1=[REDACTADO]",
    ),
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"), "[REDACTADO:EMAIL]"),
    (re.compile(r"(?i)[a-z]:\\users\\[^\\\s]+"), r"<USER_HOME>"),
    (re.compile(r"/home/[^/\s]+"), "<USER_HOME>"),
)


def sanitizar_texto(texto: str, *, max_len: int = 2000) -> str:
    """Redacta credenciales, PII evidente y rutas de usuario antes de persistir."""
    limpio = str(texto or "")
    for patron, reemplazo in _PATRONES_REDACCION:
        limpio = patron.sub(reemplazo, limpio)
    return limpio[:max_len]


def _cargar_memoria(root: Path) -> dict[str, Any]:
    ruta = Path(root).resolve() / RUTA_MEMORIA_JSON
    if not ruta.is_file():
        return {"version": 1, "herramientas_ia": [], "hitos": [], "total_entradas": 0}
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"version": 1, "herramientas_ia": [], "hitos": [], "total_entradas": 0}
    if not isinstance(datos, dict):
        return {"version": 1, "herramientas_ia": [], "hitos": [], "total_entradas": 0}
    datos.setdefault("herramientas_ia", [])
    datos.setdefault("hitos", [])
    datos.setdefault("total_entradas", 0)
    return datos


def registrar_entrada_vibecoding(
    root: Path,
    *,
    app: str,
    proveedor: str = "",
    modelo: str = "",
    intencion: str = "",
    prompt: str = "",
    operaciones: list[str] | None = None,
    archivos: list[str] | None = None,
    decisiones: list[str] | None = None,
    resultado: str = "ok",
    hito: str = "",
) -> dict[str, Any]:
    """Añade una entrada sanitizada a la bitácora JSONL y actualiza `memoria.json`."""
    raiz = Path(root).resolve()
    entrada = {
        "id": uuid.uuid4().hex[:12],
        "timestamp": ahora_utc_iso(),
        "app": sanitizar_texto(app, max_len=80),
        "proveedor": sanitizar_texto(proveedor, max_len=80),
        "modelo": sanitizar_texto(modelo, max_len=120),
        "intencion": sanitizar_texto(intencion, max_len=400),
        "prompt_sanitizado": sanitizar_texto(prompt, max_len=2000),
        "operaciones": [sanitizar_texto(o, max_len=200) for o in (operaciones or [])],
        "archivos": [sanitizar_texto(a, max_len=240) for a in (archivos or [])],
        "decisiones": [sanitizar_texto(d, max_len=300) for d in (decisiones or [])],
        "resultado": sanitizar_texto(resultado, max_len=40),
    }

    ruta_jsonl = raiz / RUTA_BITACORA_JSONL
    ruta_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with ruta_jsonl.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entrada, ensure_ascii=False) + "\n")

    memoria = _cargar_memoria(raiz)
    firma = {"app": entrada["app"], "proveedor": entrada["proveedor"], "modelo": entrada["modelo"]}
    if any(firma.values()) and firma not in memoria["herramientas_ia"]:
        memoria["herramientas_ia"].append(firma)
    if hito.strip():
        memoria["hitos"].append({"fecha": entrada["timestamp"][:10], "resumen": sanitizar_texto(hito, max_len=300), "entrada_id": entrada["id"]})
    memoria["total_entradas"] = int(memoria.get("total_entradas", 0)) + 1

    ruta_mem = raiz / RUTA_MEMORIA_JSON
    ruta_mem.write_text(json.dumps(memoria, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return entrada


def consultar_memoria(root: Path, *, limit: int = 20) -> dict[str, Any]:
    """Devuelve el resumen consolidado y las últimas entradas de la bitácora."""
    raiz = Path(root).resolve()
    memoria = _cargar_memoria(raiz)
    ruta_jsonl = raiz / RUTA_BITACORA_JSONL
    entradas: list[dict[str, Any]] = []
    if ruta_jsonl.is_file():
        for linea in ruta_jsonl.read_text(encoding="utf-8").splitlines()[-max(1, limit):]:
            try:
                entradas.append(json.loads(linea))
            except json.JSONDecodeError:
                continue
    return {"memoria": memoria, "entradas": entradas}


def exportar_memoria(root: Path, destino: Path | None = None) -> dict[str, Any]:
    """Exporta memoria consolidada y toda la bitácora a un único JSON auditable."""
    raiz = Path(root).resolve()
    datos = consultar_memoria(raiz, limit=100_000)
    if destino is not None:
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(json.dumps(datos, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return datos
