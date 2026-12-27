# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Orquestador principal de la auditoría de arquitectura modular."""

from __future__ import annotations

import json
from pathlib import Path

from ...core.output import build_result
from ...core.walker import listar_archivos, normalizar_rel
from .aceptadas import separar_aceptadas
from .calidad_estructural import evaluar_estructurales
from .config import (EXTENSIONES_CODIGO, cargar_config_arquitectura, debe_omitir_archivo, es_archivo_test, leer_baseline, leer_duplicados_baseline)
from .metricas import (
    detectar_bloques_duplicados,
    detectar_ciclos_imports,
    detectar_complejidad_alta,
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
    base_funcs = (base_entry or {}).get("funciones") or {}
    for f in funcs:
        if f["lineas"] > cfg["max_lineas_funcion"]:
            nombre_fn = f["funcion"]
            limite_base_fn = base_funcs.get(nombre_fn) if isinstance(base_funcs, dict) else None
            if modo == "legacy" and isinstance(limite_base_fn, int) and limite_base_fn > 0:
                if f["lineas"] <= limite_base_fn:
                    incidencias.append(_incidencia(
                        "ARQ-004", f"{rel}:{f['linea']}",
                        f"funcion legacy '{nombre_fn}' congelada en baseline ({f['lineas']} <= {limite_base_fn})",
                        severidad="advertencia",
                    ))
                else:
                    incidencias.append(_incidencia(
                        "ARQ-004", f"{rel}:{f['linea']}",
                        f"funcion legacy '{nombre_fn}' crecio sobre la baseline ({limite_base_fn} -> {f['lineas']})",
                    ))
            elif modo == "legacy" and base_entry is not None and not base_funcs and rel not in nuevos:
                incidencias.append(_incidencia(
                    "ARQ-004", f"{rel}:{f['linea']}",
                    f"funcion legacy '{nombre_fn}' supera max_lineas_funcion ({f['lineas']} > {cfg['max_lineas_funcion']})",
                    severidad="advertencia",
                ))
            else:
                incidencias.append(_incidencia(
                    "ARQ-004", f"{rel}:{f['linea']}",
                    f"funcion '{nombre_fn}' supera max_lineas_funcion ({f['lineas']} > {cfg['max_lineas_funcion']})",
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

    duplicados_base = leer_duplicados_baseline(ruta_base) if existe_base else set()
    duplicados = detectar_bloques_duplicados(archivos_lineas, cfg["max_duplicacion_bloque"])
    for dup in duplicados:
        refs = ", ".join(f"{o['archivo']}:{o['inicio']}" for o in dup["ocurrencias"])
        en_base_dup = modo == "legacy" and dup["hash"] in duplicados_base
        incidencias.append(_incidencia(
            "ARQ-006", dup["ocurrencias"][0]["archivo"],
            f"bloque duplicado de >= {dup['lineas']} lineas en {refs}; extraer a fuente unica",
            severidad="advertencia" if en_base_dup else "error",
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

    complejidad_alta = detectar_complejidad_alta(archivos_lineas)
    for item in complejidad_alta:
        incidencias.append(_incidencia(
            "ARQ-013",
            f"{item['archivo']}:{item['linea']}",
            (
                f"funcion '{item['funcion']}' supera complejidad ciclomatica "
                f"({item['complejidad']} > {item['limite']}); simplificar ramas"
            ),
            severidad="advertencia",
        ))

    incidencias.extend(evaluar_estructurales(archivos_lineas))
    incidencias, aceptadas = separar_aceptadas(incidencias, baseline_map, cfg)
    fallidos = sum(1 for i in incidencias if i["severidad"] == "error")
    advertencias = sum(1 for i in incidencias if i["severidad"] == "advertencia")
    verificados = max(1, len(archivos_lineas))
    superados, estado = max(0, verificados - fallidos), ("ok" if not incidencias else "incidencias")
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
            "complejidad_alta": complejidad_alta,
            "boy_scout_pendientes": boy_scout, "aceptadas_baseline": len(aceptadas), "sugerencias": sugerencias[:10],
        },
    )


def _funciones_largas_por_archivo(
    root: Path,
    archivos_lineas: dict[str, list[str]],
    max_fn: int,
) -> dict[str, dict[str, int]]:
    mapa: dict[str, dict[str, int]] = {}
    for rel, lineas in sorted(archivos_lineas.items()):
        funcs = extraer_funciones(rel, root / rel, lineas)
        largas = {f["funcion"]: int(f["lineas"]) for f in funcs if f["lineas"] > max_fn}
        if largas:
            mapa[rel] = largas
    return mapa


def generar_baseline(repo: str = ".") -> dict:
    """Genera o encoge la baseline de arquitectura (archivos y funciones). Nunca permite crecer deuda."""
    root = Path(repo).resolve()
    cfg = cargar_config_arquitectura(root)
    existe, ruta_base, baseline_map = leer_baseline(root, cfg)
    _, archivos_lineas, conteo = _recolectar_archivos(root, cfg)
    funcs_largas = _funciones_largas_por_archivo(root, archivos_lineas, cfg["max_lineas_funcion"])

    nuevos_archivos: dict[str, dict] = {}
    for rel, n in sorted(conteo.items()):
        fns = funcs_largas.get(rel, {})
        if n > cfg["max_lineas_archivo"] or fns:
            entrada: dict = {"lineas": n}
            if fns:
                entrada["funciones"] = fns
            nuevos_archivos[rel] = entrada

    if existe:
        crecimientos = []
        for rel, info in sorted(baseline_map.items()):
            antes = int(info.get("lineas") or 0)
            ahora = conteo.get(rel, 0)
            if antes > cfg["max_lineas_archivo"] and ahora > antes:
                crecimientos.append(f"{rel} ({antes} -> {ahora})")
            base_fns = info.get("funciones") or {}
            actual_fns = funcs_largas.get(rel, {})
            for fname, flin_antes in sorted(base_fns.items()):
                flin_ahora = actual_fns.get(fname, 0)
                if flin_ahora > int(flin_antes):
                    crecimientos.append(f"{rel}:{fname} ({flin_antes} -> {flin_ahora})")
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
        # Encoger archivos y funciones registradas; permitir completar funciones en migracion desde v1 solo-archivo
        encogidos: dict[str, dict] = {}
        hay_funciones_en_base = any(bool(info.get("funciones")) for info in baseline_map.values())
        for rel, n in sorted(conteo.items()):
            info = baseline_map.get(rel)
            actual_fns = funcs_largas.get(rel, {})
            if info is not None:
                lineas_lim = min(n, int(info.get("lineas") or n))
                base_fns = info.get("funciones") or {}
                if base_fns:
                    fns_lim = {
                        fn: min(actual_fns[fn], int(base_fns[fn]))
                        for fn in sorted(base_fns)
                        if fn in actual_fns and actual_fns[fn] > cfg["max_lineas_funcion"]
                    }
                elif not hay_funciones_en_base:
                    fns_lim = dict(actual_fns)
                else:
                    fns_lim = {}
                if lineas_lim > cfg["max_lineas_archivo"] or fns_lim:
                    item: dict = {"lineas": lineas_lim}
                    if fns_lim:
                        item["funciones"] = fns_lim
                    encogidos[rel] = item
            elif not hay_funciones_en_base and actual_fns:
                encogidos[rel] = {"lineas": n, "funciones": dict(actual_fns)}
        nuevos_archivos = encogidos

    duplicados_actuales = [
        d["hash"] for d in detectar_bloques_duplicados(archivos_lineas, cfg["max_duplicacion_bloque"])
    ]
    duplicados_base = leer_duplicados_baseline(ruta_base) if existe else set()
    if existe and duplicados_base:
        duplicados_final = sorted(set(duplicados_actuales) & duplicados_base)
    else:
        duplicados_final = sorted(set(duplicados_actuales))

    ruta_base.parent.mkdir(parents=True, exist_ok=True)
    payload = {"version": 1, "archivos": nuevos_archivos, "duplicados_hashes": duplicados_final}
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
