# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Configuración, umbrales y lectura/validación de línea base arquitectónica."""

from __future__ import annotations

import json
from pathlib import Path

from ...core.config import leer_config
from ...core.walker import esta_excluido, normalizar_rel

RUTA_BASELINE_DEFECTO = ".norma/baseline_arquitectura.json"

EXTENSIONES_PYTHON = (".py",)
EXTENSIONES_JS = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs")
EXTENSIONES_CSS = (".css",)
EXTENSIONES_CODIGO = EXTENSIONES_PYTHON + EXTENSIONES_JS + EXTENSIONES_CSS

ENTRYPOINTS_DEFECTO = ("server.py", "app.js", "main.py", "cli.py")
DIRS_TESTS_DEFECTO = ("tests", "test", "__tests__", "spec")
MARCADOR_JUSTIFICACION = "NORMA-ARQ-JUSTIFICADO:"

CONFIG_DEFECTO: dict = {
    "max_lineas_archivo": 400,
    "aviso_lineas_archivo": 300,
    "max_lineas_funcion": 60,
    "aviso_lineas_funcion": 45,
    "max_duplicacion_bloque": 8,
    "prohibir_imports_circulares": True,
    "cohesion_por_responsabilidad": True,
    "exigir_test_modulo_nuevo": True,
    "entrypoints": list(ENTRYPOINTS_DEFECTO),
    "baseline": RUTA_BASELINE_DEFECTO,
    "excluir": [],
    "justificaciones": {},
}


def _entero_positivo(valor, defecto: int) -> int:
    if isinstance(valor, bool):
        return defecto
    try:
        num = int(valor)
    except (TypeError, ValueError):
        return defecto
    return num if num > 0 else defecto


def cargar_config_arquitectura(root: Path) -> dict:
    """Combina `.norma/config.json` -> `arquitectura` con los valores por defecto."""
    cfg_global = leer_config(root)
    crudo = cfg_global.get("arquitectura") if isinstance(cfg_global, dict) else None
    datos = crudo if isinstance(crudo, dict) else {}

    cfg = dict(CONFIG_DEFECTO)
    for clave in (
        "max_lineas_archivo",
        "aviso_lineas_archivo",
        "max_lineas_funcion",
        "aviso_lineas_funcion",
        "max_duplicacion_bloque",
    ):
        cfg[clave] = _entero_positivo(datos.get(clave), CONFIG_DEFECTO[clave])

    if cfg["aviso_lineas_archivo"] > cfg["max_lineas_archivo"]:
        cfg["aviso_lineas_archivo"] = cfg["max_lineas_archivo"]
    if cfg["aviso_lineas_funcion"] > cfg["max_lineas_funcion"]:
        cfg["aviso_lineas_funcion"] = cfg["max_lineas_funcion"]

    for clave_bool in (
        "prohibir_imports_circulares",
        "cohesion_por_responsabilidad",
        "exigir_test_modulo_nuevo",
    ):
        if isinstance(datos.get(clave_bool), bool):
            cfg[clave_bool] = datos[clave_bool]

    if isinstance(datos.get("entrypoints"), list):
        eps = [str(e).strip() for e in datos["entrypoints"] if str(e).strip()]
        if eps:
            cfg["entrypoints"] = eps

    if isinstance(datos.get("baseline"), str) and datos["baseline"].strip():
        cfg["baseline"] = normalizar_rel(datos["baseline"])

    excluir = []
    if isinstance(datos.get("excluir"), list):
        excluir.extend(str(p).strip() for p in datos["excluir"] if str(p).strip())
    cfg["excluir"] = excluir

    justificaciones = {}
    if isinstance(datos.get("justificaciones"), dict):
        for clave, motivo in datos["justificaciones"].items():
            if isinstance(clave, str) and isinstance(motivo, str) and motivo.strip():
                justificaciones[normalizar_rel(clave)] = motivo.strip()
    cfg["justificaciones"] = justificaciones
    return cfg


def ruta_baseline(root: Path, cfg: dict) -> Path:
    """Devuelve la ruta absoluta de la línea base dentro del repositorio."""
    rel = normalizar_rel(cfg.get("baseline") or RUTA_BASELINE_DEFECTO)
    candidata = (root / rel).resolve()
    try:
        candidata.relative_to(root.resolve())
    except ValueError as exc:
        raise ValueError(f"ruta de baseline fuera del repositorio: {rel}") from exc
    return candidata


def leer_baseline(root: Path, cfg: dict) -> tuple[bool, Path, dict]:
    """Lee la línea base si existe. Devuelve (existe, ruta, mapa_archivos)."""
    ruta = ruta_baseline(root, cfg)
    if not ruta.is_file():
        return False, ruta, {}
    try:
        crudo = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False, ruta, {}
    archivos = crudo.get("archivos") if isinstance(crudo, dict) else None
    if not isinstance(archivos, dict):
        return True, ruta, {}
    limpio = {}
    for rel, info in archivos.items():
        clave = normalizar_rel(rel)
        if isinstance(info, int):
            limpio[clave] = {"lineas": info, "funciones": {}}
        elif isinstance(info, dict):
            lineas = _entero_positivo(info.get("lineas"), 0)
            funciones = info.get("funciones") if isinstance(info.get("funciones"), dict) else {}
            limpio[clave] = {"lineas": lineas, "funciones": funciones}
    return True, ruta, limpio


def leer_duplicados_baseline(ruta: Path) -> set[str]:
    """Lee el conjunto opcional de hashes `duplicados_hashes` congelados en la baseline."""
    if not ruta.is_file():
        return set()
    try:
        crudo = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    raw = crudo.get("duplicados_hashes") if isinstance(crudo, dict) else None
    if not isinstance(raw, list):
        return set()
    return {str(h).strip() for h in raw if isinstance(h, str) and h.strip()}


def es_archivo_test(rel: str) -> bool:
    """Indica si una ruta relativa corresponde a un archivo de pruebas."""
    norm = normalizar_rel(rel)
    partes = norm.split("/")
    nombre = partes[-1].lower()
    if any(p.lower() in DIRS_TESTS_DEFECTO for p in partes[:-1]):
        return True
    if nombre.startswith("test_") and nombre.endswith(".py"):
        return True
    if nombre.endswith("_test.py"):
        return True
    if any(nombre.endswith(suf) for suf in (".test.js", ".spec.js", ".test.ts", ".spec.ts", ".test.jsx", ".spec.tsx")):
        return True
    return False


def debe_omitir_archivo(rel: str, cfg: dict) -> bool:
    """Determina si un archivo se excluye del análisis arquitectónico."""
    norm = normalizar_rel(rel)
    partes = norm.split("/")
    if "plantillas" in partes:
        return True
    if esta_excluido(norm, cfg.get("excluir") or ()):
        return True
    return False
