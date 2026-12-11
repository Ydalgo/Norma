# Benchmark A/B de eficiencia de interacción

## Qué se mide (y qué no)

Coste de **lectura de instrucciones** para una tarea, comparado entre dos
estrategias, con el mismo conteo que declara `norma tokens`
(tokens estimados = bytes/4):

- **A (base):** leer `AGENTS.md` + `INDICE.md` + todas las normas de
  `UNIVERSALES/` y `PROCEDIMIENTOS/`.
- **B (NORMA):** `AGENTS.md` + `INDICE.md` + solo las `normas_relevantes`
  que emite `contexto` para los ficheros tocados + la salida de `contexto`
  (los ADR se listan, no se leen: se reutiliza lo ya decidido).

**No mide** la ejecución de la tarea ni llamadas a modelos. Es un
benchmark determinista y reproducible offline (`scripts/benchmark_ab.py`),
sin llamadas a ningún modelo: lo decidible lo ejecuta el código.

## Resultados (2026-12-11, sobre este repositorio)

Script: `python scripts/benchmark_ab.py --salida benchmark_ab.json`

| Tarea | Fichero tocado | Normas relevantes | Tokens base (A) | Tokens NORMA (B) | Ahorro |
|---|---|---|---|---|---|
| css | `src/estilos.css` | desarrollo_seguro | 13432 | 2081 | 84,5 % |
| auth-python | `src/auth_token.py` | codigo, criptografia, identidad_y_acceso, pruebas, seguridad | 13432 | 6049 | 55,0 % |
| workflow | `.github/workflows/ci.yml` | cadena_suministro, repositorio | 13432 | 2465 | 81,6 % |
| documentacion | `docs/guia.md` | documentacion | 13432 | 1722 | 87,2 % |
| **Media** | | | | | **77,1 %** |

Interpretación honesta: es el ahorro sobre la lectura de instrucciones,
no sobre el coste total de la tarea (que incluye razonamiento y ejecución
del agente). Un prompt más corto no garantiza por sí solo un coste total
menor si provoca más llamadas o correcciones; por eso el orden de
prioridades es: (1) hacer bien el trabajo, (2) cumplir las normas
aplicables, (3) verificaciones objetivas, (4) mínimo consumo — nunca
sacrificar seguridad ni calidad por ahorrar tokens.

## A/B con modelo real (siguiente nivel)

Con la memoria de runs (`.norma/runs.jsonl`: bytes de salida y tokens
estimados por acción), un harness externo —p. ej. GuarIdA— puede ejecutar
las mismas tareas con y sin NORMA (mismo modelo, misma configuración,
misma caché) y medir: tokens totales, llamadas, lecturas, errores/
correcciones, tiempo y éxito. Indicador principal:
`ahorro = 1 - tokens_NORMA / tokens_base`, sobre el consumo **total** de
la tarea, junto con coste económico y tasa de éxito. Este documento es
la mitad determinista de esa comparación; la otra mitad requiere ejecutar
agentes, que NORMA (deliberadamente) no hace.
