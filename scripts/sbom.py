# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2
"""Genera y comprueba el SBOM SPDX 2.3 del proyecto (SEC-SUP-001/002/003).

`generar` escribe el SBOM versionado (por defecto `sbom.spdx.json` en la
raiz, o `seguridad.sbom` de `.norma/config.json`). `comprobar` genera el
SBOM en memoria y lo compara con el versionado: nunca lo reescribe, asi
que una diferencia en CI es un fallo visible, no una regeneracion
silenciosa. Perfil completo en UNIVERSALES/cadena_suministro.md.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "NORMA"))

from norma.core.config import leer_config
from norma.core.sbom import comparar, generar


def _configuracion(raiz: Path):
    seguridad = leer_config(raiz).get("seguridad") or {}
    if not isinstance(seguridad, dict):
        seguridad = {}
    excluir = seguridad.get("excluir")
    excluir = tuple(p for p in excluir if isinstance(p, str)) \
        if isinstance(excluir, list) else ()
    sbom_rel = seguridad.get("sbom")
    return excluir, sbom_rel if isinstance(sbom_rel, str) and sbom_rel else None


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("accion", choices=("generar", "comprobar"))
    parser.add_argument("--repo", "--raiz", dest="repo", default=".",
                        help="raiz del proyecto (defecto: directorio actual)")
    parser.add_argument("--salida", default=None,
                        help="ruta del SBOM relativa a la raiz del proyecto")
    args = parser.parse_args(argv)

    raiz = Path(args.repo).resolve()
    if not raiz.is_dir():
        print(f"error: --repo no es un directorio: {args.repo}")
        return 2
    excluir, sbom_config = _configuracion(raiz)
    sbom_rel = args.salida or sbom_config

    if args.accion == "generar":
        documento = generar(raiz, excluir, sbom_rel)
        destino = raiz / (sbom_rel or "sbom.spdx.json")
        try:
            destino.write_text(
                json.dumps(documento, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8")
        except OSError as exc:
            print(f"error: no se pudo escribir {destino}: {exc}")
            return 2
        paquetes = documento["packages"]
        print(f"SBOM generado en {destino.relative_to(raiz).as_posix()}: "
              f"{len(paquetes) - 1} dependencias registradas "
              f"(+ paquete raiz); invariante: solo creationInfo.created "
              f"es temporal.")
        return 0

    actualizado, mensajes, _ruta_rel = comparar(raiz, excluir, sbom_rel)
    for mensaje in mensajes:
        print(mensaje)
    return 0 if actualizado else 1


if __name__ == "__main__":
    sys.exit(main())
