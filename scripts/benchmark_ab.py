# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: AGPL-3.0-or-later OR EUPL-1.2
"""Benchmark A/B/C determinista de eficiencia de interacción (sin modelos).

Estrategias de lectura para una tarea, sobre el propio repositorio,
contando bytes como tokens estimados (/4). En todas se cuentan los
ficheros de la tarea (hay que leerlos trabaje como trabaje el agente):

- A (base, leer todo): AGENTS.md + INDICE.md + todas las normas de
  UNIVERSALES/ y PROCEDIMIENTOS/.
- B (NORMA): AGENTS.md + salida de `contexto` + solo las
  `normas_relevantes` + verificación (salidas compactadas de `verificar`
  y `auditar seguridad`). El INDICE no se carga: `contexto` ya indica qué
  normas aplican. Los ADR se listan, no se leen.
- C (sin guía): un prompt libre breve. Es la alternativa real de quien
  no usa NORMA: cero lectura de normas.

Y dentro de B, tres variantes para localizar dónde está el sobrecoste:

- B1 (solo esencial): AGENTS + contexto, sin cargar documentación.
- B2 (selectivo): B1 + normas relevantes de la tarea.
- B3 (sistema completo): B2 + salidas de verificar/auditar.

El benchmark muestra el ahorro de B frente a A, el sobrecoste de B
frente a C, y el reparto por fuente (instrucciones, descubrimiento,
documentación, verificación). No mide la ejecución de la tarea ni
llamadas a modelos: el sobrecoste frente a C debe compensarse con
resultados (errores evitados, retrabajo, seguridad), medibles en un
A/B con modelo real sobre la memoria de runs. Sin llamadas a ningún
modelo; reproducible offline.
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
        from norma.analyzers.security import auditar_seguridad
        from norma.contexto import generar_contexto
        from norma.core.output import compactar, emit
        from norma.verificar import verificar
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
            evidencia = salida["evidencia"]
            if isinstance(evidencia, str):
                evidencia = json.loads(evidencia)
            relevantes = evidencia.get("normas_relevantes", [])
            bytes_relevantes = sum(_tamano(raiz / rel) for rel in relevantes)
            bytes_contexto = len(emit(salida).encode("utf-8"))
            bytes_ver = len(
                emit(compactar(verificar(str(root_t)))).encode("utf-8")
            ) + len(emit(compactar(auditar_seguridad(str(root_t)))).encode("utf-8"))
        finally:
            shutil.rmtree(root_t, ignore_errors=True)
        bytes_b1 = bytes_agentes + bytes_contexto + bytes_tarea
        bytes_b2 = bytes_b1 + bytes_relevantes
        bytes_b3 = bytes_b2 + bytes_ver
        tokens_base = _tokens(bytes_naive + bytes_tarea)
        tokens_b1 = _tokens(bytes_b1)
        tokens_b2 = _tokens(bytes_b2)
        tokens_b3 = _tokens(bytes_b3)
        tokens_libre = _tokens(len(prompt_libre.encode("utf-8")) + bytes_tarea)

        def _pct(base, valor):
            return round(100 * (1 - valor / base), 1) if base else 0.0

        def _sobre(libre, valor):
            return round(100 * (valor - libre) / libre, 1) if libre else 0.0

        tareas.append(
            {
                "tarea": nombre,
                "ficheros": [rel for rel, _ in ficheros],
                "normas_relevantes": relevantes,
                "tokens_base": tokens_base,
                "tokens_b1": tokens_b1,
                "tokens_b2": tokens_b2,
                "tokens_b3": tokens_b3,
                "tokens_norma": tokens_b2,
                "tokens_libre": tokens_libre,
                "ahorro_vs_base_pct": _pct(tokens_base, tokens_b2),
                "sobrecoste_vs_libre_pct": _sobre(tokens_libre, tokens_b2),
                "sobrecoste_b1_vs_libre_pct": _sobre(tokens_libre, tokens_b1),
                "sobrecoste_b3_vs_libre_pct": _sobre(tokens_libre, tokens_b3),
                "desglose_norma": {
                    "agentes": _tokens(bytes_agentes),
                    "relevantes": _tokens(bytes_relevantes),
                    "contexto": _tokens(bytes_contexto),
                    "verificacion": _tokens(bytes_ver),
                    "tarea": _tokens(bytes_tarea),
                },
            }
        )

    def _media(clave):
        return round(sum(t[clave] for t in tareas) / len(tareas), 1) if tareas else 0.0

    informe = {
        "metodologia": (
            "tokens = bytes/4 (estimación). A: AGENTS+INDICE+normas "
            "UNIVERSALES/PROCEDIMIENTOS+ficheros de la tarea. B1: AGENTS+"
            "contexto+tarea. B2: B1+normas_relevantes. B3: B2+salidas "
            "compactadas de verificar/auditar seguridad. C (sin guía): "
            "prompt libre+tarea. Solo lectura; sin ejecución de la tarea "
            "ni llamadas a modelos. El sobrecoste frente a C debe "
            "compensarse con resultados que este benchmark no mide."
        ),
        "raiz": str(raiz),
        "tareas": tareas,
        "resumen": {
            "ahorro_medio_pct": _media("ahorro_vs_base_pct"),
            "sobrecoste_medio_vs_libre_pct": _media("sobrecoste_vs_libre_pct"),
            "sobrecoste_b1_medio_pct": _media("sobrecoste_b1_vs_libre_pct"),
            "sobrecoste_b3_medio_pct": _media("sobrecoste_b3_vs_libre_pct"),
        },
    }
    texto = json.dumps(informe, ensure_ascii=False, indent=2)
    if args.salida:
        Path(args.salida).write_text(texto + "\n", encoding="utf-8")
    print(texto)
    return 0


if __name__ == "__main__":
    sys.exit(main())
