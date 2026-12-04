# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2
"""Gestion de licencias del proyecto: presets y aplicacion al repositorio."""

import json
from datetime import date
from pathlib import Path

from .core.output import build_result

TIPO = "licencia"

PLANTILLAS_LICENCIAS = Path(__file__).resolve().parent / "plantillas" / "licencias"

PRESETS = {
    "dual-eupl-agpl": {
        "descripcion": "Licencia dual EUPL-1.2 o AGPL-3.0-or-later (estandar NORMA).",
        "textos": ["LICENSE-EUPL-1.2.txt", "LICENSE-AGPL-3.0.txt"],
        "dual": True,
    },
    "agpl-3.0": {
        "descripcion": "GNU Affero General Public License v3.0 o posterior (con clausula de red).",
        "textos": ["LICENSE-AGPL-3.0.txt"],
        "dual": False,
    },
    "eupl-1.2": {
        "descripcion": "European Union Public Licence v. 1.2 (texto oficial en espanol, sin clausula de red).",
        "textos": ["LICENSE-EUPL-1.2.txt"],
        "dual": False,
    },
    "mit": {
        "descripcion": "MIT License (permisiva, sin copyleft).",
        "textos": ["LICENSE-MIT.txt"],
        "dual": False,
    },
}

_LICENSE_AVISO = """\
{proyecto} - Licencia dual / Dual licensing

Copyright (C) {anio} {autor}
{url}

Este proyecto se distribuye bajo licencia dual. El licenciatario puede elegir,
para cada uso, una de las dos licencias siguientes:

  1. European Union Public Licence v. 1.2 (EUPL-1.2) - LICENSE-EUPL-1.2.txt
  2. GNU Affero General Public License v3.0 or later (AGPL-3.0-or-later) - LICENSE-AGPL-3.0.txt

Consulta LICENSING.md para los terminos, NOTICE y ATTRIBUTION.md para la
atribucion y TRADEMARK.md para el uso de nombres y marcas.
"""

_LICENSING_MD = """\
# Licencia de {proyecto}

**Copyright (C) {anio} {autor}**{url_line}

{descripcion}

## Archivos de licencia

{archivos}

## Obligaciones

Al distribuir este software o una obra derivada:

1. Conserva los avisos de copyright y el contenido de `NOTICE`.
2. Incluye el texto de la licencia aplicada.
3. Indica de forma clara las modificaciones y su fecha.
4. Mantiene la licencia (o una compatible) en la obra derivada.

Consulta `ATTRIBUTION.md` y `TRADEMARK.md`. Este documento no sustituye al
texto legal de la licencia.
"""

_NOTICE = """\
{proyecto}
Copyright (C) {anio} {autor}
{url}

Este producto incluye software de {autor} distribuido bajo la licencia
indicada en LICENSE / LICENSING.md.

Al distribuirlo o modificarlo, conserva este NOTICE, los avisos de copyright,
el texto de la licencia e indica las modificaciones y su fecha.
"""

_ATTRIBUTION_MD = """\
# Atribucion

**{proyecto}** es un proyecto de **{autor}**.

## Obligatorio

- Conserva el aviso `Copyright (C) {anio} {autor}`.
- Conserva el contenido de `NOTICE`.
- Incluye el texto de la licencia aplicada.
- Indica las modificaciones y su fecha.

## Recomendado

- Indica que el proyecto esta basado en {proyecto} de {autor} en el README o
  en la pantalla "Acerca de".

Texto sugerido:

```text
Basado en {proyecto}, de {autor}. Licencia: ver LICENSE.
```
"""

_TRADEMARK_MD = """\
# Marcas

Los nombres del proyecto y del autor son marcas de **{autor}**. Las licencias
de software no conceden derechos de marca.

- Permitido: citar el proyecto original, decir que tu version esta basada en el
  o es compatible con el.
- No permitido: presentar una version modificada como oficial o respaldada, ni
  usar los nombres para promocionar un producto derivado sin indicar el origen.
"""


def _leer_config(root: Path) -> dict:
    ruta = root / ".norma" / "config.json"
    if ruta.exists():
        try:
            return json.loads(ruta.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def _guardar_config(root: Path, datos: dict) -> Path:
    capa = root / ".norma"
    capa.mkdir(parents=True, exist_ok=True)
    ruta = capa / "config.json"
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    return ruta


def _error(identificador: str, referencia: str, detalle: str) -> dict:
    return build_result(
        tipo=TIPO,
        estado="error",
        resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
        incidencias=[
            {
                "identificador": identificador,
                "tipo": TIPO,
                "severidad": "error",
                "referencia": referencia,
                "detalle": detalle,
            }
        ],
        evidencia="licencia",
    )


def listar_presets(repo: str = ".") -> dict:
    root = Path(repo).resolve()
    config = _leer_config(root) if root.is_dir() else {}
    actual = (config.get("licencia") or {}).get("preset", "")
    evidencia = {
        "presets": {k: v["descripcion"] for k, v in PRESETS.items()},
        "actual": actual or None,
    }
    return build_result(
        tipo=TIPO,
        estado="ok",
        resumen={
            "verificados": len(PRESETS),
            "superados": len(PRESETS),
            "fallidos": 0,
            "advertencias": 0,
        },
        incidencias=[],
        evidencia=json.dumps(evidencia, ensure_ascii=False),
    )


def aplicar_licencia(preset: str, repo: str = ".", force: bool = False) -> dict:
    if preset not in PRESETS:
        return _error("LIC-001", preset, f"preset desconocido; usa: {', '.join(PRESETS)}")

    root = Path(repo).resolve()
    if not root.is_dir():
        return _error("LIC-002", str(root), "repositorio no encontrado")

    config = _leer_config(root)
    licencia_cfg = config.get("licencia") or {}
    proyecto = config.get("proyecto") or "proyecto"
    autor = licencia_cfg.get("autor") or config.get("autor") or "Autor del proyecto"
    anio = str(licencia_cfg.get("anio") or date.today().year)
    url = licencia_cfg.get("repositorio_url") or ""

    definicion = PRESETS[preset]
    url_line = f"\n{url}" if url else ""
    if definicion["dual"]:
        archivos_md = "\n".join(f"- `{nombre}`" for nombre in definicion["textos"])
    else:
        archivos_md = "- `LICENSE`"

    if definicion["dual"]:
        licencia_principal = _LICENSE_AVISO.format(
            proyecto=proyecto, anio=anio, autor=autor, url=url
        )
    else:
        texto = (PLANTILLAS_LICENCIAS / definicion["textos"][0]).read_text(encoding="utf-8")
        if preset == "mit":
            texto = texto.format(anio=anio, autor=autor)
        licencia_principal = texto

    archivos = {
        "LICENSE": licencia_principal,
        "LICENSING.md": _LICENSING_MD.format(
            proyecto=proyecto,
            anio=anio,
            autor=autor,
            url_line=url_line,
            descripcion=definicion["descripcion"],
            archivos=archivos_md,
        ),
        "NOTICE": _NOTICE.format(proyecto=proyecto, anio=anio, autor=autor, url=url),
        "ATTRIBUTION.md": _ATTRIBUTION_MD.format(proyecto=proyecto, anio=anio, autor=autor),
        "TRADEMARK.md": _TRADEMARK_MD.format(proyecto=proyecto, autor=autor),
    }
    if definicion["dual"]:
        for nombre in definicion["textos"]:
            archivos[nombre] = (PLANTILLAS_LICENCIAS / nombre).read_text(encoding="utf-8")

    creados = []
    omitidos = []
    for destino, contenido in sorted(archivos.items()):
        ruta = root / destino
        if ruta.exists() and not force:
            omitidos.append(destino)
            continue
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(contenido, encoding="utf-8", newline="\n")
        creados.append(destino)

    config.setdefault("licencia", {})
    config["licencia"].update(
        {
            "preset": preset,
            "aplicada": date.today().isoformat(),
            "autor": autor,
            "anio": anio,
        }
    )
    if url:
        config["licencia"]["repositorio_url"] = url
    ruta_config = _guardar_config(root, config)

    total = len(archivos) + 1
    return build_result(
        tipo=TIPO,
        estado="ok",
        resumen={
            "verificados": total,
            "superados": len(creados) + 1,
            "fallidos": 0,
            "advertencias": len(omitidos),
        },
        incidencias=[
            {
                "identificador": f"LIC-{i + 1:03d}",
                "tipo": TIPO,
                "severidad": "advertencia",
                "referencia": nombre,
                "detalle": "ya existia y se ha conservado (usa --force para sobrescribir)",
            }
            for i, nombre in enumerate(omitidos)
        ],
        evidencia=json.dumps(
            {"preset": preset, "creados": creados, "omitidos": omitidos, "config": str(ruta_config)},
            ensure_ascii=False,
        ),
    )
