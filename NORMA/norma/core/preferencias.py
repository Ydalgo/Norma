# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Preferencias de usuario editables en un fichero aparte (`preferencias.json`).

Centraliza los valores que el usuario puede cambiar sin tocar el codigo:
- `idioma` (por defecto `es-ES`)
- `pais` (por defecto `ES`)
- `licencia_preset` y `licencia_spdx` (por defecto la licencia dual de NORMA)
- `autor` y `anio`
- `auto_actualizar` y `auto_integraciones`
- `puerto_preferido` (para servicios locales con fallback dinamico)

Precedencia de resolucion (de menor a mayor):
1. Valores por defecto canonicos de `norma.dependencias`.
2. Fichero global (`~/.norma/preferencias.json`, respeta `NORMA_HOME`).
3. Fichero del proyecto (`<repo>/.norma/preferencias.json`).
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from ..dependencias import (
    IDIOMA_DEFECTO,
    LICENCIA_PRESET_DEFECTO,
    LICENCIA_SPDX_DEFECTO,
    PAIS_DEFECTO,
    es_archivo_seguro,
    ruta_preferencias_global,
    ruta_preferencias_proyecto,
)

AMBITOS_VALIDOS: tuple[str, ...] = ("proyecto", "global")

CLAVES_EDITABLES: tuple[str, ...] = (
    "idioma",
    "pais",
    "licencia_preset",
    "licencia_spdx",
    "autor",
    "anio",
    "auto_actualizar",
    "auto_integraciones",
    "puerto_preferido",
)


def preferencias_defecto() -> dict[str, Any]:
    """Devuelve una copia nueva con las preferencias por defecto."""
    return {
        "idioma": IDIOMA_DEFECTO,
        "pais": PAIS_DEFECTO,
        "licencia_preset": LICENCIA_PRESET_DEFECTO,
        "licencia_spdx": LICENCIA_SPDX_DEFECTO,
        "autor": "Autor del proyecto",
        "anio": date.today().year,
        "auto_actualizar": True,
        "auto_integraciones": True,
        "puerto_preferido": None,
    }


def ruta_preferencias(root: Any = ".", ambito: str = "proyecto") -> Path:
    """Devuelve la ruta de `preferencias.json` para el ambito indicado."""
    if ambito == "global":
        return ruta_preferencias_global()
    if ambito == "proyecto":
        return ruta_preferencias_proyecto(root)
    raise ValueError(f"Ambito no valido: {ambito!r}. Usa 'proyecto' o 'global'.")


def leer_archivo_preferencias(ruta: Path) -> dict[str, Any]:
    """Lee un fichero de preferencias JSON; devuelve {} si no existe o falla."""
    if not es_archivo_seguro(ruta):
        return {}
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return datos if isinstance(datos, dict) else {}


def _normalizar_valor(clave: str, valor: Any) -> Any:
    """Convierte y valida valores recibidos por CLI o fichero."""
    if clave in ("auto_actualizar", "auto_integraciones"):
        if isinstance(valor, bool):
            return valor
        if isinstance(valor, str):
            limpio = valor.strip().lower()
            if limpio in ("true", "1", "si", "sí", "yes", "on"):
                return True
            if limpio in ("false", "0", "no", "off"):
                return False
        raise ValueError(f"La clave '{clave}' requiere un booleano (true/false).")

    if clave == "puerto_preferido":
        if valor is None or (isinstance(valor, str) and valor.strip().lower() in ("", "none", "null", "auto")):
            return None
        puerto = int(valor)
        if not (1 <= puerto <= 65535):
            raise ValueError("El puerto_preferido debe estar entre 1 y 65535.")
        return puerto

    if clave == "anio":
        anio = int(valor)
        if not (1970 <= anio <= 9999):
            raise ValueError("El campo 'anio' debe ser un año valido de 4 digitos.")
        return anio

    texto = str(valor).strip()
    if not texto:
        raise ValueError(f"La clave '{clave}' no puede estar vacia.")
    return texto


def cargar_preferencias(root: Any = ".", ambito: str = "efectivo") -> dict[str, Any]:
    """Carga las preferencias combinando defecto -> global -> proyecto."""
    if ambito == "global":
        datos = preferencias_defecto()
        datos.update(leer_archivo_preferencias(ruta_preferencias_global()))
        return datos
    if ambito == "proyecto":
        return leer_archivo_preferencias(ruta_preferencias_proyecto(root))
    if ambito != "efectivo":
        raise ValueError(f"Ambito no valido: {ambito!r}.")

    datos = preferencias_defecto()
    datos.update(leer_archivo_preferencias(ruta_preferencias_global()))
    datos.update(leer_archivo_preferencias(ruta_preferencias_proyecto(root)))
    return datos


def guardar_preferencias(datos: dict[str, Any], root: Any = ".", ambito: str = "proyecto") -> Path:
    """Guarda un diccionario de preferencias en el fichero indicado."""
    ruta = ruta_preferencias(root, ambito)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return ruta


def crear_plantilla_preferencias(
    root: Any = ".",
    ambito: str = "proyecto",
    force: bool = False,
) -> tuple[Path, bool]:
    """Crea `preferencias.json` con valores por defecto si no existe."""
    ruta = ruta_preferencias(root, ambito)
    if es_archivo_seguro(ruta) and not force:
        return ruta, False
    guardar_preferencias(preferencias_defecto(), root=root, ambito=ambito)
    return ruta, True


def establecer_preferencia(
    clave: str,
    valor: Any,
    root: Any = ".",
    ambito: str = "proyecto",
) -> tuple[Path, dict[str, Any]]:
    """Actualiza una clave editable en `preferencias.json`."""
    if clave not in CLAVES_EDITABLES:
        permitidas = ", ".join(CLAVES_EDITABLES)
        raise ValueError(f"Clave no permitida: {clave!r}. Permitidas: {permitidas}.")
    normalizado = _normalizar_valor(clave, valor)
    ruta = ruta_preferencias(root, ambito)
    actuales = leer_archivo_preferencias(ruta)
    actuales[clave] = normalizado
    guardar_preferencias(actuales, root=root, ambito=ambito)
    return ruta, actuales


def restablecer_preferencias(root: Any = ".", ambito: str = "proyecto") -> tuple[Path, dict[str, Any]]:
    """Restablece `preferencias.json` a los valores por defecto."""
    datos = preferencias_defecto()
    ruta = guardar_preferencias(datos, root=root, ambito=ambito)
    return ruta, datos
