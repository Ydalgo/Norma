# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2
"""Gestion de licencias del proyecto: presets y aplicacion al repositorio."""

import json
from datetime import date
from pathlib import Path

from .core.output import build_result

TIPO = "licencia"

PLANTILLAS_LICENCIAS = Path(__file__).resolve().parent / "plantillas" / "licencias"

PRESET_POR_DEFECTO = "dual-eupl-agpl-only"

PRESETS = {
    "dual-eupl-agpl-only": {
        "descripcion": "Doble licencia libre disyuntiva EUPL-1.2 OR AGPL-3.0-only (modelo GuarIdA): textos en LICENSES/, aviso LICENSE con SPDX y REUSE.toml. Preset por defecto.",
        "textos": ["LICENSES/EUPL-1.2.txt", "LICENSES/AGPL-3.0-only.txt"],
        "dual": True,
        "estilo": "disyuntiva",
        "spdx": "EUPL-1.2 OR AGPL-3.0-only",
    },
    "dual-eupl-agpl": {
        "descripcion": "Licencia dual EUPL-1.2 o AGPL-3.0-or-later (estandar NORMA clasico), textos en la raiz.",
        "textos": ["LICENSE-EUPL-1.2.txt", "LICENSE-AGPL-3.0.txt"],
        "dual": True,
        "estilo": "clasica",
        "spdx": "AGPL-3.0-or-later OR EUPL-1.2",
    },
    "agpl-3.0": {
        "descripcion": "GNU Affero General Public License v3.0 o posterior (con clausula de red).",
        "textos": ["LICENSE-AGPL-3.0.txt"],
        "dual": False,
        "estilo": "clasica",
        "spdx": "AGPL-3.0-or-later",
    },
    "eupl-1.2": {
        "descripcion": "European Union Public Licence v. 1.2 (texto oficial en espanol, sin clausula de red).",
        "textos": ["LICENSE-EUPL-1.2.txt"],
        "dual": False,
        "estilo": "clasica",
        "spdx": "EUPL-1.2",
    },
    "mit": {
        "descripcion": "MIT License (permisiva, sin copyleft).",
        "textos": ["LICENSE-MIT.txt"],
        "dual": False,
        "estilo": "clasica",
        "spdx": "MIT",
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

_LICENSE_DISYUNTIVA = """\
{proyecto} — Doble Licencia Libre Disyuntiva (EUPL-1.2 OR AGPL-3.0-only)
==========================================================================

Copyright (c) {titular}

Este software se distribuye bajo una doble licencia libre disyuntiva.
Puedes elegir utilizar, modificar y redistribuir esta obra bajo los terminos de
CUALQUIERA de las siguientes dos licencias alternativas:

1. European Union Public Licence v. 1.2 (EUPL-1.2)
   Texto completo en: LICENSES/EUPL-1.2.txt

2. GNU Affero General Public License v3.0 (AGPL-3.0-only)
   Texto completo en: LICENSES/AGPL-3.0-only.txt

SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

Todas las contribuciones aceptadas se incorporan bajo ambas licencias
alternativas y requieren certificacion de origen mediante el Developer
Certificate of Origin v1.1 (archivo DCO, Signed-off-by).

Para mas detalles sobre el modelo de doble licencia, las obligaciones de
interoperabilidad y las reglas de contribucion, consulta:
- LICENSING.md
- CONTRIBUTING.md
- REUSE.toml
"""

_LICENSING_DISYUNTIVA = """\
# Licenciamiento dual de {proyecto} (`EUPL-1.2 OR AGPL-3.0-only`)

**{proyecto}** se distribuye bajo un modelo de **doble licencia libre disyuntiva**
sobre una unica base de codigo y una unica comunidad:

```text
SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only
```

Cualquier usuario o entidad que reciba el proyecto puede elegir utilizar,
modificar y redistribuir el codigo bajo los terminos de **una** de estas dos
licencias libres alternativas:

1. [EUPL-1.2](LICENSES/EUPL-1.2.txt) (*European Union Public Licence v. 1.2*) —
   opcion europea promovida por la Comision Europea, con mecanismos expresos de
   compatibilidad en su Apendice.
2. [AGPL-3.0-only](LICENSES/AGPL-3.0-only.txt) (*GNU Affero General Public
   License v3.0*, estrictamente version 3) — licencia copyleft fuerte de la FSF
   con variante explicita `-only` (no `AGPL-3.0-or-later`).

No existe una edicion comunitaria frente a una empresarial ni se comercializan
licencias privativas paralelas. Ambas opciones garantizan las libertades del
software libre (uso, estudio, modificacion y redistribucion).

## Precision juridica: red, SaaS e interoperabilidad

- Tanto **EUPL-1.2** como **AGPL-3.0-only** contemplan la distribucion y la
  comunicacion o interaccion por red cuando el software se ofrece como servicio.
- La diferencia principal no es simplemente "proteger o no el SaaS", sino su
  regimen de compatibilidad, interoperabilidad y obligaciones especificas.

## Contribuciones y DCO 1.1

- Toda contribucion aceptada se incorpora bajo **ambas** licencias alternativas
  (`EUPL-1.2 OR AGPL-3.0-only`).
- Todas las contribuciones requieren certificacion de origen mediante
  [DCO 1.1](DCO) (`Signed-off-by: Nombre <correo>`).
- El DCO acredita que el colaborador tiene derecho a aportar el codigo bajo las
  licencias declaradas, pero **no transfiere los derechos de autor** ni concede
  facultades de relicenciamiento unilateral.

## Mapa de archivos de licenciamiento

| Archivo | Responsabilidad |
| :--- | :--- |
| [LICENSE](LICENSE) | Aviso principal de doble licencia disyuntiva |
| [LICENSES/EUPL-1.2.txt](LICENSES/EUPL-1.2.txt) | Texto oficial completo de EUPL-1.2 |
| [LICENSES/AGPL-3.0-only.txt](LICENSES/AGPL-3.0-only.txt) | Texto oficial completo de AGPL-3.0-only |
| [DCO](DCO) | Developer Certificate of Origin v1.1 |
| [LICENSING.md](LICENSING.md) | Este documento |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Reglas de contribucion y firma DCO |
| [REUSE.toml](REUSE.toml) | Declaracion de licencias conforme a la especificacion REUSE |
"""

_REUSE_TOML = """\
version = 1

[[annotations]]
path = [
  "src/**",
  "tests/**",
  "docs/**",
  ".github/**",
  "scripts/**",
  "README.md",
  "AGENTS.md",
  "CONTRIBUTING.md",
  "LICENSING.md",
  "LICENSE",
  "LICENSES/**",
  ".gitignore",
  ".gitattributes",
  ".editorconfig",
  "REUSE.toml"
]
precedence = "aggregate"
SPDX-FileCopyrightText = "{titular}"
SPDX-License-Identifier = "EUPL-1.2 OR AGPL-3.0-only"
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
        "por_defecto": PRESET_POR_DEFECTO,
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

    if definicion.get("estilo") == "disyuntiva":
        licencia_principal = _LICENSE_DISYUNTIVA.format(proyecto=proyecto, titular=autor)
    elif definicion["dual"]:
        licencia_principal = _LICENSE_AVISO.format(
            proyecto=proyecto, anio=anio, autor=autor, url=url
        )
    else:
        texto = (PLANTILLAS_LICENCIAS / definicion["textos"][0]).read_text(encoding="utf-8")
        if preset == "mit":
            texto = texto.format(anio=anio, autor=autor)
        licencia_principal = texto

    if definicion.get("estilo") == "disyuntiva":
        licensign_md = _LICENSING_DISYUNTIVA.format(proyecto=proyecto)
    else:
        licensign_md = _LICENSING_MD.format(
            proyecto=proyecto,
            anio=anio,
            autor=autor,
            url_line=url_line,
            descripcion=definicion["descripcion"],
            archivos=archivos_md,
        )

    archivos = {
        "LICENSE": licencia_principal,
        "LICENSING.md": licensign_md,
        "NOTICE": _NOTICE.format(proyecto=proyecto, anio=anio, autor=autor, url=url),
        "ATTRIBUTION.md": _ATTRIBUTION_MD.format(proyecto=proyecto, anio=anio, autor=autor),
        "TRADEMARK.md": _TRADEMARK_MD.format(proyecto=proyecto, autor=autor),
    }
    if definicion.get("estilo") == "disyuntiva":
        archivos["REUSE.toml"] = _REUSE_TOML.format(titular=autor)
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
