# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Orquestador principal de la auditoría de arquitectura modular."""

from __future__ import annotations

import json
from pathlib import Path

from ...core.output import build_result
from ...core.walker import listar_archivos, normalizar_rel
from .config import (
    EXTENSIONES_CODIGO,
    cargar_config_arquitectura,
    debe_omitir_archivo,
    es_archivo_test,
    leer_baseline,
)
from .metricas import (
    detectar_bloques_duplicados,
    detectar_ciclos_imports,
    detectar_funciones_fusionables,
    evaluar_cohesion_entrypoint,
    extraer_funciones,
    leer_lineas,
    sugerir_extraccion,
)
from .trinquete import (
    calcular_delta_baseline,
    cambios_git_detalle,
    detectar_modulos_sin_test,
    verificar_boy_scout,
)

TIPO = "arquitectura"


def _incidencia(identificador: str, referencia: str, detalle: str, severidad: str = "error") -> dict:
    return {
        "identificador": identificador,
        "tipo": TIPO,
        "severidad": severidad,
        "referencia": referencia,
        "detalle": detalle,
    }


def _recolectar_archivos(root: Path, cfg: dict) -> tuple[list[Path], dict[str, list[str]], dict[str, int]]:
    """Lista los archivos de código aplicables y devuelve sus líneas y conteos."""
    todos = listar_archivos(root, extensiones=EXTENSIONES_CODIGO)
    archivos_lineas: dict[str, list[str]] = {}
    conteo: dict[str, int] = {}
    for ruta in todos:
        rel = normalizar_rel(ruta.relative_to(root).as_posix())
        if debe_omitir_archivo(rel, cfg) or es_archivo_test(rel):
            continue
        lineas = leer_lineas(ruta)
        archivos_lineas[rel] = lineas
        conteo[rel] = len(lineas)
    return todos, archivos_lineas, conteo


def _evaluar_tamano_archivo(
    rel: str,
    n: int,
    funcs: list[dict],
    cfg: dict,
    modo: str,
    base_entry: dict | None,
    delta_info: dict | None,
    incidencias: list[dict],
    archivos_fuera: list[dict],
    sugerencias: list[str],
) -> None:
    if n > cfg["max_lineas_archivo"]:
        sug = sugerir_extraccion(rel, n, funcs)
        if modo == "legacy" and base_entry and n <= base_entry["lineas"]:
            estado_arch = "legacy_congelado" if n == base_entry["lineas"] else "legacy_mejora"
        elif modo == "legacy" and base_entry and n > base_entry["lineas"]:
            estado_arch = "empeora"
            incidencias.append(_incidencia(
                "ARQ-003", rel,
                f"archivo legacy crecio sobre la baseline: {base_entry['lineas']} -> {n} lineas ({delta_info['delta_pct']:+}%)",
            ))
        else:
            estado_arch = "excede"
            incidencias.append(_incidencia(
                "ARQ-001", rel,
                f"archivo supera max_lineas_archivo ({n} > {cfg['max_lineas_archivo']}): {sug}",
            ))
        archivos_fuera.append({
            "archivo": rel,
            "lineas": n,
            "limite": cfg["max_lineas_archivo"],
            "estado": estado_arch,
            "baseline_lineas": base_entry["lineas"] if base_entry else None,
            "delta": delta_info["delta"] if delta_info else None,
            "delta_pct": delta_info["delta_pct"] if delta_info else None,
            "sugerencia": sug,
        })
        sugerencias.append(sug)
    elif n > cfg["aviso_lineas_archivo"]:
        incidencias.append(_incidencia(
            "ARQ-002", rel,
            f"archivo supera aviso_lineas_archivo ({n} > {cfg['aviso_lineas_archivo']})",
            severidad="advertencia",
        ))
        archivos_fuera.append({
            "archivo": rel,
            "lineas": n,
            "limite": cfg["aviso_lineas_archivo"],
            "estado": "aviso",
            "baseline_lineas": base_entry["lineas"] if base_entry else None,
            "delta": delta_info["delta"] if delta_info else None,
            "delta_pct": delta_info["delta_pct"] if delta_info else None,
            "sugerencia": sugerir_extraccion(rel, n, funcs),
        })


def _evaluar_funciones_archivo(
    rel: str,
    funcs: list[dict],
    cfg: dict,
    modo: str,
    base_entry: dict | None,
    nuevos: set[str],
    incidencias: list[dict],
) -> None:
    for f in funcs:
        if f["lineas"] > cfg["max_lineas_funcion"]:
            en_base_legacy = modo == "legacy" and base_entry is not None
            if en_base_legacy and rel not in nuevos:
                incidencias.append(_incidencia(
                    "ARQ-004", f"{rel}:{f['linea']}",
                    f"funcion legacy '{f['funcion']}' supera max_lineas_funcion ({f['lineas']} > {cfg['max_lineas_funcion']})",
                    severidad="advertencia",
                ))
            else:
                incidencias.append(_incidencia(
                    "ARQ-004", f"{rel}:{f['linea']}",
                    f"funcion '{f['funcion']}' supera max_lineas_funcion ({f['lineas']} > {cfg['max_lineas_funcion']})",
                ))
        elif f["lineas"] > cfg["aviso_lineas_funcion"]:
            incidencias.append(_incidencia(
                "ARQ-005", f"{rel}:{f['linea']}",
                f"funcion '{f['funcion']}' supera aviso_lineas_funcion ({f['lineas']} > {cfg['aviso_lineas_funcion']})",
                severidad="advertencia",
            ))


def auditar_arquitectura(repo: str = ".") -> dict:
    """Audita modularidad, duplicación, ciclos, cohesión, trinquete y tests."""
    root = Path(repo).resolve()
    if not root.is_dir():
        return build_result(
            tipo=TIPO,
            estado="error",
            resumen={"verificados": 0, "superados": 0, "fallidos": 1, "advertencias": 0},
            incidencias=[_incidencia("ARQ-000", str(repo), "repositorio no encontrado")],
            evidencia={"error": "repositorio no encontrado"},
        )

    cfg = cargar_config_arquitectura(root)
    existe_base, ruta_base, baseline_map = leer_baseline(root, cfg)
    modo = "legacy" if existe_base else "nuevo"
    todos, archivos_lineas, conteo = _recolectar_archivos(root, cfg)
    nuevos, modificados = cambios_git_detalle(root)

    incidencias: list[dict] = []
    archivos_fuera: list[dict] = []
    todas_funciones: list[dict] = []
    cohesion_hallazgos: list[dict] = []
    sugerencias: list[str] = []

    deltas = calcular_delta_baseline(conteo, baseline_map) if existe_base else []
    mapa_deltas = {d["archivo"]: d for d in deltas}

    for rel, lineas in sorted(archivos_lineas.items()):
        n = conteo[rel]
        funcs = extraer_funciones(rel, root / rel, lineas)
        todas_funciones.extend(funcs)
        base_entry = baseline_map.get(rel)
        delta_info = mapa_deltas.get(rel)
        _evaluar_tamano_archivo(
            rel, n, funcs, cfg, modo, base_entry, delta_info,
            incidencias, archivos_fuera, sugerencias,
        )
        _evaluar_funciones_archivo(rel, funcs, cfg, modo, base_entry, nuevos, incidencias)
        if cfg.get("cohesion_por_responsabilidad", True):
            for hall in evaluar_cohesion_entrypoint(rel, lineas, funcs, cfg):
                cohesion_hallazgos.append(hall)
                sev = "advertencia" if (modo == "legacy" and base_entry) else "error"
                incidencias.append(_incidencia("ARQ-008", rel, hall["motivo"], severidad=sev))

    duplicados = detectar_bloques_duplicados(archivos_lineas, cfg["max_duplicacion_bloque"])
    for dup in duplicados:
        refs = ", ".join(f"{o['archivo']}:{o['inicio']}" for o in dup["ocurrencias"])
        incidencias.append(_incidencia(
            "ARQ-006", dup["ocurrencias"][0]["archivo"],
            f"bloque duplicado de >= {dup['lineas']} lineas en {refs}; extraer a fuente unica",
        ))

    ciclos = detectar_ciclos_imports(archivos_lineas) if cfg.get("prohibir_imports_circulares", True) else []
    for ciclo in ciclos:
        incidencias.append(_incidencia(
            "ARQ-009", ciclo[0],
            f"import circular detectado: {' -> '.join(ciclo)}",
        ))

    boy_scout = (
        verificar_boy_scout(root, modificados, conteo, baseline_map, archivos_lineas, cfg)
        if modo == "legacy"
        else []
    )
    for item in boy_scout:
        incidencias.append(_incidencia("ARQ-010", item["archivo"], item["motivo"]))

    modulos_sin_test = detectar_modulos_sin_test(root, nuevos, todos, cfg)
    for item in modulos_sin_test:
        incidencias.append(_incidencia(
            "ARQ-007", item["archivo"],
            f"modulo nuevo sin test asociado; {item['sugerencia']}",
        ))

    funciones_fusionables = detectar_funciones_fusionables(archivos_lineas)
    for item in funciones_fusionables:
        incidencias.append(_incidencia(
            "ARQ-012",
            f"{item['archivo']}:{item['linea']}",
            item["sugerencia"],
            severidad="advertencia",
        ))

    fallidos = sum(1 for i in incidencias if i["severidad"] == "error")
    advertencias = sum(1 for i in incidencias if i["severidad"] == "advertencia")
    verificados = max(1, len(archivos_lineas))
    superados = max(0, verificados - fallidos)
    estado = "ok" if not incidencias else "incidencias"
    top_funciones = sorted(todas_funciones, key=lambda f: f["lineas"], reverse=True)[:10]

    return build_result(
        tipo=TIPO,
        estado=estado,
        resumen={
            "verificados": verificados,
            "superados": superados,
            "fallidos": fallidos,
            "advertencias": advertencias,
        },
        incidencias=incidencias,
        evidencia={
            "modo": modo,
            "umbrales": {
                "max_lineas_archivo": cfg["max_lineas_archivo"],
                "aviso_lineas_archivo": cfg["aviso_lineas_archivo"],
                "max_lineas_funcion": cfg["max_lineas_funcion"],
                "aviso_lineas_funcion": cfg["aviso_lineas_funcion"],
                "max_duplicacion_bloque": cfg["max_duplicacion_bloque"],
                "prohibir_imports_circulares": cfg["prohibir_imports_circulares"],
                "cohesion_por_responsabilidad": cfg["cohesion_por_responsabilidad"],
            },
            "baseline": {
                "encontrada": existe_base,
                "ruta": normalizar_rel(ruta_base.relative_to(root).as_posix()),
                "total_archivos": len(baseline_map),
            },
            "archivos_analizados": len(archivos_lineas),
            "archivos_fuera_limite": archivos_fuera,
            "delta_baseline": deltas,
            "funciones_mas_largas": top_funciones,
            "duplicacion_bloques": duplicados,
            "imports_circulares": ciclos,
            "cohesion_entrypoints": cohesion_hallazgos,
            "modulos_sin_test": modulos_sin_test,
            "funciones_fusionables": funciones_fusionables,
            "boy_scout_pendientes": boy_scout,
            "sugerencias": sugerencias[:10],
        },
    )


def generar_baseline(repo: str = ".") -> dict:
    """Genera o encoge la baseline de arquitectura. Nunca permite crecer deuda."""
    root = Path(repo).resolve()
    cfg = cargar_config_arquitectura(root)
    existe, ruta_base, baseline_map = leer_baseline(root, cfg)
    _, _, conteo = _recolectar_archivos(root, cfg)

    nuevos_archivos = {
        rel: {"lineas": n}
        for rel, n in sorted(conteo.items())
        if n > cfg["max_lineas_archivo"]
    }

    if existe:
        crecimientos = []
        for rel, info in sorted(baseline_map.items()):
            antes = int(info.get("lineas") or 0)
            ahora = conteo.get(rel, 0)
            if ahora > antes:
                crecimientos.append(f"{rel} ({antes} -> {ahora})")
        if crecimientos:
            return build_result(
                tipo=TIPO,
                estado="error",
                resumen={"verificados": 1, "superados": 0, "fallidos": 1, "advertencias": 0},
                incidencias=[_incidencia(
                    "ARQ-011", str(ruta_base.name),
                    f"la baseline solo puede encogerse; crecimiento detectado en: {', '.join(crecimientos)}",
                )],
                evidencia={"crecimientos": crecimientos},
            )
        # Solo conservar los que siguen por encima del umbral y no crecieron
        nuevos_archivos = {
            rel: {"lineas": min(conteo[rel], baseline_map[rel]["lineas"])}
            for rel in sorted(baseline_map)
            if rel in conteo and conteo[rel] > cfg["max_lineas_archivo"]
        }

    ruta_base.parent.mkdir(parents=True, exist_ok=True)
    payload = {"version": 1, "archivos": nuevos_archivos}
    ruta_base.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return build_result(
        tipo=TIPO,
        estado="ok",
        resumen={"verificados": 1, "superados": 1, "fallidos": 0, "advertencias": 0},
        incidencias=[],
        evidencia={
            "accion": "encogida" if existe else "creada",
            "ruta": normalizar_rel(ruta_base.relative_to(root).as_posix()),
            "total_archivos": len(nuevos_archivos),
        },
    )
