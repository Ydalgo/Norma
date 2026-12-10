# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Motor de renombrado masivo de rutas para DevTools."""

import os
import shutil
from pathlib import Path

TEXT_EXTENSIONS = (
    ".md",
    ".py",
    ".toml",
    ".json",
    ".ps1",
    ".cmd",
    ".txt",
    ".yaml",
    ".yml",
)


def _es_texto(path: Path) -> bool:
    return path.suffix.lower() in TEXT_EXTENSIONS


def _archivos_texto(directorio: Path):
    if not directorio.exists():
        return []
    resultado = []
    for ruta in sorted(directorio.rglob("*")):
        if ".git" in ruta.parts:
            continue
        if ruta.is_file() and _es_texto(ruta):
            resultado.append(ruta)
    return resultado


def _es_ancestro(ruta, posible_ancestro) -> bool:
    try:
        return Path(ruta).resolve().is_relative_to(Path(posible_ancestro).resolve())
    except (ValueError, OSError):
        return False


def _dentro_de(root: Path, candidato: Path) -> bool:
    try:
        return candidato.resolve().is_relative_to(root.resolve())
    except (ValueError, OSError):
        return False


def renombrar(root, operaciones, dry_run: bool = False) -> dict:
    """Aplica renombres de ficheros o directorios y recodifica referencias en todo el proyecto."""

    root = Path(root)
    raiz = root.resolve()
    informe = {"renombres": [], "archivos_actualizados": []}
    modulo_actual = Path(__file__).resolve()

    for op in operaciones:
        anterior = str(op.get("anterior", "")).strip()
        nuevo = str(op.get("nuevo", "")).strip()
        if not anterior or anterior in (".", "..") or not nuevo or nuevo in (".", ".."):
            informe["renombres"].append(
                {"anterior": anterior, "nuevo": nuevo, "aplicado": False, "motivo": "ruta no valida"}
            )
            continue
        origen = root / anterior
        destino = root / nuevo
        if not _dentro_de(raiz, origen) or not _dentro_de(raiz, destino):
            informe["renombres"].append(
                {
                    "anterior": anterior,
                    "nuevo": nuevo,
                    "aplicado": False,
                    "motivo": "ruta fuera del proyecto",
                }
            )
            continue
        if not origen.exists():
            informe["renombres"].append(
                {"anterior": anterior, "nuevo": nuevo, "aplicado": False, "motivo": "origen no encontrado"}
            )
            continue

        es_dir = origen.is_dir()

        # Recodificar referencias en todo el proyecto, antes del movimiento.
        for ruta in _archivos_texto(raiz):
            if ruta.resolve() == origen.resolve():
                continue
            contenido = ruta.read_text(encoding="utf-8", errors="ignore")
            nuevo_contenido = contenido.replace(anterior, nuevo)
            if nuevo_contenido != contenido:
                if not dry_run:
                    ruta.write_text(nuevo_contenido, encoding="utf-8")
                informe["archivos_actualizados"].append(str(ruta))

        if not dry_run:
            destino.parent.mkdir(parents=True, exist_ok=True)
            if es_dir and _es_ancestro(modulo_actual, origen):
                shutil.copytree(origen, destino)
                shutil.rmtree(origen)
            elif es_dir:
                os.rename(origen, destino)
            else:
                shutil.move(str(origen), str(destino))
        informe["renombres"].append({"anterior": anterior, "nuevo": nuevo, "aplicado": True})

    return informe
