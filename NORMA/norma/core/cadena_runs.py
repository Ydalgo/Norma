# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Cadena de integridad SHA-256 local para `.norma/runs.jsonl` (ADR-0008).

Aplica únicamente a registros locales bajo control total del proyecto
(nunca a contenidos volátiles de Internet). Compatible con históricos previos:
las entradas antiguas sin campo `hash` se conservan como `legacy` sin invalidar
la cadena posterior.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from ..dependencias import es_archivo_seguro, ruta_runs
from .output import build_result

GENESIS_HASH = "0" * 64


def calcular_hash_entrada(entrada: dict[str, Any], prev_hash: str) -> str:
    """Calcula SHA-256 determinista del registro excluyendo `hash` y fijando `prev_hash`."""
    cuerpo = {k: v for k, v in entrada.items() if k != "hash"}
    cuerpo["prev_hash"] = prev_hash
    canon = json.dumps(cuerpo, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canon).hexdigest()


def ultimo_hash_en_jsonl(ruta: Path) -> str:
    """Devuelve el último `hash` encadenado presente en `runs.jsonl`, o `GENESIS_HASH`."""
    if not es_archivo_seguro(ruta):
        return GENESIS_HASH
    try:
        lineas = ruta.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return GENESIS_HASH
    for linea in reversed(lineas):
        linea = linea.strip()
        if not linea:
            continue
        try:
            obj = json.loads(linea)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and isinstance(obj.get("hash"), str) and len(obj["hash"]) == 64:
            return obj["hash"]
    return GENESIS_HASH


def encadenar_entrada_run(ruta: Path, entrada: dict[str, Any]) -> dict[str, Any]:
    """Asigna `prev_hash` y `hash` SHA-256 a una nueva entrada local de `runs.jsonl`."""
    prev = ultimo_hash_en_jsonl(ruta)
    entrada["prev_hash"] = prev
    entrada["hash"] = calcular_hash_entrada(entrada, prev)
    return entrada


def verificar_cadena_runs(repo: str | Path = ".") -> dict[str, Any]:
    """Verifica la integridad de la cadena SHA-256 local en `.norma/runs.jsonl`."""
    root = Path(repo).resolve()
    ruta = ruta_runs(root)
    if not es_archivo_seguro(ruta):
        return build_result(
            tipo="estado",
            estado="ok",
            resumen={"verificados": 0, "superados": 0, "fallidos": 0, "advertencias": 0},
            incidencias=[],
            evidencia={"archivo": str(ruta), "total": 0, "encadenados": 0, "legacy": 0, "cadena_ok": True},
        )

    lineas = ruta.read_text(encoding="utf-8", errors="ignore").splitlines()
    incidencias: list[dict[str, Any]] = []
    encadenados = 0
    legacy = 0
    prev_esperado: str | None = None

    for idx, cruda in enumerate(lineas, 1):
        cruda = cruda.strip()
        if not cruda:
            continue
        try:
            obj = json.loads(cruda)
        except json.JSONDecodeError:
            incidencias.append({
                "identificador": "CHAIN-001",
                "tipo": "estado",
                "severidad": "error",
                "referencia": f".norma/runs.jsonl:{idx}",
                "detalle": "linea JSON corrupta en runs.jsonl",
            })
            continue
        if not isinstance(obj, dict) or "hash" not in obj:
            legacy += 1
            continue

        encadenados += 1
        prev_actual = str(obj.get("prev_hash") or "")
        hash_actual = str(obj.get("hash") or "")
        # Si es el primer registro tras rotación o inicio, aceptamos su prev_hash como ancla
        if prev_esperado is not None and prev_actual != prev_esperado:
            incidencias.append({
                "identificador": "CHAIN-002",
                "tipo": "estado",
                "severidad": "error",
                "referencia": f".norma/runs.jsonl:{idx}",
                "detalle": f"ruptura de cadena prev_hash en run {obj.get('run_id', '?')}",
            })
        esperado = calcular_hash_entrada(obj, prev_actual)
        if hash_actual != esperado:
            incidencias.append({
                "identificador": "CHAIN-003",
                "tipo": "estado",
                "severidad": "error",
                "referencia": f".norma/runs.jsonl:{idx}",
                "detalle": f"hash SHA-256 alterado en run {obj.get('run_id', '?')}",
            })
        prev_esperado = hash_actual

    fallidos = len(incidencias)
    verificados = max(1, encadenados + legacy)
    return build_result(
        tipo="estado",
        estado="ok" if fallidos == 0 else "incidencias",
        resumen={
            "verificados": verificados,
            "superados": max(0, verificados - fallidos),
            "fallidos": fallidos,
            "advertencias": 0,
        },
        incidencias=incidencias,
        evidencia={
            "archivo": ".norma/runs.jsonl",
            "total": encadenados + legacy,
            "encadenados": encadenados,
            "legacy": legacy,
            "cadena_ok": fallidos == 0,
        },
    )
