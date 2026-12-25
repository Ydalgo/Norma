# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Registro append-only de metricas en crudo e informe de beneficios vs. coste.

Guarda una linea JSONL por ejecucion en `%LOCALAPPDATA%\\norma\\metricas_raw.jsonl`
(Windows) o `~/.local/share/norma/metricas_raw.jsonl` (Linux/macOS), respetando
`NORMA_USER_DATA_DIR`. No almacena secretos ni contenido de archivos: solo
contadores, metadatos operativos, tiempos y codigos de regla (`identificador`).
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from ..dependencias import (
    ahora_utc_iso,
    directorio_datos_usuario,
    es_archivo_seguro,
    ruta_runs,
)
from .output import build_result

METRICAS_RAW_FILE_NAME = "metricas_raw.jsonl"
METRICAS_SCHEMA = "norma-metrica/v1"
MAX_METRICAS_RAW = 10000


def ruta_metricas_raw() -> Path:
    """Ruta global al registro append-only de metricas en crudo."""
    return directorio_datos_usuario() / METRICAS_RAW_FILE_NAME


def _parsear_ts(texto: Any) -> Optional[datetime]:
    if not isinstance(texto, str) or not texto.strip():
        return None
    try:
        dt = datetime.fromisoformat(texto.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def _nombre_proyecto(repo: Any) -> Optional[str]:
    if not repo:
        return None
    try:
        return Path(repo).resolve().name or None
    except OSError:
        return str(repo)


def registrar_metrica_raw(
    resultado: dict[str, Any],
    *,
    repo: Any = None,
    modo: Optional[str] = None,
    bytes_salida: Optional[int] = None,
    exit_code: Optional[int] = None,
    duracion_ms: Optional[int] = None,
    extra: Optional[dict[str, Any]] = None,
) -> Optional[dict[str, Any]]:
    """Añade una metrica en crudo al JSONL global. Nunca rompe el comando."""
    try:
        resumen = resultado.get("resumen") if isinstance(resultado.get("resumen"), dict) else {}
        incidencias = resultado.get("incidencias")
        if not isinstance(incidencias, list):
            incidencias = []

        inc_error = 0
        inc_adv = 0
        reglas: set[str] = set()
        for inc in incidencias:
            if not isinstance(inc, dict):
                continue
            sev = str(inc.get("severidad") or "").lower()
            if sev == "error":
                inc_error += 1
            elif sev == "advertencia":
                inc_adv += 1
            ident = str(inc.get("identificador") or "").strip()
            if ident:
                reglas.add(ident)

        if bytes_salida is None:
            bytes_salida = len(json.dumps(resultado, ensure_ascii=False).encode("utf-8"))
        bytes_val = max(0, int(bytes_salida))
        tokens_est = max(1, int(bytes_val / 4)) if bytes_val > 0 else 0

        fallidos = int(resumen.get("fallidos") or 0)
        if exit_code is None:
            exit_code = 1 if (resultado.get("estado") == "error" or fallidos > 0) else 0

        entrada: dict[str, Any] = {
            "schema": METRICAS_SCHEMA,
            "timestamp": ahora_utc_iso(),
            "proyecto": _nombre_proyecto(repo),
            "tipo": str(resultado.get("tipo") or ""),
            "estado": str(resultado.get("estado") or ""),
            "modo": modo,
            "exit": int(exit_code),
            "verificados": int(resumen.get("verificados") or 0),
            "superados": int(resumen.get("superados") or 0),
            "fallidos": fallidos,
            "advertencias": int(resumen.get("advertencias") or 0),
            "incidencias_total": len(incidencias),
            "incidencias_error": inc_error,
            "incidencias_advertencia": inc_adv,
            "reglas_ids": sorted(reglas),
            "bytes_salida": bytes_val,
            "tokens_est": tokens_est,
            "duracion_ms": max(0, int(duracion_ms)) if duracion_ms is not None else None,
        }
        if isinstance(extra, dict):
            for k, v in extra.items():
                entrada.setdefault(str(k), v)

        ruta = ruta_metricas_raw()
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with ruta.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entrada, ensure_ascii=False) + "\n")

        # Retencion simple para evitar crecimiento indefinido
        lineas = ruta.read_text(encoding="utf-8", errors="ignore").splitlines()
        if len(lineas) > MAX_METRICAS_RAW:
            ruta.write_text("\n".join(lineas[-MAX_METRICAS_RAW:]) + "\n", encoding="utf-8")
        return entrada
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None


def _leer_jsonl(ruta: Path) -> list[dict[str, Any]]:
    if not es_archivo_seguro(ruta):
        return []
    registros: list[dict[str, Any]] = []
    try:
        for linea in ruta.read_text(encoding="utf-8", errors="replace").splitlines():
            linea = linea.strip()
            if not linea:
                continue
            try:
                obj = json.loads(linea)
            except ValueError:
                continue
            if isinstance(obj, dict):
                registros.append(obj)
    except OSError:
        return []
    return registros


def _normalizar_registro(obj: dict[str, Any], origen: str) -> dict[str, Any]:
    resumen = obj.get("resumen") if isinstance(obj.get("resumen"), dict) else {}
    bytes_val = int(obj.get("bytes_salida") or 0)
    tokens_est = obj.get("tokens_est")
    if tokens_est is None:
        tokens_est = max(1, int(bytes_val / 4)) if bytes_val > 0 else 0
    reglas = obj.get("reglas_ids")
    if not isinstance(reglas, list):
        reglas = []
    return {
        "timestamp": obj.get("timestamp"),
        "proyecto": obj.get("proyecto") or "desconocido",
        "tipo": str(obj.get("tipo") or "desconocido"),
        "estado": str(obj.get("estado") or ""),
        "exit": int(obj.get("exit") or 0),
        "verificados": int(obj.get("verificados", resumen.get("verificados", 0)) or 0),
        "superados": int(obj.get("superados", resumen.get("superados", 0)) or 0),
        "fallidos": int(obj.get("fallidos", resumen.get("fallidos", 0)) or 0),
        "advertencias": int(obj.get("advertencias", resumen.get("advertencias", 0)) or 0),
        "reglas_ids": [str(r) for r in reglas if r],
        "bytes_salida": bytes_val,
        "tokens_est": int(tokens_est or 0),
        "duracion_ms": int(obj["duracion_ms"]) if isinstance(obj.get("duracion_ms"), (int, float)) else None,
        "origen": origen,
    }


def cargar_metricas_raw(
    *,
    repo: Any = None,
    proyecto: Optional[str] = None,
    dias: Optional[int] = None,
    solo_global: bool = False,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Carga metricas globales y, si procede, historico de `.norma/runs.jsonl`."""
    fuentes: list[str] = []
    registros: list[dict[str, Any]] = []

    ruta_global = ruta_metricas_raw()
    if es_archivo_seguro(ruta_global):
        fuentes.append(str(ruta_global))
        for obj in _leer_jsonl(ruta_global):
            registros.append(_normalizar_registro(obj, "global"))

    # Si no hay metricas globales o el usuario consulta el repo actual, complementar
    # con `.norma/runs.jsonl` cuando no exista ya entrada equivalente.
    if not solo_global and repo:
        ruta_local = ruta_runs(repo)
        if es_archivo_seguro(ruta_local) and not registros:
            fuentes.append(str(ruta_local))
            for obj in _leer_jsonl(ruta_local):
                registros.append(_normalizar_registro(obj, "proyecto_runs"))

    if proyecto:
        objetivo = proyecto.strip().lower()
        registros = [r for r in registros if str(r.get("proyecto") or "").lower() == objetivo]

    if dias is not None and dias > 0:
        corte = datetime.now(timezone.utc) - timedelta(days=int(dias))
        filtrados: list[dict[str, Any]] = []
        for r in registros:
            dt = _parsear_ts(r.get("timestamp"))
            if dt is None or dt >= corte:
                filtrados.append(r)
        registros = filtrados

    return registros, fuentes


def generar_informe_beneficios(
    *,
    repo: Any = None,
    proyecto: Optional[str] = None,
    dias: Optional[int] = None,
    solo_global: bool = False,
) -> dict[str, Any]:
    """Calcula el balance de beneficios vs. coste a partir de las metricas en crudo."""
    registros, fuentes = cargar_metricas_raw(
        repo=repo,
        proyecto=proyecto,
        dias=dias,
        solo_global=solo_global,
    )

    total_runs = len(registros)
    verificados = 0
    superados = 0
    fallos = 0
    advertencias = 0
    bloqueos = 0
    bytes_total = 0
    tokens_total = 0
    duraciones: list[int] = []
    por_tipo_ben: dict[str, dict[str, int]] = {}
    por_tipo_coste: dict[str, dict[str, int]] = {}
    por_proyecto: dict[str, dict[str, int]] = {}
    reglas_counter: Counter[str] = Counter()
    timestamps: list[datetime] = []

    for r in registros:
        tipo = r["tipo"]
        proy = r["proyecto"]
        ver = r["verificados"]
        sup = r["superados"]
        fal = r["fallidos"]
        adv = r["advertencias"]
        ex = r["exit"]
        bloq = 1 if (ex != 0 or fal > 0) else 0
        by = r["bytes_salida"]
        tok = r["tokens_est"]
        dur = r["duracion_ms"]

        verificados += ver
        superados += sup
        fallos += fal
        advertencias += adv
        bloqueos += bloq
        bytes_total += by
        tokens_total += tok
        if dur is not None:
            duraciones.append(dur)

        tb = por_tipo_ben.setdefault(
            tipo, {"ejecuciones": 0, "verificados": 0, "fallos": 0, "advertencias": 0, "bloqueos": 0}
        )
        tb["ejecuciones"] += 1
        tb["verificados"] += ver
        tb["fallos"] += fal
        tb["advertencias"] += adv
        tb["bloqueos"] += bloq

        tc = por_tipo_coste.setdefault(
            tipo, {"bytes_salida": 0, "tokens_est": 0, "duracion_ms": 0}
        )
        tc["bytes_salida"] += by
        tc["tokens_est"] += tok
        if dur is not None:
            tc["duracion_ms"] += dur

        pp = por_proyecto.setdefault(
            proy, {"ejecuciones": 0, "fallos": 0, "advertencias": 0, "tokens_est": 0}
        )
        pp["ejecuciones"] += 1
        pp["fallos"] += fal
        pp["advertencias"] += adv
        pp["tokens_est"] += tok

        for ident in r["reglas_ids"]:
            reglas_counter[ident] += 1

        dt = _parsear_ts(r.get("timestamp"))
        if dt is not None:
            timestamps.append(dt)

    tokens_1k = tokens_total / 1000.0 if tokens_total > 0 else 0.0
    dur_total = sum(duraciones) if duraciones else None
    dur_media = round(dur_total / len(duraciones), 1) if duraciones else None

    evidencia = {
        "beneficios": {
            "ejecuciones": total_runs,
            "comprobaciones_verificadas": verificados,
            "fallos_detectados": fallos,
            "ejecuciones_con_bloqueo": bloqueos,
            "advertencias_detectadas": advertencias,
            "por_tipo": por_tipo_ben,
            "reglas_frecuentes": [
                {"id": ident, "veces": count} for ident, count in reglas_counter.most_common(10)
            ],
        },
        "coste": {
            "bytes_salida_total": bytes_total,
            "tokens_est_total": tokens_total,
            "tokens_est_medio_por_run": round(tokens_total / total_runs, 1) if total_runs else 0.0,
            "duracion_ms_total": dur_total,
            "duracion_ms_media": dur_media,
            "por_tipo": por_tipo_coste,
        },
        "comparativa": {
            "fallos_detectados_por_1k_tokens": round(fallos / tokens_1k, 2) if tokens_1k > 0 else 0.0,
            "advertencias_detectadas_por_1k_tokens": (
                round(advertencias / tokens_1k, 2) if tokens_1k > 0 else 0.0
            ),
            "verificados_por_run": round(verificados / total_runs, 1) if total_runs else 0.0,
            "nota": (
                "tokens_est = bytes_salida/4 (estimacion determinista de salida de NORMA, "
                "no conteo real del proveedor). Sirve para comparar el coste en contexto/tiempo "
                "frente a los fallos, advertencias y comprobaciones aportados."
            ),
        },
        "cuando": {
            "primera_ejecucion": min(timestamps).isoformat() if timestamps else None,
            "ultima_ejecucion": max(timestamps).isoformat() if timestamps else None,
            "dias_filtro": dias,
        },
        "donde": {
            "proyectos": por_proyecto,
        },
        "fuentes": {
            "archivos": fuentes,
            "registros_analizados": total_runs,
            "ruta_raw_global": str(ruta_metricas_raw()),
        },
    }

    return build_result(
        tipo="beneficios",
        estado="ok",
        resumen={
            "verificados": total_runs,
            "superados": max(total_runs - bloqueos, 0),
            "fallidos": 0,
            "advertencias": 0,
        },
        incidencias=[],
        evidencia=evidencia,
    )
