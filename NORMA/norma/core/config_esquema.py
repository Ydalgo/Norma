# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Esquema declarativo unificado, perfiles y reglas locales de proyecto (F5.4).

Unifica la validación y edición segura de `.norma/config.json` y
`.norma/preferencias.json`, bloquea cualquier intento de relajar controles
inmutables (seguridad, PQC, DCO, secretos) y evalúa reglas personalizadas
declarativas en `.norma/reglas/*.json`.
"""

from __future__ import annotations

import fnmatch
import json
import re
from pathlib import Path
from typing import Any

from .config import guardar_config, leer_config
from .output import build_result
from .preferencias import AMBITOS_VALIDOS, cargar_preferencias, leer_archivo_preferencias, ruta_preferencias

PERFILES_EXIGENCIA: dict[str, dict[str, Any]] = {
    "estricto": {
        "descripcion": "Exigencia maxima: bloquea advertencias de arquitectura, exige tests y revision completa.",
        "bloquear_advertencias": True,
        "exigir_sello": True,
        "exigir_bump_en_codigo": True,
    },
    "estandar": {
        "descripcion": "Exigencia equilibrada por defecto: gates bloqueantes activos y trinquete legacy.",
        "bloquear_advertencias": False,
        "exigir_sello": False,
        "exigir_bump_en_codigo": False,
    },
    "legacy": {
        "descripcion": "Adopcion gradual: permite deuda historica congelada en baseline sin permitir regresiones.",
        "bloquear_advertencias": False,
        "exigir_sello": False,
        "exigir_bump_en_codigo": False,
    },
}

ESQUEMA_CONFIG: dict[str, type | tuple[type, ...]] = {
    "proyecto": str,
    "perfil": str,
    "glosario": dict,
    "estructuras": list,
    "criterios": list,
    "exclude_paths": list,
    "rutas_excluidas": list,
    "equivalencias": (dict, list),
    "documentacion": dict,
    "estructura": dict,
    "seguridad": dict,
    "arquitectura": dict,
    "verificar": dict,
    "baterias": dict,
    "memoria": dict,
    "ficheros_grandes": dict,
    "roadmap_solo_lectura": bool,
    "mcp": dict,
}

CLAVES_INMUTABLES: frozenset[str] = frozenset({
    "desactivar_seguridad",
    "desactivar_pqc",
    "desactivar_dco",
    "desactivar_secretos",
    "omitir_seguridad",
    "omitir_dco",
    "omitir_secretos",
})


def _inc(ident: str, sev: str, ref: str, detalle: str) -> dict[str, str]:
    return {"identificador": ident, "tipo": "configuracion", "severidad": sev, "referencia": ref, "detalle": detalle}


def perfil_efectivo(config: dict[str, Any]) -> dict[str, Any]:
    """Devuelve el nombre y parametros efectivos del perfil configurado."""
    nombre = str(config.get("perfil") or "estandar").strip().lower()
    if nombre not in PERFILES_EXIGENCIA:
        nombre = "estandar"
    return {"nombre": nombre, **PERFILES_EXIGENCIA[nombre]}


def _validar_seguridad(config: dict[str, Any], incidencias: list[dict[str, str]]) -> None:
    seg = config.get("seguridad")
    if not isinstance(seg, dict):
        return
    excl = seg.get("excluir")
    if isinstance(excl, list):
        for pat in excl:
            if isinstance(pat, str) and pat.strip() in ("*", "**", "**/*", "./", "."):
                incidencias.append(_inc(
                    "CFG-003", "error", "seguridad.excluir",
                    f"patron comodín excesivo prohibido: {pat!r} (desactivaria controles de seguridad)",
                ))


def validar_config(root: Path | str) -> dict[str, Any]:
    """Valida `.norma/config.json` y `.norma/preferencias.json` contra el esquema."""
    raiz = Path(root).resolve()
    config = leer_config(raiz)
    incidencias: list[dict[str, str]] = []
    verificados = 1

    for clave, valor in config.items():
        verificados += 1
        if clave in CLAVES_INMUTABLES:
            incidencias.append(_inc("CFG-001", "error", clave, "clave prohibida: no se pueden desactivar controles inmutables"))
            continue
        tipo_esperado = ESQUEMA_CONFIG.get(clave)
        if tipo_esperado is None:
            incidencias.append(_inc("CFG-004", "advertencia", clave, "clave desconocida en .norma/config.json"))
            continue
        if not isinstance(valor, tipo_esperado):
            incidencias.append(_inc("CFG-002", "error", clave, f"tipo invalido: se esperaba {tipo_esperado}"))

    if "perfil" in config and str(config["perfil"]).strip().lower() not in PERFILES_EXIGENCIA:
        incidencias.append(_inc(
            "CFG-005", "error", "perfil",
            f"perfil no valido {config['perfil']!r}; usa uno de {sorted(PERFILES_EXIGENCIA)}",
        ))
    _validar_seguridad(config, incidencias)

    for amb in AMBITOS_VALIDOS:
        ruta_pref = ruta_preferencias(raiz, amb)
        if ruta_pref.is_file():
            verificados += 1
            raw_pref = leer_archivo_preferencias(ruta_pref)
            if not isinstance(raw_pref, dict):
                incidencias.append(_inc("CFG-002", "error", str(ruta_pref), "preferencias.json debe ser un objeto"))

    fallidos = sum(1 for i in incidencias if i["severidad"] == "error")
    advertencias = sum(1 for i in incidencias if i["severidad"] == "advertencia")
    return build_result(
        tipo="configuracion",
        estado="error" if fallidos else ("incidencias" if advertencias else "ok"),
        resumen={"verificados": verificados, "superados": max(0, verificados - fallidos - advertencias), "fallidos": fallidos, "advertencias": advertencias},
        incidencias=incidencias,
        evidencia={"perfil": perfil_efectivo(config), "preferencias": cargar_preferencias(raiz)},
    )


def _parsear_valor(texto: str) -> Any:
    limpio = texto.strip()
    try:
        return json.loads(limpio)
    except json.JSONDecodeError:
        return limpio


def fijar_clave_config(root: Path | str, clave_ruta: str, valor_texto: str) -> dict[str, Any]:
    """Asigna una clave (simple o anidada con '.') en `.norma/config.json` y valida."""
    raiz = Path(root).resolve()
    partes = [p.strip() for p in clave_ruta.split(".") if p.strip()]
    if not partes:
        return build_result(
            tipo="configuracion", estado="error",
            resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
            incidencias=[_inc("CFG-002", "error", clave_ruta, "clave vacia")],
            evidencia={},
        )
    if partes[0] in CLAVES_INMUTABLES:
        return build_result(
            tipo="configuracion", estado="error",
            resumen={"verificados": 1, "superados": 0, "fallidos": 1, "advertencias": 0},
            incidencias=[_inc("CFG-001", "error", clave_ruta, "no se permite desactivar controles inmutables")],
            evidencia={},
        )
    datos = dict(leer_config(raiz))
    cursor: dict[str, Any] = datos
    for p in partes[:-1]:
        if not isinstance(cursor.get(p), dict):
            cursor[p] = {}
        cursor[p] = dict(cursor[p])
        cursor = cursor[p]
    cursor[partes[-1]] = _parsear_valor(valor_texto)
    guardar_config(raiz, datos)
    return validar_config(raiz)


def cargar_reglas_locales(root: Path | str) -> list[dict[str, Any]]:
    """Carga reglas declarativas personalizadas desde `.norma/reglas/*.json`."""
    carpeta = Path(root).resolve() / ".norma" / "reglas"
    if not carpeta.is_dir():
        return []
    reglas: list[dict[str, Any]] = []
    for ruta in sorted(carpeta.glob("*.json")):
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(datos, list):
            reglas.extend(r for r in datos if isinstance(r, dict) and r.get("id"))
        elif isinstance(datos, dict) and datos.get("id"):
            reglas.append(datos)
    return reglas


def evaluar_reglas_locales(root: Path | str) -> list[dict[str, str]]:
    """Evalua reglas declarativas `.norma/reglas/*.json` sobre el repositorio."""
    raiz = Path(root).resolve()
    incidencias: list[dict[str, str]] = []
    for regla in cargar_reglas_locales(raiz):
        rid = str(regla.get("id"))
        sev = str(regla.get("severidad") or "advertencia").lower()
        sev = sev if sev in ("error", "advertencia", "info") else "advertencia"
        req = regla.get("requiere_archivo")
        if isinstance(req, str) and req.strip() and not (raiz / req).exists():
            incidencias.append(_inc(rid, sev, req, str(regla.get("descripcion") or f"falta archivo requerido: {req}")))
        patron = regla.get("patron_prohibido")
        glob_arch = str(regla.get("archivos") or "**/*")
        if isinstance(patron, str) and patron:
            rx = re.compile(patron)
            for p in raiz.rglob("*"):
                if not p.is_file() or ".git" in p.parts or ".norma" in p.parts:
                    continue
                rel = p.relative_to(raiz).as_posix()
                if not fnmatch.fnmatch(rel, glob_arch):
                    continue
                try:
                    texto = p.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                if rx.search(texto):
                    incidencias.append(_inc(rid, sev, rel, str(regla.get("descripcion") or f"patron prohibido detectado: {patron}")))
    return incidencias
