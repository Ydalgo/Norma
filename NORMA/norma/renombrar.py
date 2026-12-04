# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2

"""Motor de renombrado masivo de rutas para DevTools."""

import json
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
    """Aplica renombres de ruta y recodifica referencias en archivos de texto."""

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
        if not origen.is_dir():
            informe["renombres"].append({"anterior": anterior, "nuevo": nuevo, "aplicado": False})
            continue

        bloqueado = _es_ancestro(modulo_actual, origen)
        if bloqueado:
            if not dry_run:
                destino = root / nuevo
                destino.parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(origen, destino)
                shutil.rmtree(origen)
            informe["renombres"].append(
                {"anterior": anterior, "nuevo": nuevo, "aplicado": True, "via": "copia-eliminacion"}
            )
        else:
            for ruta in _archivos_texto(origen):
                contenido = ruta.read_text(encoding="utf-8", errors="ignore")
                nuevo_contenido = contenido.replace(anterior, nuevo)
                if nuevo_contenido != contenido and not dry_run:
                    ruta.write_text(nuevo_contenido, encoding="utf-8")
                    informe["archivos_actualizados"].append(str(ruta))
            if not dry_run:
                destino = root / nuevo
                destino.parent.mkdir(parents=True, exist_ok=True)
                os.rename(origen, destino)
            informe["renombres"].append({"anterior": anterior, "nuevo": nuevo, "aplicado": True})

    return informe
