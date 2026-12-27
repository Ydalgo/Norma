# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pipeline único de entrega local/remota compatible con cualquier proyecto NORMA.

Dos modalidades automáticas:
- **Proyecto sin paquete/extensión:** [roadmap sync] + `gtm ship` + `norma doc-tecnico generar`.
- **Proyecto con paquete/extensión Python:** [roadmap sync] + `gtm ship` + `pip install` + `norma doc-tecnico generar`.

Si un paso falla, se detiene de inmediato y devuelve código distinto de cero.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

RAIZ_POR_DEFECTO = Path(__file__).resolve().parent.parent


def detectar_paquete_python(raiz: Path) -> Path | None:
    """Detecta `pyproject.toml` en la raíz o en un subdirectorio de primer nivel."""
    if (raiz / "pyproject.toml").is_file():
        return raiz
    candidatos = sorted(
        p.parent
        for p in raiz.glob("*/pyproject.toml")
        if p.is_file() and not p.parent.name.startswith(".")
    )
    return candidatos[0] if len(candidatos) == 1 else None


def construir_pasos(
    raiz: Path,
    mensaje: str,
    *,
    sin_ship: bool = False,
    sin_paquete: bool = False,
    sin_sync: bool = False,
    paquete: Path | None = None,
) -> tuple[str, list[tuple[str, list[str]]]]:
    """Devuelve `(modalidad, pasos)` del pipeline según el tipo de proyecto."""
    pasos: list[tuple[str, list[str]]] = []
    if not sin_sync and ((raiz / "docs" / "ROADMAP.md").is_file() or (raiz / "CHANGELOG.md").is_file()):
        pasos.append(("roadmap_sync", ["norma", "roadmap", "sync", "--repo", str(raiz)]))

    if not sin_ship:
        pasos.append(("gtm_ship", ["gtm", "ship", "--all", "-m", mensaje]))

    ruta_paquete: Path | None = None
    if not sin_paquete:
        ruta_paquete = paquete.resolve() if paquete is not None else detectar_paquete_python(raiz)
    if ruta_paquete is not None:
        pasos.append(
            (
                "reinstalar_paquete",
                [sys.executable, "-m", "pip", "install", str(ruta_paquete), "--no-build-isolation", "--no-deps"],
            )
        )
        modalidad = "con_paquete"
    else:
        modalidad = "base"

    pasos.append(
        (
            "doc_tecnico",
            ["norma", "doc-tecnico", "generar", "--repo", str(raiz)],
        )
    )
    return modalidad, pasos


def ejecutar_pipeline(
    raiz: Path,
    mensaje: str,
    *,
    dry_run: bool = False,
    sin_ship: bool = False,
    sin_paquete: bool = False,
    sin_sync: bool = False,
    paquete: Path | None = None,
) -> dict:
    """Ejecuta los pasos en secuencia, deteniéndose en el primer fallo."""
    modalidad, pasos = construir_pasos(
        raiz,
        mensaje,
        sin_ship=sin_ship,
        sin_paquete=sin_paquete,
        sin_sync=sin_sync,
        paquete=paquete,
    )
    if dry_run:
        return {
            "ok": True,
            "modalidad": modalidad,
            "dry_run": True,
            "pasos": [{"id": n, "cmd": c, "estado": "simulado"} for n, c in pasos],
        }

    resultados: list[dict] = []
    for nombre, cmd in pasos:
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(raiz),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                shell=False,
            )
        except OSError as exc:
            resultados.append({"id": nombre, "estado": "error", "detalle": str(exc)})
            return {"ok": False, "modalidad": modalidad, "dry_run": False, "pasos": resultados}

        ok_paso = proc.returncode == 0
        entrada: dict = {"id": nombre, "estado": "ok" if ok_paso else "error", "codigo": proc.returncode}
        if not ok_paso:
            cola = (proc.stderr or proc.stdout or "").strip()[-400:]
            if cola:
                entrada["detalle"] = cola
            resultados.append(entrada)
            return {"ok": False, "modalidad": modalidad, "dry_run": False, "pasos": resultados}
        resultados.append(entrada)

    return {"ok": True, "modalidad": modalidad, "dry_run": False, "pasos": resultados}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Pipeline único: gtm ship + [reinstalación de paquete] + doc-tecnico generar."
    )
    parser.add_argument("-m", "--mensaje", default="", help="Mensaje de commit para gtm ship.")
    parser.add_argument("--sin-ship", action="store_true", help="Omite gtm ship.")
    parser.add_argument("--sin-sync", action="store_true", help="Omite norma roadmap sync previo.")
    parser.add_argument("--sin-paquete", action="store_true", help="Fuerza modalidad base (sin pip install).")
    parser.add_argument("--paquete", default=None, help="Ruta explícita del paquete Python (pyproject.toml).")
    parser.add_argument("--dry-run", action="store_true", help="Muestra los pasos sin ejecutarlos.")
    parser.add_argument("--raiz", default=str(RAIZ_POR_DEFECTO), help="Ruta raíz del repositorio.")
    args = parser.parse_args(argv)

    if not args.sin_ship and not args.dry_run and not args.mensaje.strip():
        parser.error("Debes indicar -m/--mensaje salvo que uses --sin-ship o --dry-run.")

    raiz = Path(args.raiz).resolve()
    paquete = Path(args.paquete) if args.paquete else None
    res = ejecutar_pipeline(
        raiz,
        args.mensaje.strip(),
        dry_run=args.dry_run,
        sin_ship=args.sin_ship,
        sin_paquete=args.sin_paquete,
        sin_sync=args.sin_sync,
        paquete=paquete,
    )
    print(json.dumps(res, ensure_ascii=False))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
