# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2
"""Benchmark A/B/C determinista de eficiencia de interacción (sin modelos).

Tres estrategias de lectura de instrucciones para una tarea, sobre el
propio repositorio, contando bytes como tokens estimados (/4). En los
tres brazos se cuentan también los ficheros de la tarea (hay que leerlos
trabaje como trabaje el agente):

- A (base, leer todo): AGENTS.md + INDICE.md + todas las normas de
  UNIVERSALES/ y PROCEDIMIENTOS/ + ficheros de la tarea.
- B (NORMA): AGENTS.md + salida de `contexto` + solo las
  `normas_relevantes` que emite para la tarea + ficheros de la tarea.
  El INDICE no se carga: `contexto` ya indica qué normas aplican (solo se
  consulta si el contexto no cubre la tarea). Los ADR se listan, no se leen.
- C (sin guía): un prompt libre breve + ficheros de la tarea. Es la
  alternativa real de quien no usa NORMA: cero lectura de normas.

El benchmark muestra dos cosas a la vez: el ahorro de B frente a A y el
**sobrecoste de B frente a C**. Ese sobrecoste es real y debe compensarse
con resultados (errores evitados, retrabajo, seguridad, trazabilidad),
que este benchmark offline no mide: para eso está el protocolo A/B con
modelo real sobre la memoria de runs (ver docs/IDEAS/NORMA_MEMORIA.md).
Sin llamadas a ningún modelo; reproducible offline.
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# (tarea, [(fichero, líneas sintéticas)], prompt libre del brazo C)
TAREAS = [
    ("css", [("src/estilos.css", 300)], "Cambia el CSS según lo pedido."),
    ("auth-python", [("src/auth_token.py", 400)], "Añade autenticación al módulo Python."),
    ("workflow", [(".github/workflows/ci.yml", 80)], "Ajusta el workflow de CI."),
    ("documentacion", [("docs/guia.md", 200)], "Actualiza la guía en docs/guia.md."),
]


def _tokens(n_bytes: int) -> int:
    return max(1, int(n_bytes / 4))


def _tamano(ruta: Path) -> int:
    try:
        return ruta.stat().st_size
    except OSError:
        return 0


def _repo_temporal(ficheros) -> Path:
    root = Path(tempfile.mkdtemp(prefix="norma-ab-"))
    for rel, n_lineas in ficheros:
        destino = root / rel
        destino.parent.mkdir(parents=True, exist_ok=True)
        contenido = "".join(f"linea {i} de ejemplo con contenido\n" for i in range(n_lineas))
        destino.write_text(contenido, encoding="utf-8")
    subprocess.run(
        ["git", "init", "-q"], cwd=str(root), capture_output=True, check=False
    )
    return root


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--raiz",
        default=str(Path(__file__).resolve().parents[1]),
        help="Raíz del repositorio NORMA (defecto: el del script)",
    )
    parser.add_argument("--salida", default=None, help="Escribir el informe JSON aquí")
    args = parser.parse_args(argv)

    raiz = Path(args.raiz).resolve()
    sys.path.insert(0, str(raiz / "NORMA"))
    try:
        from norma.contexto import generar_contexto
        from norma.core.output import emit
    except ImportError as exc:
        print(f"no se pudo importar norma desde {raiz}: {exc}", file=sys.stderr)
        return 2

    nucleo = [raiz / "AGENTS.md", raiz / "INDICE.md"]
    todas = sorted((raiz / "UNIVERSALES").glob("*.md")) + sorted(
        (raiz / "PROCEDIMIENTOS").glob("*.md")
    )
    bytes_naive = sum(_tamano(p) for p in nucleo + todas)
    bytes_agentes = _tamano(raiz / "AGENTS.md")

    tareas = []
    for nombre, ficheros, prompt_libre in TAREAS:
        root_t = _repo_temporal(ficheros)
        try:
            bytes_tarea = sum(_tamano(root_t / rel) for rel, _ in ficheros)
            salida = generar_contexto(str(root_t))
            evidencia = json.loads(salida["evidencia"])
            relevantes = evidencia.get("normas_relevantes", [])
            bytes_relevantes = sum(_tamano(raiz / rel) for rel in relevantes)
            bytes_contexto = len(emit(salida).encode("utf-8"))
            bytes_norma = bytes_agentes + bytes_relevantes + bytes_contexto + bytes_tarea
        finally:
            shutil.rmtree(root_t, ignore_errors=True)
        tokens_base = _tokens(bytes_naive + bytes_tarea)
        tokens_norma = _tokens(bytes_norma)
        tokens_libre = _tokens(len(prompt_libre.encode("utf-8")) + bytes_tarea)
        ahorro_pct = round(100 * (1 - tokens_norma / tokens_base), 1) if tokens_base else 0.0
        sobrecoste_pct = (
            round(100 * (tokens_norma - tokens_libre) / tokens_libre, 1) if tokens_libre else 0.0
        )
        tareas.append(
            {
                "tarea": nombre,
                "ficheros": [rel for rel, _ in ficheros],
                "normas_relevantes": relevantes,
                "tokens_base": tokens_base,
                "tokens_norma": tokens_norma,
                "tokens_libre": tokens_libre,
                "ahorro_vs_base_pct": ahorro_pct,
                "sobrecoste_vs_libre_pct": sobrecoste_pct,
                "desglose_norma": {
                    "agentes": _tokens(bytes_agentes),
                    "relevantes": _tokens(bytes_relevantes),
                    "contexto": _tokens(bytes_contexto),
                    "tarea": _tokens(bytes_tarea),
                },
            }
        )

    def _media(clave):
        return round(sum(t[clave] for t in tareas) / len(tareas), 1) if tareas else 0.0

    informe = {
        "metodologia": (
            "tokens = bytes/4 (estimación). A: AGENTS+INDICE+todas las normas "
            "UNIVERSALES/PROCEDIMIENTOS+ficheros de la tarea. B (NORMA): "
            "AGENTS+salida de contexto (sin INDICE; contexto indica las normas) "
            "+normas_relevantes+ficheros de la tarea. C (sin guía): prompt "
            "libre+ficheros de la tarea. Solo lectura; sin ejecución de la "
            "tarea ni llamadas a modelos. El sobrecoste de B frente a C debe "
            "compensarse con resultados (errores, retrabajo, seguridad) que "
            "este benchmark no mide."
        ),
        "raiz": str(raiz),
        "tareas": tareas,
        "resumen": {
            "ahorro_medio_pct": _media("ahorro_vs_base_pct"),
            "sobrecoste_medio_vs_libre_pct": _media("sobrecoste_vs_libre_pct"),
        },
    }
    texto = json.dumps(informe, ensure_ascii=False, indent=2)
    if args.salida:
        Path(args.salida).write_text(texto + "\n", encoding="utf-8")
    print(texto)
    return 0


if __name__ == "__main__":
    sys.exit(main())
