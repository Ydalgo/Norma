# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Sello (Fase 1, integrado en NORMA): procedencia, integridad y sellado.

Genera y verifica manifiestos deterministas de sellado JSON
(`sello/v1`) reutilizando los modulos base de NORMA:
- `core/walker.py`: inventario unico que respeta `.gitignore` y exclusiones.
- `core/sbom.py`: estado de la cadena de suministro (SBOM SPDX 2.3).
- `core/git.py`: procedencia Git (commit, rama y estado limpio/sucio).
- `dependencias.py`: SHA-256 por bloques, identidad, version y licencia.

Firma opcional:
- Si se define `NORMA_SELLO_KEY` en el entorno (o se pasa `clave_firma`),
  calcula y verifica una firma `HMAC-SHA256` sobre el payload canonico
  (sin almacenar ni registrar nunca la clave).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from pathlib import Path
from typing import Any, Optional

from ..dependencias import (
    APP_LICENCIA,
    APP_SLUG,
    APP_VERSION,
    SELLO_FILE_NAME,
    SELLO_SCHEMA,
    ahora_utc_iso,
    es_archivo_seguro,
    ruta_sello,
    sha256_archivo,
    sha256_texto,
)
from .git import run_git
from .output import build_result
from .runs import _leer_runs_jsonl
from .sbom import evaluar_suministro, ruta_sbom_defecto
from .walker import listar_archivos

TIPO = "sello"
ENV_CLAVE_FIRMA = "NORMA_SELLO_KEY"


def _obtener_clave_firma(clave_firma: Optional[str]) -> Optional[str]:
    if clave_firma:
        return clave_firma
    valor = (os.environ.get(ENV_CLAVE_FIRMA) or "").strip()
    return valor or None


def _procedencia_git(root: Path) -> dict[str, Any]:
    commit_proc = run_git(root, ["rev-parse", "HEAD"])
    rama_proc = run_git(root, ["branch", "--show-current"])
    status_proc = run_git(root, ["status", "--porcelain"])
    commit = (commit_proc.stdout or "").strip() if commit_proc.returncode == 0 else None
    rama = (rama_proc.stdout or "").strip() if rama_proc.returncode == 0 else None
    limpio = status_proc.returncode == 0 and not (status_proc.stdout or "").strip()
    return {
        "es_git": commit is not None,
        "commit": commit,
        "rama": rama or None,
        "arbol_limpio": limpio if status_proc.returncode == 0 else None,
    }


def _estado_sbom(root: Path) -> dict[str, Any]:
    try:
        resultado = evaluar_suministro(root, [], None)
    except Exception as exc:
        return {"aplica": False, "ok": False, "detalle": str(exc)}
    if resultado is None:
        return {"aplica": False, "ok": True, "incidencias": 0}
    incidencias = resultado.get("incidencias") or []
    fallo = bool(resultado.get("fallo"))
    return {
        "aplica": True,
        "ok": not fallo and not incidencias,
        "fallo": fallo,
        "incidencias": len(incidencias),
    }


def _calcular_digest_raiz(artefactos: list[dict[str, Any]]) -> str:
    lineas = [
        f"{item['ruta']}:{item['sha256']}"
        for item in sorted(artefactos, key=lambda x: x["ruta"])
    ]
    return sha256_texto("\n".join(lineas))


def _inventariar_artefactos(root: Path, ruta_excluir: Optional[Path] = None) -> list[dict[str, Any]]:
    excluir_resuelta = ruta_excluir.resolve() if ruta_excluir is not None else None
    artefactos: list[dict[str, Any]] = []
    for ruta in listar_archivos(root):
        if excluir_resuelta is not None and ruta.resolve() == excluir_resuelta:
            continue
        rel = ruta.relative_to(root).as_posix()
        # Evitar auto-incluir la propia atestacion por defecto
        if rel.endswith(f"/{SELLO_FILE_NAME}") or rel == SELLO_FILE_NAME:
            continue
        try:
            tamano = ruta.stat().st_size
            digest = sha256_archivo(ruta)
        except OSError:
            continue
        artefactos.append({"ruta": rel, "sha256": digest, "bytes": tamano})
    artefactos.sort(key=lambda x: x["ruta"])
    return artefactos


def _payload_canonico(manifiesto: dict[str, Any]) -> bytes:
    copia = {k: v for k, v in manifiesto.items() if k != "firma"}
    return json.dumps(copia, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _firmar_hmac(manifiesto: dict[str, Any], clave: str) -> dict[str, str]:
    mac = hmac.new(clave.encode("utf-8"), _payload_canonico(manifiesto), hashlib.sha256)
    return {"algoritmo": "HMAC-SHA256", "valor": mac.hexdigest()}


def _resolver_ruta_sello(root: Path, ruta_personalizada: Optional[str]) -> Path:
    if not ruta_personalizada:
        return ruta_sello(root)
    candidata = Path(ruta_personalizada)
    return candidata if candidata.is_absolute() else (root / candidata)


def _atestacion_ejecucion(root: Path) -> dict[str, Any]:
    """Vincula el último run registrado y el SHA-256 del SBOM (`sello/v1` Fase 2)."""
    runs = _leer_runs_jsonl(root)
    ultimo = runs[-1] if runs else None
    sbom_rel = ruta_sbom_defecto(root, None)
    sbom_path = root / sbom_rel
    sbom_sha = sha256_archivo(sbom_path) if es_archivo_seguro(sbom_path) else None
    return {
        "ultimo_run_id": ultimo.get("run_id") if isinstance(ultimo, dict) else None,
        "ultimo_run_tipo": ultimo.get("tipo") if isinstance(ultimo, dict) else None,
        "ultimo_run_estado": ultimo.get("estado") if isinstance(ultimo, dict) else None,
        "sbom_ruta": sbom_rel if sbom_sha else None,
        "sbom_sha256": sbom_sha,
    }


def generar_sello(
    repo: str = ".",
    *,
    salida: Optional[str] = None,
    clave_firma: Optional[str] = None,
) -> dict[str, Any]:
    """Genera un manifiesto `sello/v1` y lo guarda en JSON."""
    root = Path(repo).resolve()
    if not root.is_dir():
        return build_result(
            tipo=TIPO,
            estado="error",
            resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
            incidencias=[
                {
                    "identificador": "SEL-001",
                    "tipo": TIPO,
                    "severidad": "error",
                    "referencia": str(root),
                    "detalle": "repositorio no encontrado",
                }
            ],
            evidencia={"accion": "atestar"},
        )

    destino = _resolver_ruta_sello(root, salida)
    artefactos = _inventariar_artefactos(root, ruta_excluir=destino)
    digest_raiz = _calcular_digest_raiz(artefactos)

    manifiesto: dict[str, Any] = {
        "schema": SELLO_SCHEMA,
        "generado_en": ahora_utc_iso(),
        "herramienta": {"nombre": APP_SLUG, "version": APP_VERSION},
        "licencia": APP_LICENCIA,
        "procedencia": _procedencia_git(root),
        "sbom": _estado_sbom(root),
        "atestacion": _atestacion_ejecucion(root),
        "total_artefactos": len(artefactos),
        "digest_raiz": digest_raiz,
        "artefactos": artefactos,
    }

    clave = _obtener_clave_firma(clave_firma)
    if clave is not None:
        manifiesto["firma"] = _firmar_hmac(manifiesto, clave)

    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(manifiesto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return build_result(
        tipo=TIPO,
        estado="ok",
        resumen={"verificados": len(artefactos), "superados": len(artefactos), "fallidos": 0, "advertencias": 0},
        incidencias=[],
        evidencia={
            "accion": "generar",
            "schema": SELLO_SCHEMA,
            "archivo": str(destino),
            "total_artefactos": len(artefactos),
            "digest_raiz": digest_raiz,
            "firmado": clave is not None,
            "procedencia": manifiesto["procedencia"],
            "sbom": manifiesto["sbom"],
        },
    )


def _error_sello(codigo: str, ruta_manifiesto: Path, detalle: str) -> dict[str, Any]:
    return build_result(
        tipo=TIPO,
        estado="error",
        resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
        incidencias=[
            {
                "identificador": codigo,
                "tipo": TIPO,
                "severidad": "error",
                "referencia": str(ruta_manifiesto),
                "detalle": detalle,
            }
        ],
        evidencia={"accion": "verificar", "archivo": str(ruta_manifiesto)},
    )


def _cargar_manifiesto_sello(ruta_manifiesto: Path) -> tuple[Optional[dict[str, Any]], Optional[dict[str, Any]]]:
    if not es_archivo_seguro(ruta_manifiesto):
        return None, _error_sello("SEL-002", ruta_manifiesto, "manifiesto de atestacion no encontrado")
    try:
        manifiesto = json.loads(ruta_manifiesto.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return None, _error_sello("SEL-003", ruta_manifiesto, f"manifiesto de atestacion invalido: {exc}")
    if not isinstance(manifiesto, dict) or manifiesto.get("schema") != SELLO_SCHEMA:
        return None, _error_sello("SEL-004", ruta_manifiesto, f"esquema no compatible (esperado {SELLO_SCHEMA})")
    return manifiesto, None


def _verificar_firma_sello(
    manifiesto: dict[str, Any],
    ruta_manifiesto: Path,
    clave_firma: Optional[str],
    incidencias: list[dict[str, Any]],
) -> str:
    firma = manifiesto.get("firma")
    if not isinstance(firma, dict):
        return "no_firmado"
    clave = _obtener_clave_firma(clave_firma)
    if firma.get("algoritmo") != "HMAC-SHA256" or not isinstance(firma.get("valor"), str):
        incidencias.append(
            {
                "identificador": "SEL-SIG-001",
                "tipo": TIPO,
                "severidad": "error",
                "referencia": str(ruta_manifiesto),
                "detalle": "formato o algoritmo de firma no soportado",
            }
        )
        return "invalida"
    if clave is None:
        incidencias.append(
            {
                "identificador": "SEL-SIG-002",
                "tipo": TIPO,
                "severidad": "advertencia",
                "referencia": str(ruta_manifiesto),
                "detalle": f"manifiesto firmado pero sin clave ({ENV_CLAVE_FIRMA}) para verificar",
            }
        )
        return "no_verificada_sin_clave"
    calculada = _firmar_hmac(manifiesto, clave)["valor"]
    if hmac.compare_digest(calculada, firma["valor"]):
        return "valida"
    incidencias.append(
        {
            "identificador": "SEL-SIG-003",
            "tipo": TIPO,
            "severidad": "error",
            "referencia": str(ruta_manifiesto),
            "detalle": "firma HMAC-SHA256 invalida (clave incorrecta o manifiesto alterado)",
        }
    )
    return "invalida"


def verificar_sello(
    repo: str = ".",
    *,
    archivo: Optional[str] = None,
    clave_firma: Optional[str] = None,
) -> dict[str, Any]:
    """Verifica integridad, deriva de artefactos y firma opcional de un sello."""
    root = Path(repo).resolve()
    ruta_manifiesto = _resolver_ruta_sello(root, archivo)
    manifiesto, error = _cargar_manifiesto_sello(ruta_manifiesto)
    if error is not None or manifiesto is None:
        return error

    esperados = {
        item["ruta"]: item["sha256"]
        for item in manifiesto.get("artefactos") or []
        if isinstance(item, dict) and "ruta" in item and "sha256" in item
    }
    actuales_lista = _inventariar_artefactos(root, ruta_excluir=ruta_manifiesto)
    actuales = {item["ruta"]: item["sha256"] for item in actuales_lista}

    modificados = sorted(r for r, h in esperados.items() if r in actuales and actuales[r] != h)
    ausentes = sorted(r for r in esperados if r not in actuales)
    nuevos = sorted(r for r in actuales if r not in esperados)

    digest_actual = _calcular_digest_raiz(actuales_lista)
    digest_esperado = manifiesto.get("digest_raiz")
    digest_ok = digest_actual == digest_esperado

    incidencias: list[dict[str, Any]] = []
    for rutas, sev, detalle in (
        (modificados, "error", "hash SHA-256 distinto al atestado (archivo modificado)"),
        (ausentes, "error", "archivo atestado ausente"),
        (nuevos, "advertencia", "archivo nuevo no incluido en la atestacion"),
    ):
        for ruta in rutas:
            incidencias.append(
                {
                    "identificador": f"SEL-{len(incidencias) + 10:03d}",
                    "tipo": TIPO,
                    "severidad": sev,
                    "referencia": ruta,
                    "detalle": detalle,
                }
            )

    firma_estado = _verificar_firma_sello(manifiesto, ruta_manifiesto, clave_firma, incidencias)
    atest = manifiesto.get("atestacion") if isinstance(manifiesto.get("atestacion"), dict) else {}
    sbom_esperado = atest.get("sbom_sha256")
    sbom_rel = atest.get("sbom_ruta")
    sbom_atestacion_ok: Optional[bool] = None
    if isinstance(sbom_esperado, str) and isinstance(sbom_rel, str):
        sbom_actual = sha256_archivo(root / sbom_rel) if es_archivo_seguro(root / sbom_rel) else None
        sbom_atestacion_ok = sbom_actual == sbom_esperado
        if not sbom_atestacion_ok:
            incidencias.append(
                {
                    "identificador": "SEL-SBOM-001",
                    "tipo": TIPO,
                    "severidad": "error",
                    "referencia": sbom_rel,
                    "detalle": "hash SHA-256 del SBOM difiere del atestado en el sello",
                }
            )
    fallos = sum(1 for i in incidencias if i["severidad"] == "error")
    advertencias = sum(1 for i in incidencias if i["severidad"] == "advertencia")
    verificados = len(esperados)
    superados = verificados - len(modificados) - len(ausentes)

    return build_result(
        tipo=TIPO,
        estado="ok" if not incidencias else "incidencias",
        resumen={
            "verificados": verificados,
            "superados": max(0, superados),
            "fallidos": fallos,
            "advertencias": advertencias,
        },
        incidencias=incidencias,
        evidencia={
            "accion": "verificar",
            "archivo": str(ruta_manifiesto),
            "digest_ok": digest_ok,
            "digest_esperado": digest_esperado,
            "digest_actual": digest_actual,
            "firma_estado": firma_estado,
            "sbom_atestacion_ok": sbom_atestacion_ok,
            "modificados": modificados,
            "ausentes": ausentes,
            "nuevos": nuevos,
        },
    )
