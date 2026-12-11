# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Analizadores SBOM del ecosistema Python (SEC-SUP-001/002/003).

Manifiestos: pyproject.toml, requirements*.txt, Pipfile, setup.cfg.
setup.py no se analiza (exigiria ejecutar codigo; SEC-SUP-006).
Locks: poetry.lock, uv.lock, Pipfile.lock. Solo biblioteca estandar;
sin tomllib (Python < 3.11) se usa un extractor minimo de arrays.
"""

from __future__ import annotations

import configparser
import json
import re
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11
    tomllib = None

from .sbom_base import Dependencia, Hallazgo, Resuelta, _leer, _local, _norm_python

# --- Python: requisito PEP 508 (subconjunto) -------------------------------

_RE_REQ = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[([^\]]*)\])?\s*(.*)$")


def _parse_requisito(texto: str) -> dict | None:
    partes = texto.split(";", 1)
    marcador = partes[1].strip() if len(partes) > 1 else ""
    principal = partes[0].strip()
    coincidencia = _RE_REQ.match(principal)
    if not coincidencia:
        return None
    nombre, extras_txt, resto = coincidencia.groups()
    extras = tuple(e.strip() for e in (extras_txt or "").split(",") if e.strip())
    resto = (resto or "").strip()
    url = ""
    if resto.startswith("@"):
        url = resto[1:].strip()
        especificador = ""
    else:
        especificador = resto
    return {
        "nombre": nombre, "extras": extras, "especificador": especificador,
        "url": url, "marcador": marcador,
    }


def _pin_exacto(especificador: str) -> str:
    coincidencia = re.fullmatch(r"==\s*([^\s,;]+)", especificador or "")
    if not coincidencia:
        return ""
    version = coincidencia.group(1)
    if version.endswith(".*") or "*" in version:
        return ""
    return version


def _registrar_python(desc, raiz, base, rel, texto_req, alcance, hash_declarado=""):
    datos = _parse_requisito(texto_req)
    if datos is None:
        desc.hallazgos.append(Hallazgo(
            "advertencia", rel,
            f"requisito no interpretable, no verificable: {texto_req.strip()[:80]}"))
        return
    nombre = _norm_python(datos["nombre"])
    dep = Dependencia(
        ecosistema="python", nombre=nombre,
        especificador=datos["especificador"], alcance=alcance, origen=rel,
        extras=datos["extras"], marcador=datos["marcador"],
        hash_declarado=hash_declarado,
    )
    url = datos["url"]
    if url:
        if url.startswith(("file:", "./", "../", "/")):
            rel_local, fuera = _local(raiz, base, url)
            dep.local_rel, dep.local_fuera = rel_local, fuera
            dep.especificador = f"@{url}"
        else:
            dep.especificador = f"@{url}"
    desc.dependencias.append(dep)


def _lines_logicas(texto: str):
    acumulada = ""
    for linea in texto.splitlines():
        if acumulada:
            acumulada += linea
        else:
            acumulada = linea
        if acumulada.rstrip().endswith("\\"):
            acumulada = acumulada.rstrip()[:-1]
            continue
        yield acumulada
        acumulada = ""
    if acumulada:
        yield acumulada


def _parse_requirements(desc, raiz, ruta: Path, rel: str, alcance, vistos):
    if rel in vistos:
        return
    vistos.add(rel)
    texto = _leer(ruta, rel, desc)
    if texto is None:
        return
    desc.ficheros.append(rel)
    base = ruta.parent
    for cruda in _lines_logicas(texto):
        linea = cruda.split(" #", 1)[0].strip()
        if not linea or linea.startswith("#"):
            continue
        hashes = re.findall(r"--hash=([a-z0-9]+):([0-9a-fA-F]+)", linea)
        hash_declarado = ""
        for algoritmo, valor in hashes:
            if algoritmo.lower() == "sha256":
                hash_declarado = f"sha256:{valor.lower()}"
        linea_req = re.sub(r"--hash=\S+", "", linea).strip()
        if linea_req.startswith(("-r ", "--requirement")):
            destino = linea_req.split(None, 1)[1].strip()
            sub = base / destino
            if sub.is_file():
                sub_rel = sub.resolve().relative_to(raiz).as_posix()
                _parse_requirements(desc, raiz, sub, sub_rel, alcance, vistos)
            else:
                desc.hallazgos.append(Hallazgo(
                    "advertencia", rel,
                    f"fichero -r no encontrado ({destino}); dependencias no verificadas"))
            continue
        if linea_req.startswith(("-c ", "--constraint")):
            destino = linea_req.split(None, 1)[1].strip()
            sub = base / destino
            if sub.is_file():
                sub_rel = sub.resolve().relative_to(raiz).as_posix()
                _parse_requirements(desc, raiz, sub, sub_rel, "desarrollo", vistos)
            continue
        if linea_req.startswith(("-e ", "--editable", "-e=", "--editable=")):
            destino = re.split(r"[=\s]+", linea_req, maxsplit=1)[-1].strip()
            base_nombre = Path(destino.rstrip("/")).name or destino
            dep = Dependencia(
                ecosistema="python", nombre=_norm_python(base_nombre),
                especificador=f"-e {destino}", alcance=alcance, origen=rel)
            if not re.match(r"^[a-z]+://", destino):
                rel_local, fuera = _local(raiz, base, destino)
                dep.local_rel, dep.local_fuera = rel_local, fuera
            desc.dependencias.append(dep)
            continue
        if linea_req.startswith("-"):
            continue
        _registrar_python(desc, raiz, base, rel, linea_req, alcance, hash_declarado)

def _cadenas(texto: str) -> list:
    return [a or b for a, b in _TOML_CADENA.findall(texto)]


_TOML_SECCION = re.compile(r"^\s*\[([^\]]+)\]\s*(?:#.*)?$")
_TOML_CADENA = re.compile(r'"([^"\n]*)"|\'([^\'\n]*)\'')


def _toml_minimo(texto: str) -> dict:
    """Extractor minimo (Python < 3.11): solo lo que usa el analizador."""
    datos: dict = {"project": {}, "_grupos": {}, "_build": {}}
    seccion = ""
    lineas = texto.splitlines()
    i = 0
    while i < len(lineas):
        linea = lineas[i]
        i += 1
        cab = _TOML_SECCION.match(linea)
        if cab:
            seccion = cab.group(1).strip()
            continue
        limpia = linea.strip()
        if seccion == "project":
            for clave in ("name", "version"):
                m = re.match(rf'{clave}\s*=\s*"([^"]+)"', limpia)
                if m:
                    datos["project"][clave] = m.group(1)
            m = re.match(r"dependencies\s*=\s*\[(.*)", linea)
            if m:
                bloque = m.group(1)
                while "]" not in bloque and i < len(lineas):
                    bloque += "\n" + lineas[i]
                    i += 1
                datos["project"]["dependencies"] = _cadenas(bloque.split("]", 1)[0])
        elif seccion in ("project.optional-dependencies", "dependency-groups"):
            m = re.match(r'"?([\w.-]+)"?\s*=\s*\[(.*)', linea)
            if m:
                bloque = m.group(2)
                while "]" not in bloque and i < len(lineas):
                    bloque += "\n" + lineas[i]
                    i += 1
                datos["_grupos"][m.group(1)] = _cadenas(bloque.split("]", 1)[0])
        elif seccion == "build-system":
            m = re.match(r"requires\s*=\s*\[(.*)", linea)
            if m:
                bloque = m.group(1)
                while "]" not in bloque and i < len(lineas):
                    bloque += "\n" + lineas[i]
                    i += 1
                datos["_build"]["requires"] = _cadenas(bloque.split("]", 1)[0])
    return datos


def _info_raiz_toml(desc, raiz, ruta: Path, rel: str, datos: dict):
    proyecto = datos.get("project") or {}
    urls = proyecto.get("urls") or {}
    nombre = proyecto.get("name") or ""
    if nombre and not desc.raiz_paquete.get("nombre"):
        licencia = ""
        lic = proyecto.get("license")
        if isinstance(lic, dict):
            licencia = str(lic.get("text") or lic.get("file") or "")
        elif isinstance(lic, str):
            licencia = lic
        desc.raiz_paquete = {
            "nombre": str(nombre),
            "version": str(proyecto.get("version") or ""),
            "licencia": licencia,
            "descarga": str(urls.get("Repository") or urls.get("Homepage") or ""),
            "homepage": str(urls.get("Homepage") or urls.get("Repository") or ""),
            "origen": rel,
        }


def _parse_pyproject(desc, raiz, ruta: Path, rel: str):
    texto = _leer(ruta, rel, desc)
    if texto is None:
        return
    desc.ficheros.append(rel)
    if tomllib is not None:
        try:
            datos = tomllib.loads(texto)
        except tomllib.TOMLDecodeError as exc:
            desc.hallazgos.append(Hallazgo(
                "advertencia", rel, f"pyproject.toml no interpretable: {exc}"))
            return
    else:
        datos = _toml_minimo(texto)
    _info_raiz_toml(desc, raiz, ruta, rel, datos)
    proyecto = datos.get("project") or {}
    base = ruta.parent
    for req in proyecto.get("dependencies") or []:
        if isinstance(req, str):
            _registrar_python(desc, raiz, base, rel, req, "runtime")
    grupos = {}
    opcionales = proyecto.get("optional-dependencies")
    if isinstance(opcionales, dict):
        grupos.update(opcionales)
    deps_grupo = datos.get("dependency-groups")
    if isinstance(deps_grupo, dict):
        grupos.update(deps_grupo)
    grupos.update(datos.get("_grupos") or {})
    for lista in grupos.values():
        if isinstance(lista, list):
            for req in lista:
                if isinstance(req, str):
                    _registrar_python(desc, raiz, base, rel, req, "desarrollo")
    build = datos.get("build-system") or {}
    for req in (build.get("requires") or []) + ((datos.get("_build") or {}).get("requires") or []):
        if isinstance(req, str):
            _registrar_python(desc, raiz, base, rel, req, "construccion")


def _parse_pipfile(desc, raiz, ruta: Path, rel: str):
    texto = _leer(ruta, rel, desc)
    if texto is None:
        return
    desc.ficheros.append(rel)
    if tomllib is None:
        desc.hallazgos.append(Hallazgo(
            "advertencia", rel,
            "Pipfile sin tomllib (Python < 3.11): no verificable en esta version"))
        return
    try:
        datos = tomllib.loads(texto)
    except tomllib.TOMLDecodeError as exc:
        desc.hallazgos.append(Hallazgo(
            "advertencia", rel, f"Pipfile no interpretable: {exc}"))
        return
    base = ruta.parent
    for seccion, alcance in (("packages", "runtime"), ("dev-packages", "desarrollo")):
        entradas = datos.get(seccion) or {}
        if isinstance(entradas, dict):
            for nombre, valor in entradas.items():
                espec = valor.get("version", "") if isinstance(valor, dict) else str(valor or "")
                req = nombre if espec in ("", "*") else f"{nombre}{espec}"
                _registrar_python(desc, raiz, base, rel, req, alcance)


def _parse_setup_cfg(desc, raiz, ruta: Path, rel: str):
    texto = _leer(ruta, rel, desc)
    if texto is None:
        return
    desc.ficheros.append(rel)
    parser = configparser.ConfigParser(interpolation=None)
    try:
        parser.read_string(texto)
    except configparser.Error as exc:
        desc.hallazgos.append(Hallazgo(
            "advertencia", rel, f"setup.cfg no interpretable: {exc}"))
        return
    base = ruta.parent
    for seccion, clave, alcance in (
        ("options", "install_requires", "runtime"),
        ("options.extras_require", "develop", "desarrollo"),
        ("options.extras_require", "dev", "desarrollo"),
        ("options.extras_require", "test", "desarrollo"),
        ("options.extras_require", "testing", "desarrollo"),
    ):
        if parser.has_option(seccion, clave):
            for linea in parser.get(seccion, clave).splitlines():
                linea = linea.strip()
                if linea and not linea.startswith("#"):
                    _registrar_python(desc, raiz, base, rel, linea, alcance)


def _locks_python_toml(desc, raiz, ruta: Path, rel: str):
    texto = _leer(ruta, rel, desc)
    if texto is None:
        return
    desc.ficheros.append(rel)
    entradas = []
    if tomllib is not None:
        try:
            datos = tomllib.loads(texto)
        except tomllib.TOMLDecodeError as exc:
            desc.hallazgos.append(Hallazgo(
                "advertencia", rel, f"lockfile no interpretable: {exc}"))
            return
        for paquete in datos.get("package") or []:
            if isinstance(paquete, dict) and paquete.get("name"):
                fuente = paquete.get("source") or {}
                if isinstance(fuente, dict) and fuente.get("type") in ("editable", "virtual"):
                    continue  # el propio proyecto en uv.lock
                entradas.append((str(paquete["name"]), str(paquete.get("version") or "")))
    else:
        actual = {}
        for linea in texto.splitlines():
            if linea.strip() == "[[package]]":
                if actual.get("name"):
                    entradas.append((actual["name"], actual.get("version", "")))
                actual = {}
            m = re.match(r'\s*(name|version)\s*=\s*"([^"]+)"', linea)
            if m:
                actual[m.group(1)] = m.group(2)
        if actual.get("name"):
            entradas.append((actual["name"], actual.get("version", "")))
    for nombre, version in entradas:
        if version:
            clave = ("python", _norm_python(nombre))
            desc.resueltas[clave] = Resuelta("python", clave[1], version, rel)


def _locks_python_json(desc, raiz, ruta: Path, rel: str):
    texto = _leer(ruta, rel, desc)
    if texto is None:
        return
    desc.ficheros.append(rel)
    try:
        datos = json.loads(texto)
    except json.JSONDecodeError as exc:
        desc.hallazgos.append(Hallazgo(
            "advertencia", rel, f"Pipfile.lock no interpretable: {exc}"))
        return
    for seccion in ("default", "develop"):
        entradas = datos.get(seccion) or {}
        if isinstance(entradas, dict):
            for nombre, valor in entradas.items():
                version = str((valor or {}).get("version") or "").lstrip("=").strip()
                if version:
                    clave = ("python", _norm_python(nombre))
                    desc.resueltas[clave] = Resuelta("python", clave[1], version, rel)


