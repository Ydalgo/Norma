# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Configuración `.norma/config.json` compartida: carga, guardado y nivel."""

from __future__ import annotations

import json
from pathlib import Path

from ..dependencias import CONFIG_FILE_NAME, es_archivo_seguro, ruta_capa_norma, ruta_config


_CACHE_CONFIG: dict[str, tuple[int, int, dict]] = {}


def _clave_config(ruta: Path) -> str:
    return str(ruta.resolve())


def leer_config(root) -> dict:
    """Lee `.norma/config.json` con caché invalidada por `(mtime_ns, size)`."""
    ruta = ruta_config(root)
    if not es_archivo_seguro(ruta):
        return {}
    try:
        st = ruta.stat()
        clave = _clave_config(ruta)
        prev = _CACHE_CONFIG.get(clave)
        if prev is not None and prev[0] == st.st_mtime_ns and prev[1] == st.st_size:
            return prev[2]
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    if not isinstance(datos, dict):
        return {}
    _CACHE_CONFIG[clave] = (st.st_mtime_ns, st.st_size, datos)
    return datos


def guardar_config(root, datos: dict) -> Path:
    """Escribe `.norma/config.json` creando la capa si hace falta."""
    capa = ruta_capa_norma(root)
    capa.mkdir(parents=True, exist_ok=True)
    ruta = capa / CONFIG_FILE_NAME
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    _CACHE_CONFIG.pop(_clave_config(ruta), None)
    return ruta


def escribir_archivos(root: Path, archivos: dict[str, str], *, force: bool = False) -> tuple[list[str], list[str]]:
    """Escribe archivos declarativos respetando `force` y devuelve `(creados, omitidos)`."""
    creados: list[str] = []
    omitidos: list[str] = []
    for destino, contenido in sorted(archivos.items()):
        ruta = root / destino
        if ruta.exists() and not force:
            omitidos.append(destino)
            continue
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(contenido, encoding="utf-8", newline="\n")
        creados.append(destino)
    return creados, omitidos


def nivel_estructura(config: dict) -> str:
    """Nivel de estructura configurado (`basica` o `completa`; defecto completa)."""
    estructura = config.get("estructura") or {}
    nivel = estructura.get("nivel") if isinstance(estructura, dict) else None
    return nivel if nivel in ("basica", "completa") else "completa"


def exclude_paths(config: dict) -> list:
    """Patrones de exclusión comunes: `exclude_paths` y `seguridad.excluir`."""
    if not isinstance(config, dict):
        return []
    patrones = []
    for clave in ("exclude_paths", "rutas_excluidas"):
        valor = config.get(clave)
        if isinstance(valor, list):
            patrones.extend(p for p in valor if isinstance(p, str) and p.strip())
    seguridad = config.get("seguridad")
    if isinstance(seguridad, dict) and isinstance(seguridad.get("excluir"), list):
        patrones.extend(
            p for p in seguridad["excluir"] if isinstance(p, str) and p.strip()
        )
    return patrones


def leer_equivalencias(config: dict) -> dict:
    """Equivalencias declarativas documento requerido -> rutas alternativas.

    Acepta:
      {"equivalencias": {"CHANGELOG.md": "docs/HISTORIAL/CHANGELOG.md"}}
      {"equivalencias": {"CHANGELOG.md": ["docs/HISTORIAL/CHANGELOG.md"]}}
      {"equivalencias": [{"requerido": "CHANGELOG.md", "ruta": "docs/HISTORIAL/CHANGELOG.md"}]}
      {"documentacion": {"equivalencias": {...}}}
    Devuelve un mapa `requerido -> [candidatos]` normalizado.
    """
    if not isinstance(config, dict):
        return {}
    crudo = config.get("equivalencias")
    if crudo is None:
        documentacion = config.get("documentacion")
        if isinstance(documentacion, dict):
            crudo = documentacion.get("equivalencias")
    resultado: dict = {}

    def _registrar(requerido, candidato):
        if not isinstance(requerido, str) or not isinstance(candidato, str):
            return
        requerido = requerido.replace("\\", "/").lstrip("./")
        candidato = candidato.replace("\\", "/").lstrip("./")
        if not requerido or not candidato:
            return
        lista = resultado.setdefault(requerido, [])
        if candidato not in lista:
            lista.append(candidato)

    if isinstance(crudo, dict):
        for requerido, valor in crudo.items():
            if isinstance(valor, str):
                _registrar(requerido, valor)
            elif isinstance(valor, list):
                for candidato in valor:
                    _registrar(requerido, candidato)
    elif isinstance(crudo, list):
        for item in crudo:
            if not isinstance(item, dict):
                continue
            requerido = (
                item.get("requerido")
                or item.get("documento")
                or item.get("origen")
            )
            valor = (
                item.get("ruta")
                or item.get("equivalente")
                or item.get("destino")
                or item.get("real")
            )
            if isinstance(valor, str):
                _registrar(requerido, valor)
            elif isinstance(valor, list):
                for candidato in valor:
                    _registrar(requerido, candidato)
    return resultado


def resolver_equivalencia(root, rel: str, config=None) -> str | None:
    """Devuelve la ruta equivalente existente para `rel`, o None."""
    raiz = Path(root)
    datos = config if isinstance(config, dict) else leer_config(raiz)
    mapa = leer_equivalencias(datos)
    clave = str(rel).replace("\\", "/").lstrip("./")
    for candidato in mapa.get(clave, []):
        if (raiz / candidato).exists():
            return candidato
    return None


def equivalencias_aplicadas(root, config=None) -> list:
    """Lista de equivalencias declaradas que resuelven a una ruta existente."""
    raiz = Path(root)
    datos = config if isinstance(config, dict) else leer_config(raiz)
    salida = []
    for requerido, candidatos in sorted(leer_equivalencias(datos).items()):
        for candidato in candidatos:
            if (raiz / candidato).exists():
                salida.append({"requerido": requerido, "ruta": candidato})
                break
    return salida
