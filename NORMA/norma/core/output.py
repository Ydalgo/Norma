# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Contrato de salida determinista v1 para DevTools."""

import json
import re

from ..dependencias import SCHEMA, SCHEMA_VERSION

ESTADOS = ("ok", "incidencias", "error")
DETALLES_VALIDOS = ("minimo", "resumen", "completo")

TIPOS_CANONICOS = frozenset(
    {
        "cambios",
        "contexto",
        "verificacion",
        "documentacion",
        "seguridad",
        "codigo",
        "arquitectura",
        "diagnostico",
        "pruebas",
        "generacion",
        "estado",
        "preparacion",
        "comparacion",
        "personalizacion",
        "renombrado",
        "tokens",
        "beneficios",
        "job",
        "licencia",
        "estructura",
        "adopcion",
        "roadmap_sync",
        "normativa",
        "error",
        "version",
        "doctor",
        "actualizacion",
        "configuracion",
        "desinstalacion",
        "integracion",
        "preferencias",
        "puerto",
        "sello",
        "preflight",
    }
)

_CAMPOS_RESUMEN = {"verificados", "superados", "fallidos", "advertencias"}


def _normalizar_evidencia(evidencia):
    """Evita doble serializacion: un string JSON de objeto/lista pasa a dato real."""
    if isinstance(evidencia, str):
        try:
            decodificada = json.loads(evidencia)
        except (json.JSONDecodeError, TypeError):
            return evidencia
        if isinstance(decodificada, (dict, list)):
            return decodificada
    return evidencia


def _resultado_ok(estado: str, resumen: dict) -> bool:
    return estado != "error" and int(resumen.get("fallidos", 0) or 0) == 0


def build_result(tipo, estado, resumen, incidencias, evidencia):
    if tipo not in TIPOS_CANONICOS:
        raise ValueError(f"tipo no canonico: {tipo!r}")
    if estado not in ESTADOS:
        raise ValueError(f"estado no valido: {estado!r}")
    if not isinstance(resumen, dict) or set(resumen) != _CAMPOS_RESUMEN:
        raise ValueError(f"resumen debe tener exactamente {sorted(_CAMPOS_RESUMEN)}")
    return {
        "schema": SCHEMA,
        "ok": _resultado_ok(estado, resumen),
        "version": SCHEMA_VERSION,
        "tipo": tipo,
        "estado": estado,
        "resumen": resumen,
        "incidencias": incidencias,
        "evidencia": _normalizar_evidencia(evidencia),
    }


def emit(result, *, compact: bool = False, pretty: bool = False):
    """Serializa el resultado al JSON canonico de salida.

    Por defecto mantiene la representacion compacta de una linea con separadores
    estandar. `compact=True` elimina espacios; `pretty=True` indenta para humanos.
    """
    if pretty:
        return json.dumps(result, ensure_ascii=False, indent=2)
    if compact:
        return json.dumps(result, ensure_ascii=False, separators=(",", ":"))
    return json.dumps(result, ensure_ascii=False)


_RE_LINEA = re.compile(r"\blinea\s+(\d+)\b", re.IGNORECASE)


def _agrupar_referencia(ejemplos_mapa: dict, referencia: str, detalle_raw: str) -> None:
    """Agrupa referencias únicas y acumula sus números de línea cuando existen."""
    ref = str(referencia or "")
    if not ref:
        return
    m = _RE_LINEA.search(detalle_raw)
    linea = m.group(1) if m else None
    if ref not in ejemplos_mapa:
        ejemplos_mapa[ref] = []
    if linea and linea not in ejemplos_mapa[ref]:
        ejemplos_mapa[ref].append(linea)


def _formatear_ejemplos(ejemplos_mapa: dict, max_ejemplos: int = 5) -> list:
    """Devuelve referencias únicas con líneas agrupadas (p. ej. archivo.py:10,20)."""
    salida = []
    for ref in list(ejemplos_mapa)[:max_ejemplos]:
        lineas = ejemplos_mapa[ref]
        if lineas:
            salida.append(f"{ref}:{','.join(lineas[:8])}")
        else:
            salida.append(ref)
    return salida


def _resumir_lista(valores: list, max_items: int, *, ultimas: int = 0) -> dict:
    """Resume una lista larga preservando su total y una muestra representativa."""
    resumen = {"total": len(valores)}
    if ultimas > 0:
        resumen["ultimas"] = list(valores[-ultimas:])
    else:
        resumen["muestra"] = list(valores[:max_items])
    return resumen


def compactar_evidencia_vibecoding(resultado: dict) -> dict:
    """Reduce listas voluminosas de evidencia para el modo vibecoding.

    No altera `tipo`, `estado`, `resumen` ni `ok`. Solo compacta campos
    repetitivos en `contexto` y `verificacion` para ahorrar tokens.
    """
    ev = _normalizar_evidencia(resultado.get("evidencia"))
    if not isinstance(ev, dict):
        return resultado
    tipo = resultado.get("tipo")
    nuevo_ev = dict(ev)
    cambio = False

    if tipo == "contexto":
        decisiones = nuevo_ev.get("decisiones")
        if isinstance(decisiones, list) and len(decisiones) > 8:
            readme = [d for d in decisiones if str(d).endswith("/README.md") or d == "README.md"]
            adrs = [d for d in decisiones if d not in readme]
            resumen_dec = _resumir_lista(adrs, 0, ultimas=3)
            resumen_dec["total"] = len(decisiones)
            if readme:
                resumen_dec["indice"] = readme[0]
            nuevo_ev["decisiones"] = resumen_dec
            cambio = True

        estructura = nuevo_ev.get("estructura")
        if isinstance(estructura, list) and len(estructura) > 20:
            nuevo_ev["estructura"] = _resumir_lista(estructura, 15)
            cambio = True

        git_info = nuevo_ev.get("git")
        if isinstance(git_info, dict) and isinstance(git_info.get("archivos"), list):
            archivos = git_info["archivos"]
            if len(archivos) > 10:
                nuevo_git = dict(git_info)
                nuevo_git["archivos"] = _resumir_lista(archivos, 10)
                nuevo_ev["git"] = nuevo_git
                cambio = True

    elif tipo == "verificacion":
        cambios = nuevo_ev.get("cambios")
        if isinstance(cambios, dict):
            nuevo_cambios = dict(cambios)
            mod_local = False
            for clave in ("modificados", "anadidos", "eliminados"):
                lista = nuevo_cambios.get(clave)
                if isinstance(lista, list) and len(lista) > 8:
                    nuevo_cambios[clave] = _resumir_lista(lista, 8)
                    mod_local = True
            if mod_local:
                nuevo_ev["cambios"] = nuevo_cambios
                cambio = True

    if not cambio:
        return resultado
    nuevo = dict(resultado)
    nuevo["evidencia"] = nuevo_ev
    return nuevo


def compactar(
    resultado: dict,
    limite: int = 20,
    *,
    deduplicar_ejemplos: bool = False,
    omitir_incidencias_en_resumen: bool = False,
    compactar_evidencia: bool = False,
) -> dict:
    """Resume las incidencias para el modo vibecoding (ahorro de tokens).

    Si hay más de `limite` incidencias, conserva las primeras (o ninguna si
    `omitir_incidencias_en_resumen=True`) y añade a la evidencia un resumen
    por grupos (detalle normalizado, severidad, cantidad y referencias de
    ejemplo). No altera tipo, estado ni resumen: los códigos de salida no
    cambian.
    """
    if compactar_evidencia:
        resultado = compactar_evidencia_vibecoding(resultado)

    incidencias = resultado.get("incidencias") or []
    if len(incidencias) <= limite:
        return resultado

    grupos: dict = {}
    orden: list = []
    for inc in incidencias:
        detalle_raw = str(inc.get("detalle", ""))
        detalle = re.sub(r"\d+", "#", detalle_raw)[:80]
        clave = (inc.get("tipo", ""), inc.get("severidad", ""), detalle)
        if clave not in grupos:
            grupos[clave] = {
                "detalle": detalle,
                "severidad": inc.get("severidad", ""),
                "cantidad": 0,
                "ejemplos": [],
                "_mapa": {},
            }
            orden.append(clave)
        grupo = grupos[clave]
        grupo["cantidad"] += 1
        ref = str(inc.get("referencia", ""))
        if deduplicar_ejemplos:
            _agrupar_referencia(grupo["_mapa"], ref, detalle_raw)
        elif len(grupo["ejemplos"]) < 3:
            grupo["ejemplos"].append(ref)

    salida_grupos = []
    for clave in orden:
        grupo = grupos[clave]
        mapa = grupo.pop("_mapa")
        if deduplicar_ejemplos:
            grupo["ejemplos"] = _formatear_ejemplos(mapa, max_ejemplos=5)
            grupo["archivos_unicos"] = len(mapa)
        salida_grupos.append(grupo)

    previa = _normalizar_evidencia(resultado.get("evidencia"))
    ev_resumen = {
        "total_incidencias": len(incidencias),
        "mostradas": 0 if omitir_incidencias_en_resumen else limite,
        "grupos": salida_grupos,
    }

    nueva_evidencia = {"resumen_compacto": ev_resumen}
    if not (omitir_incidencias_en_resumen and isinstance(previa, str)):
        nueva_evidencia["evidencia_original"] = previa

    nuevo = dict(resultado)
    nuevo["incidencias"] = [] if omitir_incidencias_en_resumen else list(incidencias[:limite])
    nuevo["evidencia"] = nueva_evidencia
    return nuevo


def aplicar_detalle(resultado: dict, detalle: str = "completo") -> dict:
    """Recorta el *contenido* de un sobre norma/v1 segun nivel de detalle.

    No altera la persistencia (`.norma/runs.jsonl`), solo la salida emitida.
    """
    if detalle not in DETALLES_VALIDOS:
        raise ValueError(f"detalle no valido: {detalle!r}")
    if detalle == "completo":
        return resultado
    if detalle == "minimo":
        ev_orig = resultado.get("evidencia")
        ev_min = {"run_id": ev_orig["run_id"]} if isinstance(ev_orig, dict) and "run_id" in ev_orig else {}
        return {
            "schema": resultado.get("schema", SCHEMA),
            "ok": resultado.get("ok"),
            "version": resultado.get("version", SCHEMA_VERSION),
            "tipo": resultado.get("tipo"),
            "estado": resultado.get("estado"),
            "resumen": resultado.get("resumen"),
            "incidencias": resultado.get("incidencias") or [],
            "evidencia": ev_min,
        }
    # resumen: conserva escalares y descarta listas largas si no hay fallos
    ev_orig = resultado.get("evidencia")
    fallidos = int((resultado.get("resumen") or {}).get("fallidos", 0) or 0)
    if isinstance(ev_orig, dict):
        ev_res = {}
        for k, v in ev_orig.items():
            if isinstance(v, list) and fallidos == 0 and len(v) > 5:
                ev_res[f"{k}_total"] = len(v)
            else:
                ev_res[k] = v
    else:
        ev_res = ev_orig
    nuevo = dict(resultado)
    nuevo["evidencia"] = ev_res
    return nuevo
