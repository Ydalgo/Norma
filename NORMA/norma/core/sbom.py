# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Generador y comprobador de SBOM SPDX 2.3 (SEC-SUP-001/002/003).

Perfil completo en UNIVERSALES/cadena_suministro.md. Resumen operativo:
manifiesto (declara) != lockfile (fija) != SBOM (describe componentes
identificados y su estado). Cada dependencia se clasifica como
`declarada`, `resuelta` (fijada en lockfile) o `verificada` (fichero
local presente en el arbol y analizado); jamas se afirma un estado
superior al demostrado ni se inventan versiones o hashes: los hashes
declarados en manifiestos/locks se citan en `comment`, y `checksums`
solo aparece con SHA-256 calculado sobre un fichero real del proyecto.

Determinismo: mismo arbol y configuracion producen el mismo documento
salvo `creationInfo.created` (unico campo temporal, asi declarado).
Solo biblioteca estandar y sin red; compatible con Python >= 3.9.
Los analizadores por ecosistema viven en `sbom_py` y `sbom_npm`.
"""

from __future__ import annotations

import fnmatch
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from .sbom_base import (
    CATALOGO,
    LOCKS_NO_ANALIZADOS,
    SBOM_NOMBRES,
    SPDX_VERSION,
    Descubrimiento,
    Hallazgo,
    _excluido,
    _sha256,
    _slug,
)
from .walker import listar_archivos
from .sbom_ecosistemas import despachar_ecosistema_extra
from .sbom_npm import _lock_npm, _parse_package_json
from .sbom_py import (
    _locks_python_json,
    _locks_python_toml,
    _parse_pipfile,
    _parse_pyproject,
    _parse_requirements,
    _parse_setup_cfg,
    _pin_exacto,
)


def _version_sbom() -> str:
    try:
        from .. import __version__

        return str(__version__)
    except (ImportError, AttributeError):
        return "desconocida"



def ruta_sbom_defecto(raiz: Path, sbom_rel: str | None = None) -> str:
    """Ruta relativa del SBOM: la configurada o la convencional si existe."""
    if sbom_rel:
        return sbom_rel
    for nombre in SBOM_NOMBRES:
        if (raiz / nombre).is_file():
            return nombre
    return SBOM_NOMBRES[0]



def _recorrer(raiz: Path, patrones):
    for ruta in listar_archivos(raiz, excluir=patrones):
        rel = ruta.relative_to(raiz).as_posix()
        if not _excluido(rel, patrones):
            yield ruta, rel



def _clasificar(nombre_fichero: str):
    bajo = nombre_fichero.lower()
    for eco, datos in CATALOGO.items():
        for patron in datos["locks"]:
            if fnmatch.fnmatch(bajo, patron.lower()):
                return eco, "lock"
        for patron in datos["manifiestos"]:
            if fnmatch.fnmatch(bajo, patron.lower()):
                return eco, "manifiesto"
    return None, None




# --- Descubrimiento --------------------------------------------------------

def descubrir(raiz, excluir=(), sbom_rel: str | None = None) -> Descubrimiento:
    raiz_path = Path(raiz).resolve()
    desc = Descubrimiento()
    sbom_path = ruta_sbom_defecto(raiz_path, sbom_rel)
    vistos_req: set = set()
    for ruta, rel in _recorrer(raiz_path, excluir):
        if rel == sbom_path:
            continue  # el propio SBOM nunca se analiza a si mismo
        eco, tipo = _clasificar(ruta.name)
        if eco is None:
            continue
        datos_eco = CATALOGO[eco]
        if not datos_eco["implementado"]:
            desc.no_soportados.append((eco, rel))
            continue
        desc.manifiesto_impl += 1 if tipo == "manifiesto" else 0
        nombre_bajo = ruta.name.lower()
        if eco == "python":
            if tipo == "manifiesto":
                if nombre_bajo == "pyproject.toml":
                    _parse_pyproject(desc, raiz_path, ruta, rel)
                elif nombre_bajo.startswith("requirements"):
                    _parse_requirements(
                        desc, raiz_path, ruta, rel, "runtime", vistos_req)
                elif nombre_bajo == "pipfile":
                    _parse_pipfile(desc, raiz_path, ruta, rel)
                elif nombre_bajo == "setup.cfg":
                    _parse_setup_cfg(desc, raiz_path, ruta, rel)
                elif nombre_bajo == "setup.py":
                    desc.hallazgos.append(Hallazgo(
                        "advertencia", rel,
                        "setup.py no analizable sin ejecutar codigo "
                        "(SEC-SUP-006); dependencias no verificadas"))
            else:
                if nombre_bajo in ("poetry.lock", "uv.lock"):
                    _locks_python_toml(desc, raiz_path, ruta, rel)
                elif nombre_bajo == "pipfile.lock":
                    _locks_python_json(desc, raiz_path, ruta, rel)
        elif eco == "npm":
            if tipo == "manifiesto":
                _parse_package_json(desc, raiz_path, ruta, rel)
            elif nombre_bajo == "package-lock.json":
                _lock_npm(desc, raiz_path, ruta, rel)
            elif nombre_bajo in LOCKS_NO_ANALIZADOS:
                desc.hallazgos.append(Hallazgo(
                    "advertencia", rel,
                    "lockfile yarn/pnpm catalogado pero sin analizador en "
                    "esta version; dependencias declaradas no resueltas"))
        elif eco in ("cargo", "go", "maven", "nuget", "composer"):
            despachar_ecosistema_extra(desc, eco, tipo, raiz_path, ruta, rel)
    if not desc.raiz_paquete.get("nombre") and desc.manifiesto_impl:
        desc.raiz_paquete = {
            "nombre": raiz_path.name, "version": "", "licencia": "",
            "descarga": "", "homepage": "", "origen": "",
        }
    return desc


# --- Fusion y estado --------------------------------------------------------

def _fusionar(desc: Descubrimiento) -> list:
    fusion: dict = {}
    for dep in desc.dependencias:
        clave = (dep.ecosistema, dep.nombre)
        entrada = fusion.get(clave)
        if entrada is None:
            entrada = {
                "ecosistema": dep.ecosistema, "nombre": dep.nombre,
                "especificadores": {dep.especificador} if dep.especificador else set(),
                "alcance": dep.alcance,
                "origenes": {dep.origen}, "extras": set(dep.extras),
                "marcadores": {dep.marcador} if dep.marcador else set(),
                "hashes": {dep.hash_declarado} if dep.hash_declarado else set(),
                "local_rel": dep.local_rel, "local_fuera": dep.local_fuera,
                "pines": set(),
            }
            fusion[clave] = entrada
        else:
            if dep.especificador:
                entrada["especificadores"].add(dep.especificador)
            entrada["origenes"].add(dep.origen)
            entrada["extras"].update(dep.extras)
            if dep.marcador:
                entrada["marcadores"].add(dep.marcador)
            if dep.hash_declarado:
                entrada["hashes"].add(dep.hash_declarado)
            if entrada["local_rel"] is None and dep.local_rel:
                entrada["local_rel"] = dep.local_rel
                entrada["local_fuera"] = False
            elif dep.local_fuera:
                entrada["local_fuera"] = True
            if dep.alcance == "runtime":
                entrada["alcance"] = "runtime"
            elif dep.alcance == "desarrollo" and entrada["alcance"] == "construccion":
                entrada["alcance"] = "desarrollo"
        if dep.ecosistema == "python":
            pin = _pin_exacto(dep.especificador)
            if pin:
                entrada["pines"].add(pin)
    # Entradas de lock sin declarar: transitivas.
    for (eco, nombre), resuelta in desc.resueltas.items():
        if (eco, nombre) not in fusion:
            fusion[(eco, nombre)] = {
                "ecosistema": eco, "nombre": nombre, "especificadores": set(),
                "alcance": "runtime", "origenes": {resuelta.origen},
                "extras": set(), "marcadores": set(), "hashes": set(),
                "local_rel": None, "local_fuera": False, "pines": set(),
                "transitiva": resuelta,
            }
    resultado = []
    for clave in sorted(fusion):
        entrada = fusion[clave]
        resuelta = desc.resueltas.get(clave)
        transitiva = entrada.get("transitiva")  # solo entradas nacidas del lock
        local_rel = entrada["local_rel"]
        verificada = bool(local_rel)
        if verificada or resuelta is not None:
            estado = "verificada" if verificada else "resuelta"
        else:
            estado = "declarada"
        version = ""
        if resuelta is not None:
            version = resuelta.version
        elif len(entrada["pines"]) == 1:
            version = next(iter(entrada["pines"]))
        resultado.append({
            **entrada, "estado": estado, "version": version,
            "resuelta": resuelta, "transitiva_obj": transitiva,
        })
    return resultado


def _purl(eco: str, nombre: str, version: str) -> str:
    if eco == "python":
        base = f"pkg:pypi/{nombre}"
    elif eco == "npm":
        if nombre.startswith("@"):
            base = "pkg:npm/%40" + nombre[1:].replace("/", "%2F")
        else:
            base = f"pkg:npm/{nombre}"
    else:
        return ""
    return f"{base}@{version}" if version else base


def _comentario(entrada: dict) -> str:
    partes = [f"estado: {entrada['estado']}"]
    partes.append("origen: " + ", ".join(sorted(entrada["origenes"])))
    if entrada["especificadores"]:
        partes.append(
            "especificador declarado: " + ", ".join(sorted(entrada["especificadores"])))
    if entrada["estado"] == "resuelta" and entrada["resuelta"] is not None:
        partes.append(
            f"resuelta desde {entrada['resuelta'].origen} "
            f"(version {entrada['resuelta'].version})")
    if entrada["alcance"] != "runtime":
        partes.append(f"alcance: {entrada['alcance']}")
    if entrada["extras"]:
        partes.append("extras: " + ", ".join(sorted(entrada["extras"])))
    if entrada["marcadores"]:
        partes.append("marcador: " + "; ".join(sorted(entrada["marcadores"])))
    for h in sorted(entrada["hashes"]):
        partes.append(f"hash declarado en manifiesto: {h} (no verificado)")
    if len(entrada["pines"]) > 1:
        partes.append(
            "pines exactos en conflicto: " + ", ".join(sorted(entrada["pines"])))
    if entrada.get("local_rel"):
        partes.append(f"fichero local analizado: ./{entrada['local_rel']}")
    elif entrada.get("local_fuera"):
        partes.append("dependencia local fuera del arbol analizado: no verificada")
    if entrada.get("transitiva_obj") is not None:
        partes.append("transitiva (solo en lockfile)")
    return "; ".join(partes)


def _conteo(valor: int, femenino: str) -> str:
    return f"{valor} {femenino}{'s' if valor != 1 else ''}"


def _licencia_valida(texto: str) -> str:
    limpio = (texto or "").strip()
    if limpio and re.fullmatch(r"[A-Za-z0-9\-+.() ]+", limpio) and len(limpio) <= 120:
        return limpio
    return "NOASSERTION"


# --- Generacion -------------------------------------------------------------

def generar(raiz, excluir=(), sbom_rel: str | None = None, ahora=None) -> dict:
    raiz_path = Path(raiz).resolve()
    desc = descubrir(raiz_path, excluir, sbom_rel)
    entradas = _fusionar(desc)
    info = desc.raiz_paquete or {"nombre": raiz_path.name}
    nombre_raiz = info.get("nombre") or raiz_path.name
    version_raiz = info.get("version") or ""
    root_id = f"SPDXRef-Package-{_slug(nombre_raiz)}"
    licencia = _licencia_valida(info.get("licencia") or "")
    descarga = info.get("descarga") or "NOASSERTION"

    paquete_raiz = {
        "name": nombre_raiz,
        "SPDXID": root_id,
        "supplier": "NOASSERTION",
        "downloadLocation": descarga,
        "filesAnalyzed": True,
        "licenseDeclared": licencia,
        "licenseConcluded": licencia,
        "comment": "Paquete raiz del arbol analizado"
                   + (f" (manifiesto: {info['origen']})" if info.get("origen") else ""),
    }
    if version_raiz:
        paquete_raiz["versionInfo"] = version_raiz
    paquetes = [paquete_raiz]

    relaciones = [{
        "spdxElementId": "SPDXRef-DOCUMENT",
        "relationshipType": "DESCRIBES",
        "relatedSpdxElement": root_id,
    }]
    ficheros = []
    for rel in sorted(set(desc.ficheros)):
        ruta = raiz_path / rel
        if not ruta.is_file():
            continue
        fid = f"SPDXRef-File-{_slug(rel)}"
        ficheros.append({
            "fileName": f"./{rel}",
            "SPDXID": fid,
            "checksums": [{"algorithm": "SHA256", "value": _sha256(ruta)}],
        })
        relaciones.append({
            "spdxElementId": root_id,
            "relationshipType": "CONTAINS",
            "relatedSpdxElement": fid,
        })

    conteos = {"declarada": 0, "resuelta": 0, "verificada": 0}
    for entrada in entradas:
        eco, nombre = entrada["ecosistema"], entrada["nombre"]
        pid = f"SPDXRef-Package-{_slug(eco + '-' + nombre)}"
        paquete = {
            "name": nombre,
            "SPDXID": pid,
            "supplier": "NOASSERTION",
            "downloadLocation": entrada["resuelta"].url
            if entrada["resuelta"] is not None and entrada["resuelta"].url
            else "NOASSERTION",
            "filesAnalyzed": False,
        }
        if entrada["version"]:
            paquete["versionInfo"] = entrada["version"]
        if entrada["estado"] == "verificada" and entrada.get("local_rel"):
            ruta_local = raiz_path / entrada["local_rel"]
            if ruta_local.is_file():
                paquete["checksums"] = [{
                    "algorithm": "SHA256", "value": _sha256(ruta_local)}]
        purl = _purl(eco, nombre, entrada["version"]
                     if entrada["estado"] in ("resuelta",) else
                     (entrada["version"] if len(entrada["pines"]) == 1 else ""))
        if purl:
            paquete["externalRefs"] = [{
                "category": "PACKAGE-MANAGER", "type": "purl", "value": purl}]
        paquete["comment"] = _comentario(entrada)
        paquetes.append(paquete)
        conteos[entrada["estado"]] += 1
        tipo_rel = "DEPENDS_ON" if entrada["alcance"] == "runtime" else "DEV_DEPENDENCY"
        relaciones.append({
            "spdxElementId": root_id,
            "relationshipType": tipo_rel,
            "relatedSpdxElement": pid,
        })

    incertidumbre = []
    for eco, rel in sorted(desc.no_soportados):
        incertidumbre.append(f"ecosistema {eco} sin analizador v1: {rel}")
    for hallazgo in desc.hallazgos:
        incertidumbre.append(f"{hallazgo.referencia}: {hallazgo.detalle}")
    resumen_doc = (
        "SBOM generado por norma-sbom. Alcance: dependencias declaradas "
        "en manifiestos del arbol (runtime, desarrollo y construccion). "
        "Estados: declarada (solo manifiesto), resuelta (version fijada "
        "en lockfile), verificada (fichero local analizado con SHA-256). "
        "Campo temporal unico: creationInfo.created. "
        f"Resumen: {len(entradas)} paquete{'s' if len(entradas) != 1 else ''} "
        f"({_conteo(conteos['declarada'], 'declarada')}, "
        f"{_conteo(conteos['resuelta'], 'resuelta')}, "
        f"{_conteo(conteos['verificada'], 'verificada')})."
    )
    if incertidumbre:
        resumen_doc += " Incertidumbre declarada: " + "; ".join(incertidumbre)

    if ahora is None:
        ahora = datetime.now(timezone.utc)  # noqa: UP017 (py>=3.9)
    namespace = (
        f"https://spdx.org/spdxdocs/{_slug(nombre_raiz)}"
        f"-{version_raiz or 'sin-version'}"
    )
    documento = {
        "spdxVersion": SPDX_VERSION,
        "dataLicense": "CC0-1.0",
        "SPDXID": "SPDXRef-DOCUMENT",
        "name": f"sbom-{_slug(nombre_raiz)}",
        "documentNamespace": namespace,
        "creationInfo": {
            "created": ahora.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "creators": [f"Tool: norma-sbom {_version_sbom()}"],
        },
        "comment": resumen_doc,
        "documentDescribes": [root_id],
        "packages": paquetes,
        "files": ficheros,
        "relationships": relaciones,
    }
    return documento


def _sin_temporal(documento: dict) -> dict:
    import copy

    copia = copy.deepcopy(documento)
    creacion = copia.get("creationInfo")
    if isinstance(creacion, dict):
        creacion.pop("created", None)
    return copia


def _resumen_deriva(antes: dict, despues: dict) -> list:
    lineas = []
    def por_id(documento, clave):
        items = documento.get(clave) or []
        return {i.get("SPDXID"): i for i in items if isinstance(i, dict)}
    for clave, etiqueta in (("packages", "paquetes"), ("files", "ficheros")):
        mapa_a, mapa_d = por_id(antes, clave), por_id(despues, clave)
        for titulo, ids in (
            ("anadidos", sorted(set(mapa_d) - set(mapa_a))),
            ("eliminados", sorted(set(mapa_a) - set(mapa_d))),
            ("modificados", sorted(
                k for k in set(mapa_a) & set(mapa_d) if mapa_a[k] != mapa_d[k])),
        ):
            if ids:
                nombres = []
                for pid in ids:
                    origen = mapa_d.get(pid) or mapa_a.get(pid) or {}
                    nombres.append(str(origen.get("name") or pid))
                extra = f" (y {len(nombres) - 10} mas)" if len(nombres) > 10 else ""
                lineas.append(
                    f"{etiqueta} {titulo}: "
                    + ", ".join(nombres[:10]) + extra)
    claves = sorted(set(antes) | set(despues))
    otras = [k for k in claves
             if k not in ("packages", "files", "relationships")
             and antes.get(k) != despues.get(k)]
    if otras:
        lineas.append("otros campos modificados: " + ", ".join(otras))
    if antes.get("relationships") != despues.get("relationships") and not lineas:
        lineas.append("relaciones modificadas")
    return lineas


def comparar(raiz, excluir=(), sbom_rel: str | None = None):
    """Compara el SBOM versionado con el generado en memoria (nunca escribe).

    Devuelve (actualizado, mensajes, ruta_relativa_del_sbom).
    """
    raiz_path = Path(raiz).resolve()
    ruta_rel = ruta_sbom_defecto(raiz_path, sbom_rel)
    ruta = raiz_path / ruta_rel
    if not ruta.is_file():
        return False, [f"falta el SBOM obligatorio en {ruta_rel}"], ruta_rel
    try:
        versionado = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return False, [f"SBOM invalido en {ruta_rel}: {exc}"], ruta_rel
    if not isinstance(versionado, dict) or versionado.get("spdxVersion") != SPDX_VERSION:
        return False, [
            (f"SBOM invalido en {ruta_rel}: "
            f"se espera un documento SPDX-2.3 JSON")], ruta_rel
    fresco = generar(raiz_path, excluir, ruta_rel)
    antes = _sin_temporal(versionado)
    despues = _sin_temporal(fresco)
    if antes == despues:
        return True, [
            ("SBOM actualizado: sin diferencias "
            "(salvo creationInfo.created, unico campo temporal)")], ruta_rel
    mensajes = ["SBOM desactualizado respecto al proyecto:"]
    mensajes.extend("  " + linea for linea in _resumen_deriva(antes, despues))
    mensajes.append(
        "Regenerelo con `norma sbom generar` y revise el diff antes "
        "de aceptarlo; la comprobacion nunca lo reescribe.")
    return False, mensajes, ruta_rel


def evaluar_suministro(
    raiz,
    excluir=(),
    sbom_rel: str | None = None,
    vulns_rel: str | None = None,
):
    """Evaluacion para el auditor de seguridad. None = no aplicable."""
    raiz_path = Path(raiz).resolve()
    desc = descubrir(raiz_path, excluir, sbom_rel)
    ruta_rel = ruta_sbom_defecto(raiz_path, sbom_rel)
    existe_sbom = (raiz_path / ruta_rel).is_file()
    if not desc.manifiesto_impl and not desc.no_soportados and not existe_sbom:
        return None
    incidencias = []
    fallo = False
    for eco, rel in sorted(desc.no_soportados):
        incidencias.append((
            "advertencia", rel,
            (f"ecosistema {eco} catalogado sin analizador en esta version "
            "(no verificable)")))
    for hallazgo in desc.hallazgos:
        incidencias.append((hallazgo.severidad, hallazgo.referencia, hallazgo.detalle))
    if desc.manifiesto_impl and not existe_sbom:
        incidencias.append((
            "error", ruta_rel,
            ("falta el SBOM obligatorio (hay manifiestos de ecosistemas "
            "implementados): generelo con `norma sbom generar`")))
        fallo = True
    if existe_sbom:
        actualizado, mensajes, _ = comparar(raiz_path, excluir, ruta_rel)
        if not actualizado:
            fallo = True
            for mensaje in mensajes:
                incidencias.append(("error", ruta_rel, mensaje))
        if vulns_rel:
            from .sbom_vulns import evaluar_vulns_offline

            ruta_vulns = Path(vulns_rel)
            if not ruta_vulns.is_absolute():
                ruta_vulns = raiz_path / ruta_vulns
            try:
                sbom_doc = json.loads((raiz_path / ruta_rel).read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                sbom_doc = None
            if isinstance(sbom_doc, dict):
                res_vulns = evaluar_vulns_offline(sbom_doc, ruta_vulns, ruta_rel)
                if res_vulns is not None:
                    if res_vulns["fallo"]:
                        fallo = True
                    incidencias.extend(res_vulns["incidencias"])
    sin_resolver = sorted({
        f"{e['nombre']}"
        for e in _fusionar(desc)
        if e["estado"] == "declarada" and not e["pines"]
        and e["alcance"] in ("runtime", "desarrollo")
    })
    if sin_resolver and existe_sbom:
        lista = sin_resolver[:10]
        extra = f" (y {len(sin_resolver) - 10} mas)" if len(sin_resolver) > 10 else ""
        incidencias.append((
            "advertencia", ruta_rel,
            f"{len(sin_resolver)} dependencias declaradas sin version "
            "resoluble (sin lockfile que las fije): "
            + ", ".join(lista) + extra))
    return {"fallo": fallo, "incidencias": incidencias}
