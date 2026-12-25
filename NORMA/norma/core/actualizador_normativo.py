# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Registro y comprobacion periodica (24 h) de fuentes normativas en SQLite.

Principios (ADR-0003 §2.3):
- Fuentes oficiales guardadas en SQLite (`normative_sources`): agregables,
  intercambiables y desactivables (`activo = 0|1`).
- Comprobacion automatica cada 24 horas (`INTERVALO_DEFECTO_SEGUNDOS = 86400`).
- Contenido web tratado SIEMPRE como dato no confiable: solo se calcula su
  SHA-256; jamas se ejecuta ni se promueve automaticamente a reglas activas.
- Avisos honestos:
  - `REG-001`: sin conexion o error al consultar una fuente activa.
  - `REG-002`: cambio detectado respecto al `hash_adaptado` (NORMA aun no
    esta adaptada; requiere revision humana).
"""

from __future__ import annotations

import hashlib
import html
import re
import sqlite3
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

from ..dependencias import GLOBAL_DB_FILE_NAME, directorio_global_defecto
from .output import build_result

TIPO = "normativa"
INTERVALO_DEFECTO_SEGUNDOS = 86400  # 24 horas

FUENTES_DEFECTO = (
    (
        "RD-311-2022",
        "Esquema Nacional de Seguridad (ENS)",
        "https://www.boe.es/buscar/act.php?id=BOE-A-2022-7191",
        "ES",
        "Referencia tecnica de seguridad (RD 311/2022).",
    ),
    (
        "REG-2024-1689",
        "Reglamento de Inteligencia Artificial (EU AI Act)",
        "https://eur-lex.europa.eu/eli/reg/2024/1689/oj",
        "EU",
        "Reglamento UE de IA.",
    ),
    (
        "REG-2016-679",
        "Reglamento General de Proteccion de Datos (RGPD)",
        "https://eur-lex.europa.eu/eli/reg/2016/679/oj",
        "EU",
        "Proteccion de datos personales.",
    ),
    (
        "DIR-2022-2555",
        "Directiva NIS2",
        "https://eur-lex.europa.eu/eli/dir/2022/2555/oj",
        "EU",
        "Ciberseguridad de redes y sistemas de informacion.",
    ),
    (
        "REG-2024-2847",
        "Cyber Resilience Act (CRA)",
        "https://eur-lex.europa.eu/eli/reg/2024/2847/oj",
        "EU",
        "Requisitos de ciberseguridad para productos con elementos digitales.",
    ),
)


def ruta_db_normativa(db_path: Optional[Path] = None) -> Path:
    if db_path is not None:
        return Path(db_path)
    return directorio_global_defecto() / GLOBAL_DB_FILE_NAME


def _ahora_utc(ahora: Optional[datetime] = None) -> datetime:
    dt = ahora or datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _conectar(db_path: Optional[Path] = None) -> sqlite3.Connection:
    ruta = ruta_db_normativa(db_path)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(ruta)
    conn.row_factory = sqlite3.Row
    ensure_normative_tables(conn)
    return conn


def ensure_normative_tables(conn: sqlite3.Connection) -> None:
    """Crea la tabla `normative_sources` y carga las fuentes base si no existen."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS normative_sources (
            id TEXT PRIMARY KEY,
            nombre TEXT NOT NULL,
            url TEXT NOT NULL,
            jurisdiccion TEXT NOT NULL DEFAULT 'EU',
            activo INTEGER NOT NULL DEFAULT 1,
            hash_adaptado TEXT,
            hash_detectado TEXT,
            ultima_comprobacion TEXT,
            ultimo_estado TEXT NOT NULL DEFAULT 'sin_comprobar',
            ultimo_error TEXT,
            notas TEXT
        )
        """
    )
    for fid, nombre, url, jur, notas in FUENTES_DEFECTO:
        conn.execute(
            """
            INSERT OR IGNORE INTO normative_sources (id, nombre, url, jurisdiccion, notas)
            VALUES (?, ?, ?, ?, ?)
            """,
            (fid, nombre, url, jur, notas),
        )
    conn.commit()


_RE_HTML_NOISE = re.compile(
    r"<!--.*?-->|<(script|style|noscript)\b[^>]*>.*?</\1>",
    re.IGNORECASE | re.DOTALL,
)
_RE_HTML_TAG = re.compile(r"<[^>]+>")
_RE_WS = re.compile(r"\s+")


def normalizar_contenido_normativo(payload: bytes) -> bytes:
    """Normaliza HTML/texto eliminando scripts, estilos, comentarios y espacios extra.

    Reduce falsos positivos de cambio (`REG-002`) por ruido cosmetico en webs
    oficiales (BOE, EUR-Lex). Si el contenido parece XML/binario no HTML,
    conserva los bytes tal cual.
    """
    try:
        texto = payload.decode("utf-8")
    except UnicodeDecodeError:
        try:
            texto = payload.decode("latin-1")
        except UnicodeDecodeError:
            return payload
    bajo = texto[:2000].lower()
    if "<html" not in bajo and "<body" not in bajo and "<!doctype html" not in bajo:
        return payload
    limpio = _RE_HTML_NOISE.sub(" ", texto)
    limpio = _RE_HTML_TAG.sub(" ", limpio)
    limpio = html.unescape(limpio)
    limpio = _RE_WS.sub(" ", limpio).strip()
    return limpio.encode("utf-8")


def _fetcher_stdlib(url: str, timeout: int = 15) -> bytes:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "NORMA-ActualizadorNormativo/1.0"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        return resp.read()


def _row_to_dict(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "nombre": row["nombre"],
        "url": row["url"],
        "jurisdiccion": row["jurisdiccion"],
        "activo": bool(row["activo"]),
        "hash_adaptado": row["hash_adaptado"],
        "hash_detectado": row["hash_detectado"],
        "ultima_comprobacion": row["ultima_comprobacion"],
        "ultimo_estado": row["ultimo_estado"],
        "ultimo_error": row["ultimo_error"],
        "notas": row["notas"] or "",
    }


def listar_fuentes(db_path: Optional[Path] = None) -> dict:
    conn = _conectar(db_path)
    try:
        rows = conn.execute("SELECT * FROM normative_sources ORDER BY id").fetchall()
        fuentes = [_row_to_dict(r) for r in rows]
    finally:
        conn.close()
    activas = sum(1 for f in fuentes if f["activo"])
    return build_result(
        tipo=TIPO,
        estado="ok",
        resumen={
            "verificados": len(fuentes),
            "superados": activas,
            "fallidos": 0,
            "advertencias": sum(
                1 for f in fuentes if f["activo"] and f["ultimo_estado"] in ("pendiente_revision", "sin_conexion")
            ),
        },
        incidencias=[],
        evidencia={"fuentes": fuentes},
    )


def agregar_fuente(
    fuente_id: str,
    nombre: str,
    url: str,
    jurisdiccion: str = "EU",
    notas: str = "",
    db_path: Optional[Path] = None,
) -> dict:
    fid = fuente_id.strip()
    if not fid or not nombre.strip() or not url.strip():
        return build_result(
            tipo=TIPO,
            estado="error",
            resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
            incidencias=[
                {
                    "identificador": "REG-003",
                    "tipo": TIPO,
                    "severidad": "error",
                    "referencia": fid or "fuente",
                    "detalle": "id, nombre y url son obligatorios",
                }
            ],
            evidencia="fuente normativa invalida",
        )
    conn = _conectar(db_path)
    try:
        conn.execute(
            """
            INSERT INTO normative_sources (id, nombre, url, jurisdiccion, activo, ultimo_estado, notas)
            VALUES (?, ?, ?, ?, 1, 'sin_comprobar', ?)
            ON CONFLICT(id) DO UPDATE SET
                nombre = excluded.nombre,
                url = excluded.url,
                jurisdiccion = excluded.jurisdiccion,
                notas = excluded.notas
            """,
            (fid, nombre.strip(), url.strip(), jurisdiccion.strip() or "EU", notas.strip()),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM normative_sources WHERE id = ?", (fid,)).fetchone()
    finally:
        conn.close()
    return build_result(
        tipo=TIPO,
        estado="ok",
        resumen={"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0},
        incidencias=[],
        evidencia={"fuente": _row_to_dict(row)},
    )


def establecer_activa(fuente_id: str, activa: bool, db_path: Optional[Path] = None) -> dict:
    conn = _conectar(db_path)
    try:
        nuevo_estado = "sin_comprobar" if activa else "desactivada"
        cur = conn.execute(
            """
            UPDATE normative_sources
            SET activo = ?,
                ultimo_estado = CASE WHEN ? = 0 THEN 'desactivada'
                                     WHEN ultimo_estado = 'desactivada' THEN 'sin_comprobar'
                                     ELSE ultimo_estado END
            WHERE id = ?
            """,
            (1 if activa else 0, 1 if activa else 0, fuente_id),
        )
        conn.commit()
        if cur.rowcount == 0:
            return build_result(
                tipo=TIPO,
                estado="error",
                resumen={"verificados": 1, "superados": 0, "fallidos": 1, "advertencias": 0},
                incidencias=[
                    {
                        "identificador": "REG-004",
                        "tipo": TIPO,
                        "severidad": "error",
                        "referencia": fuente_id,
                        "detalle": f"fuente normativa no encontrada: {fuente_id}",
                    }
                ],
                evidencia={"id": fuente_id, "estado_objetivo": nuevo_estado},
            )
        row = conn.execute("SELECT * FROM normative_sources WHERE id = ?", (fuente_id,)).fetchone()
    finally:
        conn.close()
    return build_result(
        tipo=TIPO,
        estado="ok",
        resumen={"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0},
        incidencias=[],
        evidencia={"fuente": _row_to_dict(row)},
    )


def marcar_adaptada(
    fuente_id: str,
    hash_valor: Optional[str] = None,
    db_path: Optional[Path] = None,
) -> dict:
    conn = _conectar(db_path)
    try:
        row = conn.execute("SELECT * FROM normative_sources WHERE id = ?", (fuente_id,)).fetchone()
        if row is None:
            return build_result(
                tipo=TIPO,
                estado="error",
                resumen={"verificados": 1, "superados": 0, "fallidos": 1, "advertencias": 0},
                incidencias=[
                    {
                        "identificador": "REG-004",
                        "tipo": TIPO,
                        "severidad": "error",
                        "referencia": fuente_id,
                        "detalle": f"fuente normativa no encontrada: {fuente_id}",
                    }
                ],
                evidencia={"id": fuente_id},
            )
        nuevo_hash = (hash_valor or row["hash_detectado"] or "").strip() or None
        conn.execute(
            """
            UPDATE normative_sources
            SET hash_adaptado = ?, ultimo_estado = 'al_dia', ultimo_error = NULL
            WHERE id = ?
            """,
            (nuevo_hash, fuente_id),
        )
        conn.commit()
        row_act = conn.execute("SELECT * FROM normative_sources WHERE id = ?", (fuente_id,)).fetchone()
    finally:
        conn.close()
    return build_result(
        tipo=TIPO,
        estado="ok",
        resumen={"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0},
        incidencias=[],
        evidencia={"fuente": _row_to_dict(row_act)},
    )


def _dentro_de_intervalo(ultima_iso: Optional[str], ahora: datetime, intervalo_segundos: int) -> bool:
    if not ultima_iso:
        return False
    try:
        ultima = datetime.fromisoformat(ultima_iso.replace("Z", "+00:00"))
        if ultima.tzinfo is None:
            ultima = ultima.replace(tzinfo=timezone.utc)
    except ValueError:
        return False
    return (ahora - ultima).total_seconds() < intervalo_segundos


def comprobar_normativa(
    db_path: Optional[Path] = None,
    *,
    ahora: Optional[datetime] = None,
    intervalo_segundos: int = INTERVALO_DEFECTO_SEGUNDOS,
    forzar: bool = False,
    fetcher: Optional[Callable[[str, int], bytes]] = None,
    timeout: int = 15,
) -> dict:
    """Comprueba fuentes activas cada 24 h; avisa si no hay conexion o hay cambios sin adaptar."""
    ts_ahora = _ahora_utc(ahora)
    ts_iso = ts_ahora.isoformat()
    obtener = fetcher or _fetcher_stdlib

    conn = _conectar(db_path)
    incidencias = []
    consultadas = 0
    omitidas_ttl = 0
    al_dia = 0

    try:
        rows = conn.execute(
            "SELECT * FROM normative_sources WHERE activo = 1 ORDER BY id"
        ).fetchall()

        for row in rows:
            fid = row["id"]
            if not forzar and _dentro_de_intervalo(row["ultima_comprobacion"], ts_ahora, intervalo_segundos):
                omitidas_ttl += 1
                if row["ultimo_estado"] == "pendiente_revision":
                    incidencias.append(
                        {
                            "identificador": "REG-002",
                            "tipo": TIPO,
                            "severidad": "advertencia",
                            "referencia": fid,
                            "detalle": (
                                f"cambio normativo pendiente de adaptacion en {row['nombre']} ({fid}); "
                                "NORMA aun no esta adaptada (requiere revision humana)"
                            ),
                        }
                    )
                elif row["ultimo_estado"] == "sin_conexion":
                    incidencias.append(
                        {
                            "identificador": "REG-001",
                            "tipo": TIPO,
                            "severidad": "advertencia",
                            "referencia": fid,
                            "detalle": (
                                f"sin conexion en la ultima comprobacion de {row['nombre']} ({fid}): "
                                f"{row['ultimo_error'] or 'error de red'}"
                            ),
                        }
                    )
                else:
                    al_dia += 1
                continue

            consultadas += 1
            try:
                payload = obtener(row["url"], timeout)
                digest = hashlib.sha256(normalizar_contenido_normativo(payload)).hexdigest()
            except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
                msg_err = str(exc)[:180]
                conn.execute(
                    """
                    UPDATE normative_sources
                    SET ultima_comprobacion = ?, ultimo_estado = 'sin_conexion', ultimo_error = ?
                    WHERE id = ?
                    """,
                    (ts_iso, msg_err, fid),
                )
                incidencias.append(
                    {
                        "identificador": "REG-001",
                        "tipo": TIPO,
                        "severidad": "advertencia",
                        "referencia": fid,
                        "detalle": (
                            f"sin conexion o error al comprobar {row['nombre']} ({fid}): {msg_err}"
                        ),
                    }
                )
                continue

            hash_adaptado = row["hash_adaptado"]
            if not hash_adaptado:
                # Linea base inicial: se registra el hash y se marca al dia.
                conn.execute(
                    """
                    UPDATE normative_sources
                    SET hash_adaptado = ?, hash_detectado = ?, ultima_comprobacion = ?,
                        ultimo_estado = 'al_dia', ultimo_error = NULL
                    WHERE id = ?
                    """,
                    (digest, digest, ts_iso, fid),
                )
                al_dia += 1
            elif digest == hash_adaptado:
                conn.execute(
                    """
                    UPDATE normative_sources
                    SET hash_detectado = ?, ultima_comprobacion = ?,
                        ultimo_estado = 'al_dia', ultimo_error = NULL
                    WHERE id = ?
                    """,
                    (digest, ts_iso, fid),
                )
                al_dia += 1
            else:
                conn.execute(
                    """
                    UPDATE normative_sources
                    SET hash_detectado = ?, ultima_comprobacion = ?,
                        ultimo_estado = 'pendiente_revision', ultimo_error = NULL
                    WHERE id = ?
                    """,
                    (digest, ts_iso, fid),
                )
                incidencias.append(
                    {
                        "identificador": "REG-002",
                        "tipo": TIPO,
                        "severidad": "advertencia",
                        "referencia": fid,
                        "detalle": (
                            f"nueva version o cambio detectado en {row['nombre']} ({fid}); "
                            "NORMA aun no esta adaptada (requiere revision humana)"
                        ),
                    }
                )

        conn.commit()
        total_activas = len(rows)
    finally:
        conn.close()

    return build_result(
        tipo=TIPO,
        estado="ok" if not incidencias else "incidencias",
        resumen={
            "verificados": total_activas,
            "superados": al_dia,
            "fallidos": 0,
            "advertencias": len(incidencias),
        },
        incidencias=incidencias,
        evidencia={
            "intervalo_segundos": intervalo_segundos,
            "forzar": forzar,
            "consultadas": consultadas,
            "omitidas_por_ttl_24h": omitidas_ttl,
            "db": str(ruta_db_normativa(db_path).name),
        },
    )
