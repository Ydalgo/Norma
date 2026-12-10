# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2
"""Adopcion del estandar NORMA sobre un proyecto ya empezado.

Genera un plan determinista (esquema v1) de lo que falta o sobra respecto al
estandar, lo aplica de forma no destructiva (estructura + licencia sin
sobreescribir salvo --force, cabeceras SPDX en el codigo) y re-ejecuta las
auditorías para mostrar el delta antes/despues.
"""

import json
from datetime import date
from pathlib import Path

from .analyzers.documentation import auditar_documentacion
from .analyzers.security import auditar_seguridad
from .core.config import leer_config
from .core.output import build_result
from .estructura import aplicar_estructura
from .licencias import PRESET_POR_DEFECTO, PRESETS, aplicar_licencia

TIPO = "adopcion"

ZONAS = ("UNIVERSALES", "TECNOLOGIAS", "PROCEDIMIENTOS", "VERIFICACION", "docs", ".github")

_EXCLUIR_DIRS = {".git", ".venv", "venv", "env", "build", "dist", "__pycache__", ".eggs", "node_modules"}


def _leer_config(root: Path) -> dict:
    return leer_config(root)


def _spdx(config: dict) -> str:
    licencia = config.get("licencia") or {}
    autor = licencia.get("autor") or config.get("autor") or "Autor del proyecto"
    anio = str(licencia.get("anio") or date.today().year)
    preset = licencia.get("preset") or PRESET_POR_DEFECTO
    expresion = PRESETS.get(preset, {}).get("spdx", "AGPL-3.0-or-later OR EUPL-1.2")
    return (
        f"# SPDX-FileCopyrightText: {anio} {autor}\n"
        f"# SPDX-License-Identifier: {expresion}\n"
    )


def _python_sin_spdx(root: Path) -> list:
    faltan = []
    for ruta in sorted(root.rglob("*.py")):
        if any(parte in _EXCLUIR_DIRS for parte in ruta.parts):
            continue
        try:
            contenido = ruta.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        cabecera = contenido.splitlines()[:5]
        if not any("SPDX-License-Identifier" in linea for linea in cabecera):
            faltan.append(ruta)
    return faltan


def _plan(root: Path, config: dict) -> list:
    plan = []
    for zona in ZONAS:
        if not (root / zona).is_dir():
            plan.append({"accion": "crear-zona", "detalle": zona, "estado": "pendiente"})
    if not (root / "README.md").exists():
        plan.append({"accion": "crear-readme", "detalle": "README.md", "estado": "pendiente"})
    else:
        readme = (root / "README.md").read_text(encoding="utf-8", errors="ignore").lower()
        if "licencia" not in readme and "license" not in readme:
            plan.append({"accion": "readme-sin-licencia", "detalle": "README.md sin seccion de licencia", "estado": "pendiente"})
    preset = (config.get("licencia") or {}).get("preset") or PRESET_POR_DEFECTO
    if preset not in PRESETS:
        preset = PRESET_POR_DEFECTO
    if not (root / "LICENSE").exists():
        plan.append({"accion": "aplicar-licencia", "detalle": f"preset {preset}", "estado": "pendiente"})
    for ruta in _python_sin_spdx(root):
        plan.append({"accion": "spdx", "detalle": str(ruta.relative_to(root)), "estado": "pendiente"})
    plan.append({"accion": "estructura", "detalle": "ficheros base de git/GitHub", "estado": "pendiente"})
    return plan


def _aplicar(root: Path, plan: list, config: dict, dry_run: bool, force: bool) -> list:
    spdx = _spdx(config)
    preset = (config.get("licencia") or {}).get("preset") or PRESET_POR_DEFECTO
    if preset not in PRESETS:
        preset = PRESET_POR_DEFECTO

    for item in plan:
        if dry_run:
            continue
        acc = item["accion"]
        if acc == "crear-zona":
            zona = root / item["detalle"]
            zona.mkdir(parents=True, exist_ok=True)
            (zona / ".gitkeep").touch(exist_ok=True)
            item["estado"] = "aplicado"
        elif acc == "crear-readme":
            (root / "README.md").write_text(f"# {root.name}\n", encoding="utf-8", newline="\n")
            item["estado"] = "aplicado"
        elif acc == "readme-sin-licencia":
            with (root / "README.md").open("a", encoding="utf-8", newline="\n") as fh:
                fh.write("\n## Licencia\n\nConsulta [LICENSE](LICENSE) y [LICENSING.md](LICENSING.md).\n")
            item["estado"] = "aplicado"
        elif acc == "spdx":
            ruta = root / item["detalle"]
            lineas = ruta.read_text(encoding="utf-8").splitlines(keepends=True)
            idx = 0
            if lineas and lineas[0].startswith("#!"):
                idx = 1
            while idx < len(lineas) and idx < 2 and ("coding:" in lineas[idx] or "coding=" in lineas[idx]):
                idx += 1
            ruta.write_text(
                "".join(lineas[:idx]) + spdx + "".join(lineas[idx:]),
                encoding="utf-8",
            )
            item["estado"] = "aplicado"
        elif acc == "aplicar-licencia":
            aplicar_licencia(preset, str(root), force=force)
            item["estado"] = "aplicado"
        elif acc == "estructura":
            aplicar_estructura(str(root), force=force)
            item["estado"] = "aplicado"
    return plan


def adoptar(repo: str = ".", dry_run: bool = False, force: bool = False) -> dict:
    root = Path(repo).resolve()
    if not root.is_dir():
        return build_result(
            tipo=TIPO,
            estado="error",
            resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
            incidencias=[{
                "identificador": "ADP-001",
                "tipo": TIPO,
                "severidad": "error",
                "referencia": str(root),
                "detalle": "repositorio no encontrado",
            }],
            evidencia="adopcion",
        )

    config = _leer_config(root)
    antes_doc = auditar_documentacion(str(root))
    antes_sec = auditar_seguridad(str(root))

    plan = _plan(root, config)
    plan = _aplicar(root, plan, config, dry_run, force)

    despues_doc = auditar_documentacion(str(root))
    despues_sec = auditar_seguridad(str(root))

    pendientes = [i for i in plan if i["estado"] == "pendiente"]
    advertencias = sum(1 for i in plan if i["accion"] in ("readme-sin-licencia",)) + len(pendientes)
    fallidos = despues_doc["resumen"]["fallidos"] + despues_sec["resumen"]["fallidos"]

    incidencias = [
        {
            "identificador": f"ADP-{n + 2:03d}",
            "tipo": TIPO,
            "severidad": "advertencia",
            "referencia": item["accion"],
            "detalle": item["detalle"] + (" (dry-run, no aplicado)" if item["estado"] == "pendiente" else ""),
        }
        for n, item in enumerate(pendientes)
    ]

    evidencia = json.dumps(
        {
            "modo": "dry-run" if dry_run else "aplicar",
            "plan": plan,
            "documentacion": {"antes": antes_doc["resumen"], "despues": despues_doc["resumen"]},
            "seguridad": {"antes": antes_sec["resumen"], "despues": despues_sec["resumen"]},
        },
        ensure_ascii=False,
    )

    return build_result(
        tipo=TIPO,
        estado="ok" if fallidos == 0 and not pendientes else "incidencias",
        resumen={
            "verificados": len(plan) + 2,
            "superados": len(plan) - len(pendientes) + 2,
            "fallidos": fallidos,
            "advertencias": advertencias,
        },
        incidencias=incidencias,
        evidencia=evidencia,
    )
