# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Pipeline único de publicación compatible con cualquier proyecto NORMA (F5.3).

Orden determinista (cada paso se omite si no aplica al proyecto):
1. `pre_gate`: `norma ejecutar --flujo entrega` (bloqueante; omitible con `--sin-pregate`).
2. `pruebas`: `pytest` si existe carpeta de pruebas (omitible con `--sin-pruebas`).
3. `versionar`: `norma versionar <nivel>` (`VER-014`; omitible con `--sin-versionar`).
4. `sbom_generar`: regenera `sbom.spdx.json` si existe.
5. `render`: `norma render` (Markdown autogenerado desde JSON de `.norma/`).
6. `roadmap_sync`: si existen `docs/ROADMAP.md` o `CHANGELOG.md`.
7. `sello_generar`: si existe `.norma/sello.json`.
8. `gtm_ship`: `gtm ship --all -m "<mensaje>"` (omitible con `--sin-ship`).
9. `reinstalar_paquete`: `pip install` *(modalidad `con_paquete`)*.
10. `integrar`: `norma integrar --save-root` *(solo si el paquete es NORMA)*.
11. `doc_tecnico`: `norma doc-tecnico generar`.

Si un paso falla, se detiene de inmediato y devuelve código distinto de cero.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

RAIZ_POR_DEFECTO = Path(__file__).resolve().parent.parent
NIVELES_VERSION = ("parche", "menor", "mayor")
_FUENTES_VERSION = ("pyproject.toml", "NORMA/pyproject.toml", "package.json", "Cargo.toml")
_OPCIONES = ("sin_versionar", "sin_ship", "sin_paquete", "sin_sync", "sin_pregate", "sin_pruebas")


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


def tiene_fuente_version(raiz: Path) -> bool:
    """Indica si el repositorio declara alguna fuente de versión estándar."""
    return any((raiz / rel).is_file() for rel in _FUENTES_VERSION)


def _norma_local(paquete: Path | None) -> bool:
    return paquete is not None and (paquete / "norma" / "__init__.py").is_file()


def _cmd_norma(local: bool, *args: str) -> list[str]:
    """Usa el código fuente local de NORMA si existe; si no, el binario global."""
    return [sys.executable, "-m", "norma", *args] if local else ["norma", *args]


def _cmd_sbom(raiz: Path, local: bool) -> list[str]:
    script_sbom = raiz / "scripts" / "sbom.py"
    if script_sbom.is_file():
        return [sys.executable, str(script_sbom), "generar", "--repo", str(raiz)]
    return _cmd_norma(local, "sbom", "generar", "--repo", str(raiz))


def _dir_pruebas(raiz: Path, paquete: Path | None) -> Path | None:
    for cand in ([paquete / "tests"] if paquete else []) + [raiz / "tests"]:
        if cand.is_dir():
            return cand
    return None


def _pasos_previos(raiz: Path, nivel: str, op: dict, paquete: Path | None, local: bool) -> list:
    pasos: list[tuple[str, list[str]]] = []
    if not op["sin_pregate"]:
        pasos.append(("pre_gate", _cmd_norma(local, "--modo", "vibecoding", "--detalle", "minimo", "ejecutar", "--flujo", "entrega", "--repo", str(raiz))))
    tests = None if op["sin_pruebas"] else _dir_pruebas(raiz, paquete)
    if tests is not None:
        pasos.append(("pruebas", [sys.executable, "-m", "pytest", str(tests), "-q"]))
    if not op["sin_versionar"] and tiene_fuente_version(raiz):
        pasos.append(("versionar", _cmd_norma(local, "versionar", nivel, "--repo", str(raiz))))
    if (raiz / "sbom.spdx.json").is_file() or (raiz / "SBOM.spdx.json").is_file():
        pasos.append(("sbom_generar", _cmd_sbom(raiz, local)))
    if (raiz / ".norma").is_dir():
        pasos.append(("render", _cmd_norma(local, "render", "--repo", str(raiz))))
    if not op["sin_sync"] and ((raiz / "docs" / "ROADMAP.md").is_file() or (raiz / "CHANGELOG.md").is_file()):
        pasos.append(("roadmap_sync", _cmd_norma(local, "roadmap", "sync", "--repo", str(raiz))))
    if (raiz / ".norma" / "sello.json").is_file():
        pasos.append(("sello_generar", _cmd_norma(local, "sello", "generar", "--repo", str(raiz))))
    return pasos


def construir_pasos(
    raiz: Path,
    mensaje: str,
    *,
    nivel: str = "parche",
    paquete: Path | None = None,
    **opciones: bool,
) -> tuple[str, list[tuple[str, list[str]]]]:
    """Devuelve `(modalidad, pasos)` del pipeline según el tipo de proyecto."""
    op = {k: bool(opciones.get(k, False)) for k in _OPCIONES}
    ruta_paquete = None
    if not op["sin_paquete"]:
        ruta_paquete = paquete.resolve() if paquete is not None else detectar_paquete_python(raiz)
    local = _norma_local(ruta_paquete)
    pasos = _pasos_previos(raiz, nivel, op, ruta_paquete, local)
    if not op["sin_ship"]:
        pasos.append(("gtm_ship", ["gtm", "ship", "--all", "-m", mensaje]))
    modalidad = "base"
    if ruta_paquete is not None:
        modalidad = "con_paquete"
        pasos.append(("reinstalar_paquete", [sys.executable, "-m", "pip", "install", str(ruta_paquete), "--no-build-isolation", "--no-deps"]))
        if local:
            pasos.append(("integrar", ["norma", "integrar", "--save-root", "--repo", str(raiz)]))
    pasos.append(("doc_tecnico", _cmd_norma(local, "doc-tecnico", "generar", "--repo", str(raiz))))
    return modalidad, pasos


def _entorno(paquete: Path | None) -> dict:
    env = dict(os.environ)
    if _norma_local(paquete):
        previo = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = str(paquete) + (os.pathsep + previo if previo else "")
    return env


def ejecutar_pipeline(
    raiz: Path,
    mensaje: str,
    *,
    nivel: str = "parche",
    dry_run: bool = False,
    paquete: Path | None = None,
    **opciones: bool,
) -> dict:
    """Ejecuta los pasos en secuencia, deteniéndose en el primer fallo."""
    modalidad, pasos = construir_pasos(raiz, mensaje, nivel=nivel, paquete=paquete, **opciones)
    base = {"modalidad": modalidad, "nivel": nivel, "dry_run": dry_run}
    if dry_run:
        return {"ok": True, **base, "pasos": [{"id": n, "cmd": c, "estado": "simulado"} for n, c in pasos]}

    ruta_paquete = None if opciones.get("sin_paquete") else (paquete or detectar_paquete_python(raiz))
    env = _entorno(ruta_paquete)
    resultados: list[dict] = []
    for nombre, cmd in pasos:
        try:
            proc = subprocess.run(
                cmd, cwd=str(raiz), capture_output=True, text=True,
                encoding="utf-8", errors="replace", shell=False, env=env,
            )
        except OSError as exc:
            resultados.append({"id": nombre, "estado": "error", "detalle": str(exc)})
            return {"ok": False, **base, "pasos": resultados}
        entrada: dict = {"id": nombre, "estado": "ok" if proc.returncode == 0 else "error", "codigo": proc.returncode}
        if proc.returncode != 0:
            cola = (proc.stderr or proc.stdout or "").strip()[-400:]
            if cola:
                entrada["detalle"] = cola
            resultados.append(entrada)
            return {"ok": False, **base, "pasos": resultados}
        resultados.append(entrada)
    return {"ok": True, **base, "pasos": resultados}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pipeline único de publicación NORMA (pre-gate + versionado + render + ship).")
    parser.add_argument("-m", "--mensaje", default="", help="Mensaje de commit para gtm ship.")
    parser.add_argument("--nivel", choices=NIVELES_VERSION, default="parche", help="Nivel de incremento X.Y.Z (defecto: parche).")
    for flag in _OPCIONES:
        parser.add_argument("--" + flag.replace("_", "-"), action="store_true", dest=flag)
    parser.add_argument("--paquete", default=None, help="Ruta explícita del paquete Python (pyproject.toml).")
    parser.add_argument("--dry-run", action="store_true", help="Muestra los pasos sin ejecutarlos.")
    parser.add_argument("--raiz", default=str(RAIZ_POR_DEFECTO), help="Ruta raíz del repositorio.")
    args = parser.parse_args(argv)

    if not args.sin_ship and not args.dry_run and not args.mensaje.strip():
        parser.error("Debes indicar -m/--mensaje salvo que uses --sin-ship o --dry-run.")

    res = ejecutar_pipeline(
        Path(args.raiz).resolve(),
        args.mensaje.strip(),
        nivel=args.nivel,
        dry_run=args.dry_run,
        paquete=Path(args.paquete) if args.paquete else None,
        **{k: getattr(args, k) for k in _OPCIONES},
    )
    print(json.dumps(res, ensure_ascii=False))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
