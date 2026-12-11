# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2
"""Registra una ejecucion del experimento A/B real en `.norma/runs.jsonl`.

Lo usa el harness externo que ejecuta agentes (p. ej. GuarIdA): tras cada
repeticion escribe una linea con la variante (sin-norma/B1/B2/B3), el orden
de ejecucion, la evaluacion funcional y la normativa (independientes de la
estrategia), los requisitos superados/aplicables y el coste real medido
(tokens del modelo por tipo, llamadas, lecturas, correcciones, duracion).
Asi la publicacion del coste total no depende de transcribir a mano.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "NORMA"))

from norma.core.output import build_result
from norma.core.runs import registrar_run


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
    parser.add_argument("--exito-normativo", choices=["true", "false"], default=None)
    parser.add_argument("--requisitos-superados", type=int, default=0)
    parser.add_argument("--requisitos-aplicables", type=int, default=0)
    parser.add_argument("--tokens-entrada-modelo", type=int, default=None)
    parser.add_argument("--tokens-salida-modelo", type=int, default=None)
    parser.add_argument("--tokens-cache", type=int, default=None)
    parser.add_argument("--llamadas", type=int, default=None)
    parser.add_argument("--lecturas", type=int, default=None)
    parser.add_argument("--correcciones", type=int, default=None)
    parser.add_argument("--duracion-ms", type=int, default=None)
    parser.add_argument("--coste", type=float, default=None)
    args = parser.parse_args(argv)

    funcional = args.exito_funcional == "true"
    aplicables = max(args.requisitos_aplicables, 0)
    superados = min(max(args.requisitos_superados, 0), aplicables) if aplicables else 0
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
        "exito": funcional,
        "exito_funcional": funcional,
        "requisitos_superados": superados,
        "requisitos_aplicables": aplicables,
    }
    if args.exito_normativo is not None:
        extra["exito_normativo"] = args.exito_normativo == "true"
    for clave, valor in {
        "tokens_entrada_modelo": args.tokens_entrada_modelo,
        "tokens_salida_modelo": args.tokens_salida_modelo,
        "tokens_cache": args.tokens_cache,
        "llamadas": args.llamadas,
        "lecturas": args.lecturas,
        "correcciones": args.correcciones,
        "duracion_ms": args.duracion_ms,
        "coste": args.coste,
    }.items():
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
