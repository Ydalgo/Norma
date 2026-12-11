# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2
"""Señala ficheros por encima de los umbrales de tamaño (advertencia/error).

Un fichero de miles de líneas suele ser señal de falta de separación de
responsabilidades: debería dividirse en módulos/funciones reutilizables.
Umbrales por defecto: advertencia a partir de 500 líneas, error a partir de
1000. Configurables por CLI (--advertencia/--error) o en
`.norma/config.json`: {"ficheros_grandes": {"advertencia": 500, "error": 1000}}.
Sale con código 1 si hay algún fichero por encima del umbral de error.
"""

import argparse
import json
import sys
from pathlib import Path

EXTENSIONES_TEXTO = {
    ".py", ".md", ".txt", ".toml", ".json", ".yml", ".yaml", ".sh", ".ps1",
    ".cmd", ".bat", ".cfg", ".ini", ".xml", ".js", ".ts", ".tsx", ".jsx",
    ".css", ".html", ".rs", ".go", ".java", ".c", ".h", ".cpp", ".hpp",
    ".sql", ".rb", ".php",
}
EXCLUIR_DIRS = {
    ".git", "__pycache__", "node_modules", "dist", "build", "target",
    ".venv", "venv", ".eggs",
}


def _umbrales_desde_config(raiz: Path) -> tuple:
    ruta = raiz / ".norma" / "config.json"
    if ruta.is_file():
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            datos = {}
        cfg = datos.get("ficheros_grandes") if isinstance(datos, dict) else None
        if isinstance(cfg, dict):
            advertencia = cfg.get("advertencia")
            error = cfg.get("error")
            return (
                advertencia if isinstance(advertencia, int) and advertencia > 0 else 500,
                error if isinstance(error, int) and error > 0 else 1000,
            )
    return 500, 1000


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raiz", default=".", help="Directorio a revisar")
    parser.add_argument("--advertencia", type=int, default=None)
    parser.add_argument("--error", type=int, default=None)
    args = parser.parse_args(argv)

    raiz = Path(args.raiz).resolve()
    advertencia_cfg, error_cfg = _umbrales_desde_config(raiz)
    advertencia = args.advertencia if args.advertencia is not None else advertencia_cfg
    error = args.error if args.error is not None else error_cfg

    hay_error = False
    for ruta in sorted(raiz.rglob("*")):
        if any(parte in EXCLUIR_DIRS for parte in ruta.parts):
            continue
        if not ruta.is_file() or ruta.suffix.lower() not in EXTENSIONES_TEXTO:
            continue
        try:
            total = len(ruta.read_text(encoding="utf-8", errors="ignore").splitlines())
        except OSError:
            continue
        rel = ruta.relative_to(raiz).as_posix()
        if total > error:
            hay_error = True
            print(f"ERROR {rel} ({total} lineas, limite {error})")
        elif total > advertencia:
            print(f"ADVERTENCIA {rel} ({total} lineas, limite {advertencia})")

    if hay_error:
        print("Hay ficheros por encima del limite de error; fragmentarlos.")
        return 1
    print("Sin ficheros por encima del limite de error.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
