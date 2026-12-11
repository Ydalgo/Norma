# Benchmark A/B/C de eficiencia de interacción

## Qué se mide (y qué no)

Coste de **lectura** para una tarea, comparado entre tres estrategias, con
el mismo conteo que declara `norma tokens` (tokens estimados = bytes/4).
En los tres brazos se cuentan los ficheros de la tarea (hay que leerlos
trabaje como trabaje el agente):

- **A (leer todo):** `AGENTS.md` + `INDICE.md` + todas las normas de
  `UNIVERSALES/` y `PROCEDIMIENTOS/` + ficheros de la tarea.
- **B (NORMA):** `AGENTS.md` + `INDICE.md` + solo las `normas_relevantes`
  que emite `contexto` + su salida + ficheros de la tarea. Los ADR se
  listan, no se leen.
- **C (sin guía):** un prompt libre breve + ficheros de la tarea. Es la
  alternativa real de quien no usa NORMA: cero lectura de normas.

**No mide** la ejecución de la tarea ni llamadas a modelos. Es un
benchmark determinista y reproducible offline (`scripts/benchmark_ab.py`),
sin llamadas a ningún modelo: lo decidible lo ejecuta el código.

## Resultados (2026-12-11, sobre este repositorio)

Script: `python scripts/benchmark_ab.py --salida benchmark_ab.json`

| Tarea | A: leer todo | B: NORMA | C: sin guía | B vs A | B vs C |
|---|---|---|---|---|---|
| css | 16105 | 4753 | 2680 | −70,5 % | **+77,4 %** |
| auth-python | 17005 | 9621 | 3582 | −43,4 % | **+168,6 %** |
| workflow | 14130 | 3162 | 703 | −77,6 % | **+349,8 %** |
| documentacion | 15205 | 3494 | 1781 | −77,0 % | **+96,2 %** |
| **Media** | | | | **−67,1 %** | **+173,0 %** |

## El brazo C: el sobrecoste honesto

La comparación que importa para adoptar o no NORMA no es B frente a A,
sino **B frente a C**: trabajar sin guía cuesta, en lectura, entre un
77 % y un 350 % menos que con NORMA. Ese sobrecoste es real y está
dominado por el núcleo permanente (AGENTS+INDICE ≈ 1,6k tokens
estimados), no por las normas relevantes de la tarea.

Ese sobrecoste solo se justifica si se compensa con resultados que este
benchmark no mide: errores evitados, retrabajo y correcciones de menos,
secretos no commitidos, decisiones no re-debatidas, seguridad verificable.
Medir esa compensación es la otra mitad del experimento (A/B con modelo
real, abajo), y sus métricas son igual de importantes que el tokens:
éxito de la tarea, número de correcciones/regeneraciones, llamadas,
tiempo y coste total. Un prompt más corto no garantiza un coste total
menor si provoca más pasos posteriores; y un coste menor no garantiza
un resultado correcto.

Orden de prioridades (no negociable): (1) hacer bien el trabajo,
(2) cumplir las normas aplicables, (3) verificaciones objetivas,
(4) mínimo consumo. Nunca se sacrifica seguridad ni calidad por ahorrar
tokens.

## A/B con modelo real (siguiente nivel)

Con la memoria de runs (`.norma/runs.jsonl`: bytes de salida y tokens
estimados por acción), un harness externo —p. ej. GuarIdA— puede ejecutar
las mismas tareas en modo B y en modo C (mismo modelo, misma
configuración, misma caché) y medir sobre el **coste total de la tarea**:
tokens de entrada/salida y de contexto reutilizado, llamadas al modelo y
a herramientas, lecturas de ficheros, errores y correcciones, tiempo,
éxito y coste económico. Indicador principal:
`ahorro = 1 - tokens_NORMA / tokens_base`, leído siempre junto a la tasa
de éxito: un ahorro con más fallos no es un ahorro.

Los registros de ese experimento pueden añadir a cada línea de run los
campos opcionales `modo_ejecucion` (`norma`|`sin-norma`), `exito`,
`correcciones` y `duracion_ms`; `registrar_run` de NORMA no los emite
(el harness que ejecuta al modelo sí puede escribirlos siguiendo el
mismo formato JSONL).
