# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2
"""Registra una ejecucion del experimento A/B real en `.norma/runs.jsonl`.

Lo usa el harness externo que ejecuta agentes (p. ej. GuarIdA): tras cada
repeticion escribe una linea con la variante (sin-norma/B1/B2/B3), el orden
de ejecucion, la evaluacion funcional y la normativa (independientes de la
estrategia), los requisitos superados/aplicables y el coste real medido
(tokens del modelo por tipo, llamadas, lecturas, correcciones, duracion).
Asi la publicacion del coste total no depende de transcribir a mano.

Criterio de estado (explicito): el `estado` de la linea es el funcional
(`estado_criterio` = "funcional"); la evaluacion normativa viaja aparte
(`exito_normativo`: true/false/"no_realizada") y en el resumen como
requisitos superados/aplicables. Un resultado puede ser funcionalmente
correcto y normativamente insuficiente, y ambas dimensiones se conservan.
Trazabilidad: modelo, id de ejecucion del agente, version de NORMA, hash
de commit del repo y configuracion experimental quedan en cada linea.
"""

import argparse
import json
import subprocess
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "NORMA"))

from norma.core.output import build_result
from norma.core.runs import registrar_run


def _version_norma(raiz_script: Path) -> str:
    init = raiz_script / "NORMA" / "norma" / "__init__.py"
    try:
        for linea in init.read_text(encoding="utf-8").splitlines():
            if linea.startswith("__version__"):
                return linea.split("=", 1)[1].strip().strip("\"'")
    except OSError:
        pass
    return "desconocida"


def _commit_hash(raiz: Path):
    try:
        proc = subprocess.run(
            ["git", "-C", str(raiz), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.strip() or None


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raiz", default=".", help="Repo del experimento")
    parser.add_argument(
        "--variante", required=True, choices=["sin-norma", "B1", "B2", "B3"]
    )
    parser.add_argument("--tarea", required=True)
    parser.add_argument("--repeticion", type=int, default=1)
    parser.add_argument("--orden", type=int, default=0, help="Posición aleatorizada")
    parser.add_argument("--exito-funcional", choices=["true", "false"], required=True)
    parser.add_argument(
        "--exito-normativo", choices=["true", "false", "no-realizada"], default=None
    )
    parser.add_argument("--requisitos-superados", type=int, default=0)
    parser.add_argument("--requisitos-aplicables", type=int, default=0)
    parser.add_argument("--tokens-entrada-modelo", type=int, default=None)
    parser.add_argument("--tokens-salida-modelo", type=int, default=None)
    parser.add_argument("--tokens-cache", type=int, default=None)
    parser.add_argument("--llamadas", type=int, default=None)
    parser.add_argument("--lecturas", type=int, default=None)
    parser.add_argument("--correcciones", type=int, default=None)
    parser.add_argument("--incidencias-criticas", type=int, default=None)
    parser.add_argument("--intervenciones-humanas", type=int, default=None)
    parser.add_argument("--duracion-ms", type=int, default=None)
    parser.add_argument("--coste", type=float, default=None)
    parser.add_argument("--modelo", default=None, help="Modelo/agente ejecutor")
    parser.add_argument("--id-ejecucion", default=None, help="Id del agente/run externo")
    parser.add_argument("--temperatura", type=float, default=None)
    parser.add_argument("--config-experimento", default=None)
    args = parser.parse_args(argv)

    errores = []
    if args.repeticion < 1:
        errores.append("--repeticion debe ser >= 1")
    if args.orden < 0:
        errores.append("--orden debe ser >= 0")
    if args.requisitos_superados < 0 or args.requisitos_aplicables < 0:
        errores.append("los requisitos no pueden ser negativos")
    if args.requisitos_superados > args.requisitos_aplicables:
        errores.append("--requisitos-superados no puede superar a --requisitos-aplicables")
    numericos = {
        "tokens_entrada_modelo": args.tokens_entrada_modelo,
        "tokens_salida_modelo": args.tokens_salida_modelo,
        "tokens_cache": args.tokens_cache,
        "llamadas": args.llamadas,
        "lecturas": args.lecturas,
        "correcciones": args.correcciones,
        "incidencias_criticas": args.incidencias_criticas,
        "intervenciones_humanas": args.intervenciones_humanas,
        "duracion_ms": args.duracion_ms,
        "coste": args.coste,
    }
    for nombre, valor in numericos.items():
        if valor is not None and valor < 0:
            errores.append(f"--{nombre.replace('_', '-')} no puede ser negativo")
    if args.temperatura is not None and not (0 <= args.temperatura <= 2):
        errores.append("--temperatura debe estar entre 0 y 2")
    if errores:
        parser.error("; ".join(errores))

    funcional = args.exito_funcional == "true"
    aplicables = args.requisitos_aplicables
    superados = args.requisitos_superados
    resultado = build_result(
        tipo="pruebas",
        estado="ok" if funcional else "incidencias",
        resumen={
            "verificados": aplicables,
            "superados": superados,
            "fallidos": aplicables - superados,
            "advertencias": 0,
        },
        incidencias=[],
        evidencia=f"experimento:{args.tarea}:{args.variante}:rep{args.repeticion}",
    )

    extra = {
        "modo_ejecucion": "sin-norma" if args.variante == "sin-norma" else "norma",
        "variante": args.variante,
        "tarea": args.tarea,
        "repeticion": args.repeticion,
        "orden": args.orden,
        "estado_criterio": "funcional",
        "exito": funcional,
        "exito_funcional": funcional,
        "requisitos_superados": superados,
        "requisitos_aplicables": aplicables,
        "modelo": args.modelo or "desconocido",
        "id_ejecucion": args.id_ejecucion or uuid.uuid4().hex,
        "version_norma": _version_norma(Path(__file__).resolve().parents[1]),
        "commit_hash": _commit_hash(Path(args.raiz)),
    }
    if args.exito_normativo is not None:
        extra["exito_normativo"] = (
            True if args.exito_normativo == "true"
            else False if args.exito_normativo == "false"
            else "no_realizada"
        )
    if args.temperatura is not None:
        extra["temperatura"] = args.temperatura
    if args.config_experimento is not None:
        extra["config_experimento"] = args.config_experimento
    for clave, valor in numericos.items():
        if valor is not None:
            extra[clave] = valor

    registrar_run(args.raiz, resultado, extra=extra)
    print(
        json.dumps(
            {"tipo": "pruebas", "estado": resultado["estado"], "resumen": resultado["resumen"], **extra},
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
