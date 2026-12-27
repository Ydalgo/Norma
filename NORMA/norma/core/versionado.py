# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Gestión y verificación del versionado normalizado X.Y.Z con arrastre.

Regla por defecto (UNIVERSALES/versionado.md):
- Formato: `MAYOR.MENOR.PARCHE` (unidad.décima.milésima).
- Límites por defecto: `0..99` para `PARCHE` y `MENOR`.
- `parche`: +1 a `Z`; si supera `limite_parche`, `Z=0` y +1 a `Y` (con arrastre a `X`).
- `menor`: +1 a `Y` y `Z=0`; si supera `limite_menor`, `Y=0` y +1 a `X`.
- `mayor`: +1 a `X`, `Y=0` y `Z=0`.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .config import leer_config
from .git import run_git

LIMITE_PARCHE_DEFECTO = 99
LIMITE_MENOR_DEFECTO = 99
NIVELES_VALIDOS = ("parche", "menor", "mayor")

_RE_VERSION = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
_RE_PYPROJECT_VERSION = re.compile(
    r'(?m)^(\s*version\s*=\s*")([^"]+)(")'
)
_RE_APP_VERSION = re.compile(
    r'(?m)^(\s*APP_VERSION(?:\s*:\s*str)?\s*=\s*")([^"]+)(")'
)
_RE_JSON_VERSION = re.compile(
    r'(?m)^(\s*"version"\s*:\s*")([^"]+)(")'
)
_RE_DUNDER_VERSION = re.compile(
    r'(?m)^(\s*__version__\s*=\s*")([^"]+)(")'
)

_PATRONES_FUENTE = (
    ("pyproject.toml", _RE_PYPROJECT_VERSION),
    ("NORMA/pyproject.toml", _RE_PYPROJECT_VERSION),
    ("NORMA/norma/dependencias.py", _RE_APP_VERSION),
    ("norma/dependencias.py", _RE_APP_VERSION),
    ("package.json", _RE_JSON_VERSION),
    ("Cargo.toml", _RE_PYPROJECT_VERSION),
)

_EXT_CODIGO_BUMP = (
    ".py", ".js", ".jsx", ".ts", ".tsx", ".rs", ".go", ".java",
    ".cs", ".php", ".c", ".cpp", ".sql", ".sh", ".ps1",
)


def parsear_version(version: str) -> tuple[int, int, int]:
    """Parsea una cadena `X.Y.Z` y lanza ValueError si no cumple el formato."""
    m = _RE_VERSION.match(str(version).strip())
    if not m:
        raise ValueError(f"version invalida (se espera X.Y.Z): {version!r}")
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def incrementar_version(
    version: str,
    nivel: str = "parche",
    *,
    limite_parche: int = LIMITE_PARCHE_DEFECTO,
    limite_menor: int = LIMITE_MENOR_DEFECTO,
) -> str:
    """Incrementa una versión `X.Y.Z` aplicando la regla de arrastre."""
    if nivel not in NIVELES_VALIDOS:
        raise ValueError(f"nivel invalido: {nivel!r}; usa uno de {NIVELES_VALIDOS}")
    if limite_parche < 0 or limite_menor < 0:
        raise ValueError("los limites de versionado no pueden ser negativos")

    mayor, menor, parche = parsear_version(version)
    if nivel == "parche":
        parche += 1
        if parche > limite_parche:
            parche = 0
            menor += 1
            if menor > limite_menor:
                menor = 0
                mayor += 1
    elif nivel == "menor":
        parche = 0
        menor += 1
        if menor > limite_menor:
            menor = 0
            mayor += 1
    else:  # mayor
        mayor += 1
        menor = 0
        parche = 0
    return f"{mayor}.{menor}.{parche}"


def limites_config(root: Path) -> tuple[int, int]:
    """Lee límites opcionales de `.norma/config.json` bajo `versionado`."""
    cfg = leer_config(root).get("versionado")
    if not isinstance(cfg, dict):
        return LIMITE_PARCHE_DEFECTO, LIMITE_MENOR_DEFECTO
    lim_p = cfg.get("limite_parche", LIMITE_PARCHE_DEFECTO)
    lim_m = cfg.get("limite_menor", LIMITE_MENOR_DEFECTO)
    try:
        lp = int(lim_p)
        lm = int(lim_m)
    except (TypeError, ValueError):
        return LIMITE_PARCHE_DEFECTO, LIMITE_MENOR_DEFECTO
    if lp < 0 or lm < 0:
        return LIMITE_PARCHE_DEFECTO, LIMITE_MENOR_DEFECTO
    return lp, lm


def _patron_para_ruta(rel: str) -> re.Pattern[str]:
    nombre = Path(rel).name.lower()
    if nombre in ("pyproject.toml", "cargo.toml"):
        return _RE_PYPROJECT_VERSION
    if nombre == "package.json":
        return _RE_JSON_VERSION
    if nombre == "dependencias.py":
        return _RE_APP_VERSION
    return _RE_DUNDER_VERSION


def detectar_fuentes(root: Path) -> list[tuple[str, Path, re.Pattern[str]]]:
    """Detecta los archivos de versión aplicables dentro del repositorio."""
    cfg = leer_config(root).get("versionado")
    configurados = cfg.get("archivos") if isinstance(cfg, dict) else None
    encontrados: list[tuple[str, Path, re.Pattern[str]]] = []
    if isinstance(configurados, list) and configurados:
        for item in configurados:
            rel = str(item).strip().replace("\\", "/")
            if not rel:
                continue
            ruta = root / rel
            if ruta.is_file():
                encontrados.append((rel, ruta, _patron_para_ruta(rel)))
        return encontrados

    vistos: set[Path] = set()
    for rel, patron in _PATRONES_FUENTE:
        ruta = (root / rel).resolve()
        if ruta.is_file() and ruta not in vistos:
            vistos.add(ruta)
            encontrados.append((rel, ruta, patron))
    return encontrados


def leer_versiones(root: Path) -> dict[str, Any]:
    """Lee las versiones declaradas en las fuentes del repositorio."""
    root = Path(root).resolve()
    fuentes = detectar_fuentes(root)
    valores: dict[str, str] = {}
    invalidas: list[dict[str, str]] = []
    for rel, ruta, patron in fuentes:
        try:
            texto = ruta.read_text(encoding="utf-8")
        except OSError:
            continue
        m = patron.search(texto)
        if not m:
            continue
        val = m.group(2).strip()
        valores[rel] = val
        try:
            parsear_version(val)
        except ValueError as exc:
            invalidas.append({"referencia": rel, "valor": val, "detalle": str(exc)})
    unicas = sorted(set(valores.values()))
    return {
        "fuentes": valores,
        "version_actual": unicas[0] if len(unicas) == 1 else None,
        "sincronizadas": len(unicas) <= 1 and not invalidas,
        "invalidas": invalidas,
        "versiones_distintas": unicas,
    }


def _hay_cambios_codigo_git(root: Path) -> bool:
    """True si hay archivos de código con cambios sin commitear en Git."""
    proc = run_git(root, ["status", "--porcelain"])
    if proc.returncode != 0 or not proc.stdout:
        return False
    for linea in proc.stdout.splitlines():
        ruta = linea[3:].strip().strip('"').replace("\\", "/")
        if " -> " in ruta:
            ruta = ruta.split(" -> ", 1)[1].strip()
        if ruta.lower().endswith(_EXT_CODIGO_BUMP):
            return True
    return False


def _version_en_head(root: Path, rel: str, patron: re.Pattern[str]) -> str | None:
    proc = run_git(root, ["show", f"HEAD:{rel}"])
    if proc.returncode != 0 or not proc.stdout:
        return None
    m = patron.search(proc.stdout)
    return m.group(2).strip() if m else None


def verificar_bump_pendiente(
    root: Path,
    datos: dict[str, Any],
    *,
    exigir_bump: bool = False,
) -> list[dict[str, str]]:
    """Emite `VER-014` si hay cambios de código sin incrementar la versión respecto a HEAD."""
    actual = datos.get("version_actual")
    if not actual or not _hay_cambios_codigo_git(root):
        return []
    fuentes = detectar_fuentes(root)
    if not fuentes:
        return []
    rel0, _, pat0 = fuentes[0]
    en_head = _version_en_head(root, rel0, pat0)
    if not en_head or en_head != actual:
        return []
    return [
        {
            "identificador": "VER-014",
            "tipo": "verificacion",
            "severidad": "error" if exigir_bump else "advertencia",
            "referencia": rel0,
            "detalle": (
                f"hay cambios de codigo pendientes sin incrementar la version ({actual}); "
                "ejecuta `norma versionar parche|menor|mayor` antes de publicar"
            ),
        }
    ]


def verificar_versionado(
    root: Path,
    *,
    exigir_bump: bool = False,
) -> tuple[bool, list[dict[str, str]], dict[str, Any]]:
    """Evalúa formato X.Y.Z, sincronización entre fuentes y bump pendiente (VER-014)."""
    datos = leer_versiones(root)
    if not datos["fuentes"]:
        return True, [], datos

    incidencias: list[dict[str, str]] = []
    for item in datos["invalidas"]:
        incidencias.append(
            {
                "identificador": "VER-010",
                "tipo": "verificacion",
                "severidad": "error",
                "referencia": item["referencia"],
                "detalle": f"version invalida ({item['valor']}): debe seguir formato X.Y.Z",
            }
        )
    if len(datos["versiones_distintas"]) > 1:
        detalle_fuentes = ", ".join(f"{k}={v}" for k, v in sorted(datos["fuentes"].items()))
        incidencias.append(
            {
                "identificador": "VER-011",
                "tipo": "verificacion",
                "severidad": "error",
                "referencia": "versionado",
                "detalle": f"versiones desincronizadas: {detalle_fuentes}",
            }
        )
    incidencias.extend(verificar_bump_pendiente(Path(root).resolve(), datos, exigir_bump=exigir_bump))
    hay_errores = any(i["severidad"] == "error" for i in incidencias)
    return not hay_errores, incidencias, datos


def aplicar_version(root: Path, nivel: str = "parche", *, dry_run: bool = False) -> dict[str, Any]:
    """Calcula y aplica el incremento de versión a todas las fuentes detectadas."""
    root = Path(root).resolve()
    estado = leer_versiones(root)
    if not estado["fuentes"]:
        raise ValueError("no se encontraron fuentes de version (pyproject.toml / dependencias.py)")
    if estado["invalidas"] or len(estado["versiones_distintas"]) > 1:
        raise ValueError(
            "las fuentes de version deben ser validas y coincidir antes de incrementar: "
            + str(estado["fuentes"])
        )
    actual = estado["version_actual"]
    lim_p, lim_m = limites_config(root)
    nueva = incrementar_version(actual, nivel, limite_parche=lim_p, limite_menor=lim_m)
    actualizados: list[str] = []

    for rel, ruta, patron in detectar_fuentes(root):
        if rel not in estado["fuentes"]:
            continue
        if not dry_run:
            texto = ruta.read_text(encoding="utf-8")
            nuevo_texto, count = patron.subn(rf"\g<1>{nueva}\g<3>", texto, count=1)
            if count:
                ruta.write_text(nuevo_texto, encoding="utf-8")
                actualizados.append(rel)
        else:
            actualizados.append(rel)

    return {
        "anterior": actual,
        "nueva": nueva,
        "nivel": nivel,
        "limite_parche": lim_p,
        "limite_menor": lim_m,
        "archivos": actualizados,
        "dry_run": dry_run,
    }
