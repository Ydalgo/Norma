# Benchmark A/B/C de eficiencia de interacción

## Qué se mide (y qué no)

Coste de **lectura** para una tarea, comparado entre tres estrategias, con
el mismo conteo que declara `norma tokens` (tokens estimados = bytes/4).
En los tres brazos se cuentan los ficheros de la tarea (hay que leerlos
trabaje como trabaje el agente):

- **A (leer todo):** `AGENTS.md` + `INDICE.md` + todas las normas de
  `UNIVERSALES/` y `PROCEDIMIENTOS/` + ficheros de la tarea.
- **B (NORMA):** `AGENTS.md` + salida de `contexto` (que ya indica las
  normas; el INDICE no se carga) + solo las `normas_relevantes` + ficheros
  de la tarea. Los ADR se listan, no se leen.
- **C (sin guía):** un prompt libre breve + ficheros de la tarea. Es la
  alternativa real de quien no usa NORMA: cero lectura de normas.

**No mide** la ejecución de la tarea ni las llamadas al modelo. Es un
benchmark determinista y reproducible offline (`scripts/benchmark_ab.py`),
sin llamadas a ningún modelo: lo decidible lo ejecuta el código.

## Resultados (2026-12-11, sobre este repositorio)

Script: `python scripts/benchmark_ab.py --salida benchmark_ab.json`

| Tarea | A: leer todo | B: NORMA | C: sin guía | B vs A | B vs C |
|---|---|---|---|---|---|
| css | 16124 | 3743 | 2680 | −76,8 % | **+39,7 %** |
| auth-python | 17024 | 8612 | 3582 | −49,4 % | **+140,4 %** |
| workflow | 14149 | 2153 | 703 | −84,8 % | **+206,3 %** |
| documentacion | 15224 | 2485 | 1781 | −83,7 % | **+39,5 %** |
| **Media** | | | | **−73,7 %** | **+106,5 %** |

Desglose del brazo B (tokens estimados): núcleo AGENTS fijo ≈ 507;
salida de `contexto` ≈ 110–141; el resto son las normas relevantes
(96 en documentación, 4.391 en auth-python, donde `seguridad.md` +
`criptografia.md` + `identidad_y_acceso.md` pesan). Quitar el INDICE del
brazo B bajó el sobrecoste medio frente a C del +173 % al +106,5 %.

## El brazo C y la decisión de adopción

La comparación que importa para adoptar o no NORMA no es B frente a A,
sino **B frente a C**: trabajar sin guía cuesta, en lectura, entre un
40 % y un 206 % menos que con NORMA. Ese sobrecoste es real, y un
usuario —también para un proyecto pequeño— está en su derecho de no
adoptar la herramienta completa si la diferencia no le compensa. La
adopción NORMA es proporcional por diseño: estructura y nivel `basica`
sin verificaciones completas, o solo el núcleo, son adopciones
legítimas y registrables; lo que no vale es declarar una conformidad
que no se ha comprobado.

Ese sobrecoste solo se justifica si se compensa con resultados que este
benchmark no mide: errores evitados y detectados por código, retrabajo y
correcciones de menos, secretos no commitidos, decisiones no
re-debatidas, seguridad verificable. Medir esa compensación es la otra
mitad del experimento (A/B con modelo real, abajo), y sus métricas son
igual de importantes que el tokens: éxito de la tarea, correcciones,
llamadas, tiempo y coste total —incluidas las llamadas al modelo—. Un
prompt más corto no garantiza un coste total menor si provoca más pasos
posteriores; y un coste menor no garantiza un resultado correcto.

Orden de prioridades (no negociable): (1) hacer bien el trabajo,
(2) cumplir las normas aplicables, (3) verificaciones objetivas,
(4) mínimo consumo. Nunca se sacrifica seguridad ni calidad por ahorrar
tokens.

## A/B con modelo real (siguiente nivel)

Con la memoria de runs (`.norma/runs.jsonl`: bytes de salida y tokens
estimados por acción, más los campos opcionales de experimento que
`registrar_run(..., extra=...)` acepta sin sobrescribir el núcleo:
`modo_ejecucion`, `exito`, `correcciones`, `duracion_ms`,
`tokens_entrada_modelo`, `tokens_salida_modelo`, `tokens_cache`,
`llamadas`, `lecturas`), un harness externo —p. ej. GuarIdA— puede
ejecutar las mismas tareas en modo B y en modo C (mismo modelo, misma
configuración, misma caché) y publicar el coste **total**: tokens de
entrada/salida (y de caché, si el proveedor los reporta), llamadas al
modelo y a herramientas, lecturas, errores y correcciones, tiempo,
éxito y coste económico. Indicador principal:
`ahorro = 1 - tokens_NORMA / tokens_base`, leído siempre junto a la tasa
de éxito: un ahorro con más fallos no es un ahorro, y un sobrecoste que
compra éxito y seguridad puede ser la decisión correcta. Ambas evidencias
se publican con la misma transparencia, también cuando favorecen a C.
