# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Analizadores SBOM del ecosistema npm (SEC-SUP-001/002/003).

Manifiesto: package.json. Lock analizado: package-lock.json (v1-v3).
yarn.lock y pnpm-lock.yaml estan catalogados sin analizador en v1.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .sbom_base import Dependencia, Hallazgo, Resuelta, _leer, _local, _norm_npm

# --- npm -------------------------------------------------------------------

def _parse_package_json(desc, raiz, ruta: Path, rel: str):
    texto = _leer(ruta, rel, desc)
    if texto is None:
        return
    desc.ficheros.append(rel)
    try:
        datos = json.loads(texto)
    except json.JSONDecodeError as exc:
        desc.hallazgos.append(Hallazgo(
            "advertencia", rel, f"package.json no interpretable: {exc}"))
        return
    _info_raiz_pkg(desc, raiz, rel, datos)
    base = ruta.parent
    for seccion, alcance in (
        ("dependencies", "runtime"),
        ("devDependencies", "desarrollo"),
        ("peerDependencies", "desarrollo"),
        ("optionalDependencies", "desarrollo"),
    ):
        entradas = datos.get(seccion) or {}
        if not isinstance(entradas, dict):
            continue
        for nombre, espec in entradas.items():
            espec_txt = str(espec or "")
            dep = Dependencia(
                ecosistema="npm", nombre=_norm_npm(nombre),
                especificador=espec_txt, alcance=alcance, origen=rel)
            for prefijo in ("file:", "link:", "portal:"):
                if espec_txt.startswith(prefijo):
                    rel_local, fuera = _local(raiz, base, espec_txt[len(prefijo):])
                    dep.local_rel, dep.local_fuera = rel_local, fuera
                    break
            desc.dependencias.append(dep)


def _info_raiz_pkg(desc, raiz, rel: str, datos: dict):
    nombre = str(datos.get("name") or "")
    if nombre and not desc.raiz_paquete.get("nombre"):
        licencia = datos.get("license")
        if isinstance(licencia, dict):
            licencia = str(licencia.get("type") or "")
        repo = datos.get("repository")
        url_repo = ""
        if isinstance(repo, dict):
            url_repo = str(repo.get("url") or "")
        elif isinstance(repo, str):
            url_repo = repo
        url_repo = re.sub(r"^git\+", "", url_repo).removesuffix(".git")
        desc.raiz_paquete = {
            "nombre": nombre,
            "version": str(datos.get("version") or ""),
            "licencia": str(licencia or ""),
            "descarga": url_repo,
            "homepage": str(datos.get("homepage") or url_repo),
            "origen": rel,
        }


def _lock_npm(desc, raiz, ruta: Path, rel: str):
    texto = _leer(ruta, rel, desc)
    if texto is None:
        return
    desc.ficheros.append(rel)
    try:
        datos = json.loads(texto)
    except json.JSONDecodeError as exc:
        desc.hallazgos.append(Hallazgo(
            "advertencia", rel, f"package-lock.json no interpretable: {exc}"))
        return
    paquetes = datos.get("packages")
    if isinstance(paquetes, dict):
        for clave, valor in paquetes.items():
            if not clave or "node_modules/" not in clave or not isinstance(valor, dict):
                continue
            nombre = clave.rsplit("node_modules/", 1)[1]
            version = str(valor.get("version") or "")
            if nombre and version:
                k = ("npm", _norm_npm(nombre))
                directa = clave == f"node_modules/{nombre}"
                desc.resueltas[k] = Resuelta(
                    "npm", k[1], version, rel,
                    url=str(valor.get("resolved") or ""), directa=directa)
        return
    dependencias = datos.get("dependencies")
    if isinstance(dependencias, dict):
        def aplanar(entradas, directa):
            for nombre, valor in entradas.items():
                if not isinstance(valor, dict):
                    continue
                version = str(valor.get("version") or "")
                if version:
                    k = ("npm", _norm_npm(nombre))
                    desc.resueltas[k] = Resuelta(
                        "npm", k[1], version, rel,
                        url=str(valor.get("resolved") or ""), directa=directa)
                nested = valor.get("dependencies")
                if isinstance(nested, dict):
                    aplanar(nested, False)
        aplanar(dependencias, True)


