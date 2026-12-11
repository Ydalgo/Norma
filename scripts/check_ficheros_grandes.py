# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2
"""Control de tamaño de ficheros por niveles (UNIVERSALES/ficheros_grandes.md).

Un fichero grande no es automaticamente mala arquitectura: los umbrales
definen obligaciones distintas, no una particion automatica a cualquier
precio (fragmentar sin criterio tambien perjudica).

  <= revision (500)       sin restriccion especial
  >  revision             REVISAR cohesion y responsabilidades (advertencia)
  >  preferente (1000)    MODULARIZACION PREFERENTE: justificar si no se
                          divide (advertencia; umbral de revision
                          arquitectonica obligatoria, no de particion)
  >  obligatoria (1500)   MODULARIZACION OBLIGATORIA salvo excepcion
                          justificada (error: sale con codigo 1)
  >  incidencia (2000)    INCIDENCIA ARQUITECTONICA: corregir o excepcion
                          formal (error: sale con codigo 1)

Excepciones (categorias automaticas: codigo generado, textos legales,
migraciones, pruebas/fixtures y documentos normativos; mas las
declaradas en `.norma/config.json` -> ficheros_grandes.excepciones como
globs con motivo). Ademas, en Python se avisan (sin fallar) funciones
excesivamente extensas y complejidad ciclomática alta: contar lineas
no basta, un fichero de 300 lineas puede estar peor disenado que uno
de 1500. Los parametros historicos --advertencia/--error se conservan
como alias de revision/obligatoria.
"""

import argparse
import ast
import fnmatch
import json
import sys
from pathlib import Path

EXTENSIONES_TEXTO = {
    ".py", ".md", ".txt", ".toml", ".json", ".yml", ".yaml", ".sh", ".ps1",
    ".cmd", ".bat", ".cfg", ".ini", ".xml", ".js", ".ts", ".tsx", ".jsx",
    ".css", ".html", ".rs", ".go", ".java", ".c", ".h", ".cpp", ".hpp",
    ".sql", ".rb", ".php",
}
EXCLUIR_DIRS = {
    ".git", "__pycache__", "node_modules", "dist", "build", "target",
    ".venv", "venv", ".eggs",
}
_SEGMENTOS_EXENTOS = {
    "migrations": "migraciones historicas",
    "tests": "conjunto de pruebas",
    "test": "conjunto de pruebas",
    "fixtures": "fixtures/datos de prueba",
    "__fixtures__": "fixtures/datos de prueba",
}
_ZONAS_NORMATIVAS = {"UNIVERSALES", "VERIFICACION", "PROCEDIMIENTOS"}
_MARCAS_GENERADO = (
    "@generated", "auto-generated", "automatically generated",
    "do not edit", "generado autom", "codigo generado",
)
_DEFECTO = {
    "revision": 500, "preferente": 1000, "obligatoria": 1500, "incidencia": 2000,
}


def _config(raiz: Path) -> dict:
    ruta = raiz / ".norma" / "config.json"
    if not ruta.is_file():
        return {}
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    cfg = datos.get("ficheros_grandes") if isinstance(datos, dict) else None
    return cfg if isinstance(cfg, dict) else {}


def _umbral(cfg: dict, clave: str, alias: str) -> int:
    valor = cfg.get(clave, cfg.get(alias))
    if isinstance(valor, int) and not isinstance(valor, bool) and valor > 0:
        return valor
    return _DEFECTO[clave]


def _escoger(valor_cli, cfg_valor, defecto):
    return valor_cli if isinstance(valor_cli, int) and valor_cli > 0 else cfg_valor or defecto


def _excepciones_config(cfg: dict) -> list:
    entradas = cfg.get("excepciones")
    resultado = []
    if isinstance(entradas, list):
        for entrada in entradas:
            if isinstance(entrada, str) and entrada:
                resultado.append((entrada, "sin motivo registrado"))
            elif isinstance(entrada, dict) and isinstance(entrada.get("ruta"), str):
                motivo = entrada.get("motivo") or "sin motivo registrado"
                resultado.append((entrada["ruta"], str(motivo)))
    return resultado


def _categoria_exencion(rel_parts, nombre: str, cabeza: str, cfg_exc: list):
    bajo = cabeza.lower()
    if any(marca in bajo for marca in _MARCAS_GENERADO):
        return "codigo generado automaticamente"
    nombre_mayus = nombre.upper()
    if nombre_mayus.startswith(("LICENSE", "LICENCE", "COPYING", "NOTICE")):
        return "texto legal/catalogo estatico"
    partes = [p.lower() for p in rel_parts]
    for segmento, categoria in _SEGMENTOS_EXENTOS.items():
        if segmento in partes:
            return categoria
    if nombre.startswith("test_") or nombre.endswith(("_test.py", ".test.ts", ".test.js")):
        return "conjunto de pruebas"
    if nombre.lower().endswith(".md") and rel_parts and rel_parts[0] in _ZONAS_NORMATIVAS:
        return "documento normativo (integridad)"
    rel = "/".join(rel_parts)
    for patron, motivo in cfg_exc:
        if fnmatch.fnmatch(rel, patron):
            return f"configurada: {motivo}"
    return ""


def _complejidad(funcion) -> int:
    total = 1
    pila = list(funcion.body)
    while pila:
        nodo = pila.pop()
        if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)) and nodo is not funcion:
            continue  # las ramas internas cuentan para la funcion anidada
        if isinstance(nodo, ast.BoolOp):
            total += len(nodo.values) - 1
        elif isinstance(nodo, ast.comprehension):
            total += len(nodo.ifs)
        elif isinstance(nodo, (ast.If, ast.For, ast.AsyncFor, ast.While,
                               ast.ExceptHandler, ast.IfExp)):
            total += 1
        pila.extend(ast.iter_child_nodes(nodo))
    return total


def _metricas_python(ruta: Path, rel: str, funcion_max: int, complejidad_max: int):
    try:
        arbol = ast.parse(ruta.read_text(encoding="utf-8", errors="ignore"))
    except (OSError, SyntaxError, ValueError):
        return []
    avisos = []
    for nodo in ast.walk(arbol):
        if not isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        fin = getattr(nodo, "end_lineno", nodo.lineno)
        longitud = fin - nodo.lineno + 1
        if longitud > funcion_max:
            avisos.append(
                f"ADVERTENCIA FUNCION EXTENSA {rel}:{nodo.lineno} {nodo.name} "
                f"({longitud} lineas, maximo {funcion_max}): extraer subfunciones")
        complejidad = _complejidad(nodo)
        if complejidad > complejidad_max:
            avisos.append(
                f"ADVERTENCIA COMPLEJIDAD {rel}:{nodo.lineno} {nodo.name} "
                f"(~{complejidad}, maximo {complejidad_max}): simplificar ramas")
    return avisos


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raiz", default=".", help="Directorio a revisar")
    parser.add_argument("--revision", type=int, default=None)
    parser.add_argument("--preferente", type=int, default=None)
    parser.add_argument("--obligatoria", type=int, default=None)
    parser.add_argument("--incidencia", type=int, default=None)
    parser.add_argument("--advertencia", type=int, default=None,
                        help="alias historico de --revision")
    parser.add_argument("--error", type=int, default=None,
                        help="alias historico de --obligatoria")
    parser.add_argument("--funcion-max", type=int, default=150)
    parser.add_argument("--complejidad-max", type=int, default=15)
    args = parser.parse_args(argv)

    raiz = Path(args.raiz).resolve()
    cfg = _config(raiz)
    revision = _escoger(args.revision or args.advertencia,
                        _umbral(cfg, "revision", "advertencia"), _DEFECTO["revision"])
    preferente = _escoger(args.preferente,
                          _umbral(cfg, "preferente", "error"), _DEFECTO["preferente"])
    obligatoria = _escoger(args.obligatoria or args.error,
                           _umbral(cfg, "obligatoria", "error"), _DEFECTO["obligatoria"])
    incidencia = _escoger(args.incidencia,
                          _umbral(cfg, "incidencia", "error"), _DEFECTO["incidencia"])
    # Cadena monotona: cada nivel garantiza el anterior.
    preferente = max(preferente, revision)
    obligatoria = max(obligatoria, preferente)
    incidencia = max(incidencia, obligatoria)
    cfg_exc = _excepciones_config(cfg)

    hay_error = False
    for ruta in sorted(raiz.rglob("*")):
        if any(parte in EXCLUIR_DIRS for parte in ruta.parts):
            continue
        if not ruta.is_file() or ruta.suffix.lower() not in EXTENSIONES_TEXTO:
            continue
        try:
            lineas = ruta.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            continue
        total = len(lineas)
        rel_parts = ruta.relative_to(raiz).parts
        rel = "/".join(rel_parts)
        categoria = _categoria_exencion(
            rel_parts, ruta.name, "\n".join(lineas[:8]), cfg_exc)
        if categoria:
            if total > revision:
                print(f"EXENTO {rel} ({total} lineas; categoria: {categoria})")
            continue
        if total > incidencia:
            hay_error = True
            print(f"ERROR INCIDENCIA ARQUITECTONICA {rel} ({total} lineas, "
                  f"limite {incidencia}): corregir o excepcion formal")
        elif total > obligatoria:
            hay_error = True
            print(f"ERROR MODULARIZACION OBLIGATORIA {rel} ({total} lineas, "
                  f"limite {obligatoria}): dividir salvo excepcion justificada")
        elif total > preferente:
            print(f"ADVERTENCIA MODULARIZACION PREFERENTE {rel} ({total} lineas, "
                  f"limite {preferente}): justificar si no se divide")
        elif total > revision:
            print(f"ADVERTENCIA REVISAR {rel} ({total} lineas, revision desde "
                  f"{revision}): revisar cohesion y responsabilidades")
        if ruta.suffix.lower() == ".py":
            for aviso in _metricas_python(ruta, rel, args.funcion_max,
                                          args.complejidad_max):
                print(aviso)

    if hay_error:
        print("Hay ficheros sobre el umbral de modularizacion obligatoria; "
              "dividirlos o justificar la excepcion.")
        return 1
    print("Sin ficheros sobre el umbral de modularizacion obligatoria.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
