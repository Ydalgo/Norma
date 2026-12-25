# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only
"""Adopcion del estandar NORMA sobre un proyecto ya empezado.

Genera un plan determinista (esquema v1) de lo que falta o sobra respecto al
estandar, lo aplica de forma no destructiva (estructura + licencia sin
sobreescribir salvo --force, cabeceras SPDX en el codigo) y re-ejecuta las
auditorías para mostrar el delta antes/despues.

Caracteristicas clave:
- Usa el walker compartido: respeta `.gitignore`, exclusiones por defecto y
  `exclude_paths` de `.norma/config.json`.
- Salida compacta por defecto: agrupa por `(accion, directorio_raiz)` con
  contador y hasta 5 ejemplos; el listado completo solo con `detallado=True`.
- Reconoce cobertura REUSE (`REUSE.toml` + `LICENSES/`) antes de proponer
  cabeceras SPDX archivo por archivo.
- Respeta equivalencias declarativas de `.norma/config.json` (por ejemplo
  `CHANGELOG.md` -> `docs/HISTORIAL/CHANGELOG.md`).
- Inicializa `.norma/project.db` y sus fases canónicas de roadmap cuando el
  proyecto aún no tiene base de datos local.
"""

import json
from datetime import date
from pathlib import Path

from .analyzers.documentation import auditar_documentacion
from .analyzers.security import auditar_seguridad
from .core.config import (
    equivalencias_aplicadas,
    leer_config,
    resolver_equivalencia,
)
from .core.output import build_result
from .core.preferencias import cargar_preferencias
from .core.walker import listar_relativos, sesion_cache_archivos
from .dependencias import ruta_db_proyecto
from .estructura import aplicar_estructura
from .licencias import PRESET_POR_DEFECTO, PRESETS, aplicar_licencia
from .persistence.connection import ProjectDatabase
from .reporting.roadmap_sync import ensure_phases_in_db

TIPO = "adopcion"

ZONAS = ("UNIVERSALES", "TECNOLOGIAS", "PROCEDIMIENTOS", "VERIFICACION", "docs", ".github")
_MAX_EJEMPLOS = 5


def _leer_config(root: Path) -> dict:
    config = dict(leer_config(root))
    prefs = cargar_preferencias(root)
    config.setdefault("idioma", prefs.get("idioma"))
    config.setdefault("pais", prefs.get("pais"))
    config.setdefault("autor", prefs.get("autor"))
    licencia = dict(config.get("licencia") or {})
    licencia.setdefault("autor", prefs.get("autor"))
    licencia.setdefault("anio", prefs.get("anio"))
    licencia.setdefault("preset", prefs.get("licencia_preset"))
    licencia.setdefault("spdx", prefs.get("licencia_spdx"))
    config["licencia"] = licencia
    return config


def _spdx(config: dict) -> str:
    licencia = config.get("licencia") or {}
    autor = licencia.get("autor") or config.get("autor") or "Autor del proyecto"
    anio = str(licencia.get("anio") or date.today().year)
    preset = licencia.get("preset") or PRESET_POR_DEFECTO
    expresion = licencia.get("spdx") or PRESETS.get(preset, PRESETS[PRESET_POR_DEFECTO])["spdx"]
    return (
        f"# SPDX-FileCopyrightText: {anio} {autor}\n"
        f"# SPDX-License-Identifier: {expresion}\n"
    )


def _cobertura_reuse(root: Path) -> bool:
    """True si existe cobertura REUSE valida (`REUSE.toml` + `LICENSES/`)."""
    reuse = root / "REUSE.toml"
    licencias = root / "LICENSES"
    if not (reuse.is_file() and licencias.is_dir()):
        return False
    try:
        contenido = reuse.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return False
    if "SPDX-License-Identifier" not in contenido:
        return False
    if "SPDX-FileCopyrightText" not in contenido and "SPDX-FileCopyright" not in contenido:
        return False
    try:
        return any(
            p.is_file() and p.suffix.lower() in (".txt", ".md", ".license")
            for p in licencias.iterdir()
        )
    except OSError:
        return False


def _python_sin_spdx(root: Path, config: dict) -> list:
    faltan = []
    for rel in listar_relativos(root, extensiones=".py", config=config):
        ruta = root / rel
        try:
            contenido = ruta.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        cabecera = contenido.splitlines()[:5]
        if not any("SPDX-License-Identifier" in linea for linea in cabecera):
            faltan.append(rel)
    return faltan


def _ruta_efectiva(root: Path, rel: str, config: dict):
    """Ruta existente para `rel` o su equivalencia declarada en `.norma/`."""
    directa = root / rel
    if directa.exists():
        return directa
    equivalencia = resolver_equivalencia(root, rel, config)
    if equivalencia:
        return root / equivalencia
    return None


def _plan(root: Path, config: dict):
    plan = []
    for zona in ZONAS:
        if not (root / zona).is_dir():
            plan.append({"accion": "crear-zona", "detalle": zona, "estado": "pendiente"})
    readme = _ruta_efectiva(root, "README.md", config)
    if readme is None:
        plan.append({"accion": "crear-readme", "detalle": "README.md", "estado": "pendiente"})
    else:
        try:
            texto = readme.read_text(encoding="utf-8", errors="ignore").lower()
        except OSError:
            texto = ""
        if "licencia" not in texto and "license" not in texto:
            plan.append({"accion": "readme-sin-licencia", "detalle": "README.md sin seccion de licencia", "estado": "pendiente"})
    preset = (config.get("licencia") or {}).get("preset") or PRESET_POR_DEFECTO
    if preset not in PRESETS:
        preset = PRESET_POR_DEFECTO
    if _ruta_efectiva(root, "LICENSE", config) is None:
        plan.append({"accion": "aplicar-licencia", "detalle": f"preset {preset}", "estado": "pendiente"})
    if not _cobertura_reuse(root):
        for rel in _python_sin_spdx(root, config):
            plan.append({"accion": "spdx", "detalle": rel, "estado": "pendiente"})
    db_path = ruta_db_proyecto(root)
    if not db_path.is_file():
        detalle_db = (
            db_path.relative_to(root).as_posix()
            if db_path.is_relative_to(root)
            else db_path.name
        )
        plan.append({"accion": "inicializar-db", "detalle": detalle_db, "estado": "pendiente"})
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
            readme = _ruta_efectiva(root, "README.md", config) or (root / "README.md")
            with readme.open("a", encoding="utf-8", newline="\n") as fh:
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
        elif acc == "inicializar-db":
            db = ProjectDatabase(root)
            try:
                db.initialize()
                ensure_phases_in_db(db.connect())
            finally:
                db.close()
            item["estado"] = "aplicado"
        elif acc == "estructura":
            aplicar_estructura(str(root), force=force)
            item["estado"] = "aplicado"
    return plan


def _directorio_raiz(detalle: str) -> str:
    rel = str(detalle).replace("\\", "/")
    return rel.split("/", 1)[0] if "/" in rel else "."


def _agrupar(items: list) -> list:
    """Agrupa por (accion, directorio_raiz) con contador y hasta 5 ejemplos."""
    grupos = {}
    orden = []
    for item in items:
        accion = item["accion"]
        directorio = _directorio_raiz(item["detalle"]) if accion == "spdx" else "."
        clave = (accion, directorio)
        if clave not in grupos:
            grupos[clave] = {
                "accion": accion,
                "directorio_raiz": directorio,
                "cantidad": 0,
                "ejemplos": [],
                "estados": {},
            }
            orden.append(clave)
        grupo = grupos[clave]
        grupo["cantidad"] += 1
        if len(grupo["ejemplos"]) < _MAX_EJEMPLOS:
            grupo["ejemplos"].append(str(item["detalle"]).replace("\\", "/"))
        estado = item.get("estado", "pendiente")
        grupo["estados"][estado] = grupo["estados"].get(estado, 0) + 1
    resultado = []
    for clave in orden:
        grupo = grupos[clave]
        estados = grupo.pop("estados")
        if len(estados) == 1:
            grupo["estado"] = next(iter(estados))
        else:
            grupo["estado"] = "mixto"
        resultado.append(grupo)
    return resultado


def _incidencias_pendientes(pendientes: list, detallado: bool) -> list:
    if detallado:
        return [
            {
                "identificador": f"ADP-{n + 2:03d}",
                "tipo": TIPO,
                "severidad": "advertencia",
                "referencia": item["accion"],
                "detalle": item["detalle"] + " (dry-run, no aplicado)"
                if item["estado"] == "pendiente"
                else item["detalle"],
            }
            for n, item in enumerate(pendientes)
        ]
    compactas = []
    for n, grupo in enumerate(_agrupar(pendientes)):
        ejemplos = ", ".join(grupo["ejemplos"])
        resto = grupo["cantidad"] - len(grupo["ejemplos"])
        sufijo = f" (+{resto} mas)" if resto > 0 else ""
        compactas.append(
            {
                "identificador": f"ADP-{n + 2:03d}",
                "tipo": TIPO,
                "severidad": "advertencia",
                "referencia": grupo["accion"],
                "detalle": (
                    f"{grupo['cantidad']} {grupo['accion']} pendiente(s) en "
                    f"{grupo['directorio_raiz']}: {ejemplos}{sufijo} "
                    "(dry-run, no aplicado)"
                ),
            }
        )
    return compactas


def adoptar(
    repo: str = ".",
    dry_run: bool = False,
    force: bool = False,
    detallado: bool = False,
) -> dict:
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
    with sesion_cache_archivos():
        antes_doc = auditar_documentacion(str(root))
        antes_sec = auditar_seguridad(str(root))
        plan = _plan(root, config)

    plan = _aplicar(root, plan, config, dry_run, force)

    with sesion_cache_archivos():
        despues_doc = auditar_documentacion(str(root))
        despues_sec = auditar_seguridad(str(root))

    pendientes = [i for i in plan if i["estado"] == "pendiente"]
    advertencias = sum(1 for i in plan if i["accion"] in ("readme-sin-licencia",)) + len(pendientes)
    fallidos = despues_doc["resumen"]["fallidos"] + despues_sec["resumen"]["fallidos"]

    incidencias = _incidencias_pendientes(pendientes, detallado)
    cobertura = "reuse_toml" if _cobertura_reuse(root) else "cabeceras"
    evidencia = {
        "modo": "dry-run" if dry_run else "aplicar",
        "cobertura_spdx": cobertura,
        "equivalencias": equivalencias_aplicadas(root, config),
        "total_acciones": len(plan),
        "pendientes": len(pendientes),
        "plan": _agrupar(plan),
        "documentacion": {"antes": antes_doc["resumen"], "despues": despues_doc["resumen"]},
        "seguridad": {"antes": antes_sec["resumen"], "despues": despues_sec["resumen"]},
    }
    if detallado:
        evidencia["plan_detalle"] = plan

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
