# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Comprobacion offline de vulnerabilidades conocidas sobre SBOM SPDX 2.3 (SEC-SUP-004).

Cruza los paquetes de un documento SPDX 2.3 contra una base local JSON de
avisos (`seguridad.vulns_db` en `.norma/config.json`). No realiza llamadas
de red ni requiere dependencias externas.

Esquema esperado del fichero JSON de avisos:
{
  "avisos": [
    {
      "id": "CVE-2024-0001",
      "ecosistema": "python",
      "paquete": "requests",
      "versiones_afectadas": ["2.31.0"],
      "menor_que": "2.32.0",
      "version_corregida": "2.32.0",
      "severidad": "alta",
      "resumen": "Descripcion breve"
    }
  ]
}
"""

from __future__ import annotations

import json
import re
from pathlib import Path

_SEVERIDADES_ERROR = frozenset({"critica", "critical", "alta", "high", "error"})
_RE_PURL = re.compile(r"^pkg:([^/]+)/([^@?]+)(?:@([^?#]+))?")


def _normalizar_nombre(ecosistema: str, nombre: str) -> str:
    limpio = nombre.strip().lower()
    if ecosistema == "python":
        return re.sub(r"[-_.]+", "-", limpio)
    return limpio


def _normalizar_eco(eco: str) -> str:
    bajo = eco.strip().lower()
    if bajo in ("pypi", "py", "python"):
        return "python"
    return bajo


def _tupla_version(version: str):
    """Convierte una version simple (p. ej. 2.31.0) en tupla entera para comparar."""
    partes = re.findall(r"\d+", version or "")
    if not partes:
        return None
    return tuple(int(p) for p in partes[:4])


def _version_afectada(version: str, aviso: dict) -> bool:
    if not version:
        return False
    afectadas = aviso.get("versiones_afectadas")
    if isinstance(afectadas, list) and version in [str(v).strip() for v in afectadas]:
        return True
    limite = aviso.get("menor_que")
    if isinstance(limite, str) and limite.strip():
        v_act = _tupla_version(version)
        v_lim = _tupla_version(limite.strip())
        if v_act is not None and v_lim is not None and v_act < v_lim:
            return True
    return False


def _extraer_paquetes_spdx(sbom_doc: dict) -> list[tuple[str, str, str]]:
    """Extrae tuplas (ecosistema, nombre_normalizado, version) de un SBOM SPDX 2.3."""
    extraidos = []
    for pkg in sbom_doc.get("packages") or []:
        if not isinstance(pkg, dict):
            continue
        version = str(pkg.get("versionInfo") or "").strip()
        encontrado = False
        for ref in pkg.get("externalRefs") or []:
            if not isinstance(ref, dict):
                continue
            if ref.get("referenceType") == "purl":
                m = _RE_PURL.match(str(ref.get("referenceLocator") or "").strip())
                if m:
                    eco = _normalizar_eco(m.group(1))
                    nombre = _normalizar_nombre(eco, m.group(2))
                    ver = (m.group(3) or version).strip()
                    extraidos.append((eco, nombre, ver))
                    encontrado = True
                    break
        if not encontrado:
            nombre = str(pkg.get("name") or "").strip().lower()
            if nombre and version:
                extraidos.append(("", nombre, version))
    return extraidos


def evaluar_vulns_offline(sbom_doc: dict, vulns_path: Path | None, referencia_sbom: str):
    """Evalua un SBOM SPDX 2.3 contra una base local de avisos.

    Devuelve None si no hay base configurada o no existe; en otro caso
    devuelve {"fallo": bool, "incidencias": [(severidad, referencia, detalle), ...]}.
    """
    if vulns_path is None or not vulns_path.is_file():
        return None
    try:
        datos = json.loads(vulns_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return {
            "fallo": False,
            "incidencias": [
                (
                    "advertencia",
                    str(vulns_path.name),
                    f"base offline de vulnerabilidades invalida (no verificable): {exc}",
                )
            ],
        }
    avisos = datos.get("avisos") if isinstance(datos, dict) else None
    if not isinstance(avisos, list):
        return {
            "fallo": False,
            "incidencias": [
                (
                    "advertencia",
                    str(vulns_path.name),
                    "base offline de vulnerabilidades sin lista 'avisos' (no verificable)",
                )
            ],
        }

    paquetes = _extraer_paquetes_spdx(sbom_doc)
    incidencias = []
    fallo = False
    for aviso in avisos:
        if not isinstance(aviso, dict):
            continue
        aviso_id = str(aviso.get("id") or "AVISO-SIN-ID").strip()
        eco_aviso = _normalizar_eco(str(aviso.get("ecosistema") or ""))
        pkg_aviso = _normalizar_nombre(eco_aviso, str(aviso.get("paquete") or ""))
        if not pkg_aviso:
            continue
        sev_raw = str(aviso.get("severidad") or "media").strip().lower()
        es_error = sev_raw in _SEVERIDADES_ERROR
        corregida = str(aviso.get("version_corregida") or "").strip()
        resumen = str(aviso.get("resumen") or "").strip()

        for eco_pkg, nombre_pkg, version_pkg in paquetes:
            if eco_aviso and eco_pkg and eco_aviso != eco_pkg:
                continue
            if nombre_pkg != pkg_aviso:
                continue
            if not _version_afectada(version_pkg, aviso):
                continue
            if es_error:
                fallo = True
            extra_fix = f"; corregir a >= {corregida}" if corregida else ""
            extra_res = f" ({resumen})" if resumen else ""
            incidencias.append(
                (
                    "error" if es_error else "advertencia",
                    referencia_sbom,
                    f"SEC-SUP-004 {aviso_id} [{sev_raw}] en {nombre_pkg}@{version_pkg}{extra_fix}{extra_res}",
                )
            )
    return {"fallo": fallo, "incidencias": incidencias}
