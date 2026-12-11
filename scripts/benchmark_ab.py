# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2
"""Benchmark A/B determinista de eficiencia de interacción (sin modelos).

Compara dos estrategias de lectura de instrucciones para una tarea dada,
sobre el propio repositorio, contando bytes como tokens estimados (/4):

- A (base): leer AGENTS.md + INDICE.md + todas las normas de UNIVERSALES/
  y PROCEDIMIENTOS/ — lo que costaría «estudiar toda la normativa».
- B (NORMA): AGENTS.md + INDICE.md + solo las `normas_relevantes` que
  emite `contexto` para los ficheros tocados por la tarea + la salida de
  `contexto` (los ADR se listan, no se leen: reutilizar lo decidido).

Alcance declarado: solo coste de lectura de instrucciones/contexto. No
mide la ejecución de la tarea ni llamadas a modelos. Es reproducible
offline y no llama a ningún modelo. Para un A/B con modelo real, el
formato de memoria de runs (`.norma/runs.jsonl`) es el registro común.
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TAREAS = [
    ("css", ["src/estilos.css"]),
    ("auth-python", ["src/auth_token.py"]),
    ("workflow", [".github/workflows/ci.yml"]),
    ("documentacion", ["docs/guia.md"]),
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
    for rel in ficheros:
        destino = root / rel
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text("contenido de ejemplo\n", encoding="utf-8")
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
    bytes_nucleo = sum(_tamano(p) for p in nucleo)

    tareas = []
    for nombre, ficheros in TAREAS:
        root_t = _repo_temporal(ficheros)
        try:
            salida = generar_contexto(str(root_t))
            evidencia = json.loads(salida["evidencia"])
            relevantes = evidencia.get("normas_relevantes", [])
            bytes_norma = (
                bytes_nucleo
                + sum(_tamano(raiz / rel) for rel in relevantes)
                + len(emit(salida).encode("utf-8"))
            )
        finally:
            shutil.rmtree(root_t, ignore_errors=True)
        tokens_base = _tokens(bytes_naive)
        tokens_norma = _tokens(bytes_norma)
        ahorro_pct = round(100 * (1 - tokens_norma / tokens_base), 1) if tokens_base else 0.0
        tareas.append(
            {
                "tarea": nombre,
                "ficheros": ficheros,
                "normas_relevantes": relevantes,
                "tokens_base": tokens_base,
                "tokens_norma": tokens_norma,
                "ahorro_pct": ahorro_pct,
            }
        )

    medio = round(sum(t["ahorro_pct"] for t in tareas) / len(tareas), 1) if tareas else 0.0
    informe = {
        "metodologia": (
            "tokens = bytes/4 (estimación). Base: leer AGENTS+INDICE+todas las "
            "normas UNIVERSALES/PROCEDIMIENTOS. NORMA: AGENTS+INDICE+"
            "normas_relevantes de contexto+salida de contexto. Solo lectura "
            "de instrucciones; sin ejecución de la tarea ni llamadas a modelos."
        ),
        "raiz": str(raiz),
        "tareas": tareas,
        "resumen": {"ahorro_medio_pct": medio},
    }
    texto = json.dumps(informe, ensure_ascii=False, indent=2)
    if args.salida:
        Path(args.salida).write_text(texto + "\n", encoding="utf-8")
    print(texto)
    return 0


if __name__ == "__main__":
    sys.exit(main())
