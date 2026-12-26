# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Trinquete de línea base, regla Boy Scout y cobertura de módulos nuevos."""

from __future__ import annotations

from pathlib import Path

from ...core.git import run_git
from ...core.walker import normalizar_rel
from .config import (
    EXTENSIONES_CODIGO,
    EXTENSIONES_CSS,
    MARCADOR_JUSTIFICACION,
    debe_omitir_archivo,
    es_archivo_test,
)


def cambios_git_detalle(root: Path) -> tuple[set[str], set[str]]:
    """Devuelve (archivos_nuevos, archivos_modificados) según `git status`."""
    proc = run_git(str(root), ["status", "--porcelain", "-uall"])
    if proc.returncode != 0:
        return set(), set()
    nuevos: set[str] = set()
    modificados: set[str] = set()
    for linea in proc.stdout.splitlines():
        if len(linea) < 4:
            continue
        xy = linea[:2]
        ruta = linea[3:].strip()
        if " -> " in ruta:
            ruta = ruta.split(" -> ", 1)[1].strip()
        norm = normalizar_rel(ruta.strip('"'))
        if xy == "??" or "A" in xy:
            nuevos.add(norm)
        elif "M" in xy or "R" in xy:
            modificados.add(norm)
    return nuevos, modificados


def calcular_delta_baseline(
    conteo_actual: dict[str, int],
    baseline_map: dict[str, dict],
) -> list[dict]:
    """Compara el tamaño actual contra la línea base (`antes -> ahora`, `%`)."""
    deltas = []
    for rel, info in sorted(baseline_map.items()):
        antes = int(info.get("lineas") or 0)
        if antes <= 0 or rel not in conteo_actual:
            continue
        ahora = conteo_actual[rel]
        delta = ahora - antes
        pct = round((delta / antes) * 100.0, 2)
        if delta > 0:
            estado = "empeora"
        elif delta < 0:
            estado = "mejora"
        else:
            estado = "igual"
        deltas.append({
            "archivo": rel,
            "antes": antes,
            "ahora": ahora,
            "delta": delta,
            "delta_pct": pct,
            "estado": estado,
        })
    return deltas


def tiene_justificacion_adr(root: Path, rel: str, cfg: dict, lineas: list[str]) -> str | None:
    """Busca justificación explícita en config, ADR o comentario del archivo."""
    justificaciones = cfg.get("justificaciones") or {}
    if rel in justificaciones:
        return str(justificaciones[rel])
    for ln in lineas[:40]:
        if MARCADOR_JUSTIFICACION in ln:
            return ln.split(MARCADOR_JUSTIFICACION, 1)[1].strip() or "marcado en archivo"
    carpeta_adr = root / "docs" / "DECISIONES"
    if carpeta_adr.is_dir():
        nombre = Path(rel).name
        for adr in sorted(carpeta_adr.glob("*.md")):
            try:
                texto = adr.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if rel in texto or nombre in texto:
                return f"referenciado en docs/DECISIONES/{adr.name}"
    return None


def verificar_boy_scout(
    root: Path,
    modificados: set[str],
    conteo_actual: dict[str, int],
    baseline_map: dict[str, dict],
    archivos_lineas: dict[str, list[str]],
    cfg: dict,
) -> list[dict]:
    """Exige reducción o justificación al tocar un archivo legacy sobre umbral."""
    max_arch = cfg["max_lineas_archivo"]
    pendientes = []
    for rel in sorted(modificados):
        if rel not in baseline_map or rel not in conteo_actual:
            continue
        antes = int(baseline_map[rel].get("lineas") or 0)
        ahora = conteo_actual[rel]
        if antes <= max_arch and ahora <= max_arch:
            continue
        if ahora < antes:
            continue  # extrajo al menos una responsabilidad (reducción real)
        motivo = tiene_justificacion_adr(root, rel, cfg, archivos_lineas.get(rel, []))
        if motivo:
            continue
        pendientes.append({
            "archivo": rel,
            "antes": antes,
            "ahora": ahora,
            "delta": ahora - antes,
            "motivo": (
                f"archivo legacy tocado ({antes} -> {ahora} lineas) sin reducir tamano "
                "ni justificar en arquitectura.justificaciones o docs/DECISIONES/"
            ),
        })
    return pendientes


def _existe_test_asociado(rel: str, tests_disponibles: dict[str, str]) -> bool:
    """Comprueba si algún archivo de test cubre el módulo nuevo por nombre o import."""
    stem = Path(rel).stem.lower()
    if not stem or stem == "__init__":
        return True
    patrones_nombre = {
        f"test_{stem}.py",
        f"{stem}_test.py",
        f"{stem}.test.js",
        f"{stem}.spec.js",
        f"{stem}.test.ts",
        f"{stem}.spec.ts",
        f"{stem}.test.jsx",
        f"{stem}.spec.tsx",
    }
    for test_rel, contenido in tests_disponibles.items():
        if Path(test_rel).name.lower() in patrones_nombre:
            return True
        if stem in contenido:
            return True
    return False


def detectar_modulos_sin_test(
    root: Path,
    nuevos: set[str],
    todos_archivos: list[Path],
    cfg: dict,
) -> list[dict]:
    """Identifica módulos nuevos de código en el diff sin test unitario/contrato."""
    if not cfg.get("exigir_test_modulo_nuevo", True) or not nuevos:
        return []
    tests_disponibles: dict[str, str] = {}
    for ruta in todos_archivos:
        rel = normalizar_rel(ruta.relative_to(root).as_posix())
        if es_archivo_test(rel):
            try:
                tests_disponibles[rel] = ruta.read_text(encoding="utf-8", errors="ignore").lower()
            except OSError:
                tests_disponibles[rel] = ""

    sin_test = []
    for rel in sorted(nuevos):
        if debe_omitir_archivo(rel, cfg) or es_archivo_test(rel):
            continue
        suf = Path(rel).suffix.lower()
        if suf not in EXTENSIONES_CODIGO or suf in EXTENSIONES_CSS:
            continue
        if Path(rel).name == "__init__.py":
            continue
        if not (root / rel).is_file():
            continue
        if not _existe_test_asociado(rel, tests_disponibles):
            stem = Path(rel).stem
            sin_test.append({
                "archivo": rel,
                "sugerencia": f"Crear prueba minima (ej. tests/test_{stem}.py) que ejercite {rel}.",
            })
    return sin_test
