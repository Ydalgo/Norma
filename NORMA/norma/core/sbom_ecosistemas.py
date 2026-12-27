# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Analizadores SBOM stdlib para Rust, Go, Java (Maven), C# (NuGet) y PHP (Composer)."""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from .sbom_base import Dependencia, Hallazgo, Resuelta, _leer

_RE_TOML_KV = re.compile(r'^\s*([A-Za-z0-9_.-]+)\s*=\s*(.+?)\s*$')
_RE_CARGO_LOCK_PKG = re.compile(
    r'\[\[package\]\].*?name\s*=\s*"([^"]+)".*?version\s*=\s*"([^"]+)"',
    re.DOTALL,
)
_RE_GO_REQ_LINE = re.compile(r'^\s*([A-Za-z0-9._/@-]+)\s+(v[^\s]+)')


def _limpiar_valor_toml(crudo: str) -> str:
    txt = crudo.split("#", 1)[0].strip()
    if txt.startswith('"') and '"' in txt[1:]:
        return txt[1 : txt.index('"', 1)]
    if txt.startswith("'") and "'" in txt[1:]:
        return txt[1 : txt.index("'", 1)]
    m = re.search(r'version\s*=\s*["\']([^"\']+)["\']', txt)
    return m.group(1) if m else txt


def parse_cargo_toml(desc, _raiz: Path, ruta: Path, rel: str) -> None:
    """Extrae metadatos y dependencias declaradas de `Cargo.toml`."""
    texto = _leer(ruta, rel, desc)
    if texto is None:
        return
    desc.ficheros.append(rel)
    seccion = ""
    for linea in texto.splitlines():
        limpia = linea.strip()
        if not limpia or limpia.startswith("#"):
            continue
        if limpia.startswith("[") and limpia.endswith("]"):
            seccion = limpia[1:-1].strip().lower()
            continue
        m = _RE_TOML_KV.match(limpia)
        if not m:
            continue
        clave, val_raw = m.group(1), m.group(2)
        val = _limpiar_valor_toml(val_raw)
        if seccion == "package":
            if clave == "name" and not desc.raiz_paquete.get("nombre"):
                desc.raiz_paquete = {
                    "nombre": val, "version": "", "licencia": "",
                    "descarga": "", "homepage": "", "origen": rel,
                }
            elif clave == "version" and desc.raiz_paquete.get("origen") == rel:
                desc.raiz_paquete["version"] = val
            elif clave == "license" and desc.raiz_paquete.get("origen") == rel:
                desc.raiz_paquete["licencia"] = val
        elif seccion in ("dependencies", "dev-dependencies", "build-dependencies"):
            alcance = "runtime" if seccion == "dependencies" else (
                "desarrollo" if seccion == "dev-dependencies" else "construccion"
            )
            desc.dependencias.append(
                Dependencia(ecosistema="cargo", nombre=clave.lower(), especificador=val, alcance=alcance, origen=rel)
            )


def parse_cargo_lock(desc, _raiz: Path, ruta: Path, rel: str) -> None:
    """Extrae versiones fijadas en `Cargo.lock`."""
    texto = _leer(ruta, rel, desc)
    if texto is None:
        return
    desc.ficheros.append(rel)
    for m in _RE_CARGO_LOCK_PKG.finditer(texto):
        nombre = m.group(1).strip().lower()
        version = m.group(2).strip()
        if nombre and version:
            desc.resueltas[("cargo", nombre)] = Resuelta(
                ecosistema="cargo", nombre=nombre, version=version, origen=rel
            )


def parse_go_mod(desc, _raiz: Path, ruta: Path, rel: str) -> None:
    """Extrae módulo raíz y dependencias de `go.mod`."""
    texto = _leer(ruta, rel, desc)
    if texto is None:
        return
    desc.ficheros.append(rel)
    en_require = False
    for linea in texto.splitlines():
        sin_com = linea.split("//", 1)[0].strip()
        if not sin_com:
            continue
        if sin_com.startswith("module ") and not desc.raiz_paquete.get("nombre"):
            desc.raiz_paquete = {
                "nombre": sin_com[7:].strip(), "version": "", "licencia": "",
                "descarga": "", "homepage": "", "origen": rel,
            }
            continue
        if sin_com.startswith("require ("):
            en_require = True
            continue
        if en_require and sin_com == ")":
            en_require = False
            continue
        candidata = sin_com[8:].strip() if sin_com.startswith("require ") else (sin_com if en_require else "")
        if not candidata:
            continue
        m = _RE_GO_REQ_LINE.match(candidata)
        if m:
            nombre, version = m.group(1), m.group(2)
            desc.dependencias.append(
                Dependencia(ecosistema="go", nombre=nombre, especificador=version, alcance="runtime", origen=rel)
            )
            desc.resueltas[("go", nombre)] = Resuelta(
                ecosistema="go", nombre=nombre, version=version, origen=rel, directa=True
            )


def _sin_ns(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def parse_pom_xml(desc, _raiz: Path, ruta: Path, rel: str) -> None:
    """Extrae dependencias declaradas en `pom.xml` (Maven/Java)."""
    texto = _leer(ruta, rel, desc)
    if texto is None:
        return
    desc.ficheros.append(rel)
    try:
        root_xml = ET.fromstring(texto)
    except ET.ParseError as exc:
        desc.hallazgos.append(Hallazgo("advertencia", rel, f"pom.xml no interpretable: {exc}"))
        return
    artifact = ""
    version_raiz = ""
    for hijo in root_xml:
        tag = _sin_ns(hijo.tag)
        if tag == "artifactId" and hijo.text:
            artifact = hijo.text.strip()
        elif tag == "version" and hijo.text:
            version_raiz = hijo.text.strip()
    if artifact and not desc.raiz_paquete.get("nombre"):
        desc.raiz_paquete = {
            "nombre": artifact, "version": version_raiz, "licencia": "",
            "descarga": "", "homepage": "", "origen": rel,
        }
    for elem in root_xml.iter():
        if _sin_ns(elem.tag) != "dependency":
            continue
        campos = {_sin_ns(c.tag): (c.text or "").strip() for c in elem}
        gid = campos.get("groupId", "")
        aid = campos.get("artifactId", "")
        if not aid:
            continue
        nombre = f"{gid}:{aid}" if gid else aid
        ver = campos.get("version", "")
        alcance = "desarrollo" if campos.get("scope", "").lower() == "test" else "runtime"
        desc.dependencias.append(
            Dependencia(ecosistema="maven", nombre=nombre, especificador=ver, alcance=alcance, origen=rel)
        )


def parse_csproj(desc, _raiz: Path, ruta: Path, rel: str) -> None:
    """Extrae `<PackageReference Include=... Version=... />` de `*.csproj` (NuGet/C#)."""
    texto = _leer(ruta, rel, desc)
    if texto is None:
        return
    desc.ficheros.append(rel)
    try:
        root_xml = ET.fromstring(texto)
    except ET.ParseError as exc:
        desc.hallazgos.append(Hallazgo("advertencia", rel, f"csproj no interpretable: {exc}"))
        return
    if not desc.raiz_paquete.get("nombre"):
        desc.raiz_paquete = {
            "nombre": ruta.stem, "version": "", "licencia": "",
            "descarga": "", "homepage": "", "origen": rel,
        }
    for elem in root_xml.iter():
        if _sin_ns(elem.tag) != "PackageReference":
            continue
        nombre = (elem.attrib.get("Include") or elem.attrib.get("Update") or "").strip()
        if not nombre:
            continue
        ver = (elem.attrib.get("Version") or "").strip()
        if not ver:
            for c in elem:
                if _sin_ns(c.tag) == "Version" and c.text:
                    ver = c.text.strip()
                    break
        desc.dependencias.append(
            Dependencia(ecosistema="nuget", nombre=nombre, especificador=ver, alcance="runtime", origen=rel)
        )


def parse_composer_json(desc, _raiz: Path, ruta: Path, rel: str) -> None:
    """Extrae dependencias declaradas en `composer.json` (PHP)."""
    texto = _leer(ruta, rel, desc)
    if texto is None:
        return
    desc.ficheros.append(rel)
    try:
        datos = json.loads(texto)
    except json.JSONDecodeError as exc:
        desc.hallazgos.append(Hallazgo("advertencia", rel, f"composer.json no interpretable: {exc}"))
        return
    if isinstance(datos, dict) and datos.get("name") and not desc.raiz_paquete.get("nombre"):
        lic = datos.get("license") or ""
        if isinstance(lic, list):
            lic = " OR ".join(str(x) for x in lic)
        desc.raiz_paquete = {
            "nombre": str(datos["name"]), "version": str(datos.get("version") or ""),
            "licencia": str(lic), "descarga": "", "homepage": str(datos.get("homepage") or ""),
            "origen": rel,
        }
    for clave, alcance in (("require", "runtime"), ("require-dev", "desarrollo")):
        bloque = datos.get(clave) if isinstance(datos, dict) else None
        if not isinstance(bloque, dict):
            continue
        for nombre, espec in bloque.items():
            if nombre == "php" or nombre.startswith("ext-"):
                continue
            desc.dependencias.append(
                Dependencia(ecosistema="composer", nombre=nombre.lower(), especificador=str(espec), alcance=alcance, origen=rel)
            )


def parse_composer_lock(desc, _raiz: Path, ruta: Path, rel: str) -> None:
    """Extrae versiones fijadas en `composer.lock` (PHP)."""
    texto = _leer(ruta, rel, desc)
    if texto is None:
        return
    desc.ficheros.append(rel)
    try:
        datos = json.loads(texto)
    except json.JSONDecodeError as exc:
        desc.hallazgos.append(Hallazgo("advertencia", rel, f"composer.lock no interpretable: {exc}"))
        return
    for clave in ("packages", "packages-dev"):
        lista = datos.get(clave) if isinstance(datos, dict) else None
        if not isinstance(lista, list):
            continue
        for pkg in lista:
            if not isinstance(pkg, dict):
                continue
            nombre = str(pkg.get("name") or "").strip().lower()
            ver = str(pkg.get("version") or "").strip().lstrip("v")
            if nombre and ver:
                desc.resueltas[("composer", nombre)] = Resuelta(
                    ecosistema="composer", nombre=nombre, version=ver, origen=rel
                )


def despachar_ecosistema_extra(desc, eco: str, tipo: str, raiz: Path, ruta: Path, rel: str) -> None:
    """Despacha analizadores para cargo, go, maven, nuget y composer."""
    nombre_bajo = ruta.name.lower()
    if eco == "cargo":
        if tipo == "manifiesto":
            parse_cargo_toml(desc, raiz, ruta, rel)
        elif nombre_bajo == "cargo.lock":
            parse_cargo_lock(desc, raiz, ruta, rel)
    elif eco == "go" and tipo == "manifiesto":
        parse_go_mod(desc, raiz, ruta, rel)
    elif eco == "maven" and tipo == "manifiesto":
        parse_pom_xml(desc, raiz, ruta, rel)
    elif eco == "nuget" and nombre_bajo.endswith(".csproj"):
        parse_csproj(desc, raiz, ruta, rel)
    elif eco == "composer":
        if tipo == "manifiesto":
            parse_composer_json(desc, raiz, ruta, rel)
        elif nombre_bajo == "composer.lock":
            parse_composer_lock(desc, raiz, ruta, rel)
