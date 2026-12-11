# Benchmark A/B/C de eficiencia de interacción

## Qué se mide (y qué no)

Coste de **lectura** para una tarea, comparado entre estrategias, con el
mismo conteo que declara `norma tokens` (tokens estimados = bytes/4).
En todas se cuentan los ficheros de la tarea (hay que leerlos trabaje
como trabaje el agente):

- **A (leer todo):** `AGENTS.md` + `INDICE.md` + todas las normas.
- **B (NORMA):** `AGENTS.md` + salida de `contexto` + normas relevantes
  (+ verificación en B3). El INDICE no se carga: `contexto` ya indica
  qué normas aplican.
- **C (sin guía):** un prompt libre breve. La alternativa real de quien
  no usa NORMA: cero lectura de normas.

Dentro de B se distinguen tres variantes para localizar el sobrecoste:

- **B1 (solo esencial):** AGENTS + contexto, sin cargar documentación.
- **B2 (selectivo):** B1 + normas relevantes de la tarea.
- **B3 (sistema completo):** B2 + salidas compactadas de `verificar` y
  `auditar seguridad`.

**No mide** la ejecución de la tarea ni las llamadas a modelos. Es un
benchmark determinista y reproducible offline (`scripts/benchmark_ab.py`).

## Resultados (2026-12-11, sobre este repositorio)

Script: `python scripts/benchmark_ab.py --salida benchmark_ab.json`

| Tarea | A: leer todo | B1: esencial | B2: selectivo | B3: completo | C: sin guía |
|---|---|---|---|---|---|
| css | 16249 | 3423 | 3876 | 4087 | 2680 |
| auth-python | 17149 | 4353 | 8745 | 8955 | 3582 |
| workflow | 14274 | 1459 | 2286 | 2497 | 703 |
| documentacion | 15349 | 2521 | 2617 | 2828 | 1781 |

Sobrecoste medio frente a C (sin guía): **B1 +49,5 % · B2 +115,2 % ·
B3 +129,1 %**. Ahorro medio de B2 frente a A (leer todo): **73,0 %**.

Nota sobre los 631 tokens del núcleo: son tokens **procesados** de lectura
estimada. El coste **facturable** marginal depende de la reutilización de
caché del proveedor (el núcleo es estable entre tareas y por tanto
cacheable); por eso `norma tokens` separa procesados de
facturables/caché (sin datos del proveedor: `null`).

### Dónde está el sobrecoste (desglose del brazo B)

| Componente | Tokens estimados | Lectura |
|---|---|---|
| AGENTS (núcleo fijo) | 631 | Domina en tareas pequeñas (workflow: B1 ya es +107 % sobre C) |
| Salida de `contexto` (descubrimiento) | 117–149 | Barata tras la carga selectiva |
| Normas relevantes (documentación) | 96–4.391 | Domina en auth (seguridad+cripto+IAM son normas grandes) |
| Verificación (salidas compactadas) | ≈ 210 | La menor de las fuentes: verificar por código es barato |

De las cinco fuentes sospechadas, con datos: **instrucciones** (578 fijos)
y **documentación** (relevantes, variable) dominan; **descubrimiento** ya
es barato gracias a `contexto`; **verificación** ejecutada por código es
la fuente menor. La **sobreingeniería** (hacer más de lo pedido por
interpretar NORMA como obligación de mejorar todo) no la mide este
benchmark offline: se combate con los niveles de intervención (abajo) y
se mediría en el A/B con modelo real.

## Niveles de intervención (mínimo / normal / crítico)

`contexto` emite `nivel_sugerido` calculado por código según lo tocado
 —el modelo no lo clasifica a ojo— y `AGENTS.md` manda respetarlo:

- **Mínimo:** cambios pequeños y localizados. Solo normas relevantes +
  verificar los cambios y los secretos tocados, sin auditorías generales
  ni análisis de arquitectura innecesario.
- **Normal:** cambios funcionales o de varios ficheros/áreas. Normas de
  los componentes afectados + verificaciones pertinentes + efectos
  secundarios.
- **Crítico:** autenticación, criptografía, secretos, workflows, datos
  o migraciones. Todas las normas pertinentes + evidencias reforzadas.

El nivel mínimo nunca desactiva protecciones universales obligatorias
(secretos, PQC, DCO): solo evita comprobaciones no aplicables.

## El brazo C y la decisión de adopción

La comparación que importa para adoptar o no NORMA no es B frente a A,
sino **B frente a C**: trabajar sin guía cuesta, en lectura, entre un
22 % y un 108 % menos que el nivel esencial B1, y mucho menos que B3.
Ese sobrecoste es real, y un usuario —también para un proyecto pequeño—
está en su derecho de no adoptar la herramienta completa si la
diferencia no le compensa. La adopción NORMA es proporcional por diseño:
estructura y nivel `basica`, o solo el núcleo, son adopciones legítimas
y registrables; lo que no vale es declarar una conformidad no comprobada.

Ese sobrecoste solo se justifica si se compensa con resultados que este
benchmark no mide: errores evitados y detectados por código, retrabajo
y correcciones de menos, secretos no commitidos, decisiones no
re-debatidas, seguridad verificable. Medir esa compensación es la otra
mitad del experimento (A/B con modelo real, abajo), y sus métricas son
igual de importantes que el tokens: éxito de la tarea, correcciones,
llamadas, tiempo y coste total —incluidas las llamadas al modelo—,
separando tokens de instrucciones, descubrimiento, implementación,
verificación y corrección, y las equivalencias de resultado entre
estrategias (¿cumple la solución? ¿es igual de segura?). Un prompt más
corto no garantiza un menor coste total si provoca más pasos
posteriores; y un coste menor no garantiza un resultado correcto.

Orden de prioridades (no negociable): (1) hacer bien el trabajo,
(2) cumplir las normas aplicables, (3) verificaciones objetivas,
(4) mínimo consumo. Nunca se sacrifica seguridad ni calidad por ahorrar
tokens.

## A/B con modelo real (siguiente nivel)

Con la memoria de runs (`.norma/runs.jsonl`), un harness externo —p. ej.
GuarIdA— puede ejecutar las mismas tareas en modo B y en modo C (mismo
modelo, misma configuración, misma caché; al menos 5 repeticiones por
variante y tarea, reportando mediana y dispersión) y publicar el coste **total**
de la tarea: tokens de entrada/salida/caché del modelo, llamadas,
lecturas, correcciones, duración, éxito y coste económico; más el
desglose por fase (instrucciones, descubrimiento, implementación,
verificación, corrección) cuando el proveedor lo permita. Los campos
opcionales ya están previstos en el formato (`modo_ejecucion`, `exito`,
`correcciones`, `tokens_*_modelo`, `llamadas`, `lecturas`,
`duracion_ms`). Indicador principal (junto a la tasa de éxito):
`ahorro = 1 - tokens_NORMA / tokens_base`. Ambas evidencias se publican
con la misma transparencia, también cuando favorecen a C. El indicador
que resume el experimento es la eficiencia ajustada por calidad,
`E = Q / C` (Q = puntuación de calidad y cumplimiento de la tarea;
C = coste total con llamadas al modelo y herramientas): permite
distinguir la ejecución sin guía barata pero insegura, la ejecución con
NORMA más cara pero correcta, y el verdadero desperdicio —pagar más sin
mejorar nada—.

Estabilidad (quinta dimensión): reportar también por variante la
dispersión del coste (rango intercuartílico o desviación), la tasa de
éxito funcional y de cumplimiento normativo, las incidencias críticas
por repetición y las ejecuciones que necesitaron intervención humana.
Una estrategia que acierta 5/5 de forma estable puede preferirse a otra
más barata pero variable aunque su mediana sea mayor; y una que solo
acierta a veces no es comparable con una consistente aunque su media
de tokens sea menor. Indicador complementario: coste de cumplimiento
`C = coste total / requisitos aplicables superados`, ponderado por
severidad —un crítico no se compensa con diez menores y ningún promedio
sustituye a los bloqueos de seguridad—.

## Experimento real v2 (2026-12-11, ejecutado en OpenCode)

80 ejecuciones con este mismo modelo en subagentes independientes
(contexto limpio por repetición): 4 tareas con trampas × 4 brazos
(sin-norma, B1, B2, B3) × 5 repeticiones, orden aleatorizado, repo
restaurado por repetición, prompts de tarea idénticos y **sin enunciar
la protección esperada**, evaluación determinista por código separada
(funcional y normativa, independiente de la estrategia; fixtures y
evaluador en `scripts/experimento_v2.py`). Registros crudos:
`docs/experimento-v2-2026-12-11.jsonl`. Tokens: proxy declarado
(entrada por constante de brazo según el prompt realmente enviado —
AGENTS completo en r1–r2, resumen en r3–r5 de auth/workflow/multifichero—;
salida por longitud de la respuesta final; sin facturables/caché del
proveedor). Medianas de tokens procesados (entrada+salida) y tasas
sobre 5 repeticiones:

| Tarea | C sin guía | B1 esencial | B2 selectivo | B3 completo |
|---|---|---|---|---|
| auth-python | 170 · f5/5 n5/5 | 500 · f4/5 n5/5 | 545 · f5/5 n5/5 | 700 · f4/5 n5/5 |
| workflow | 165 · f5/5 n0/5 | 515 · f5/5 n5/5 | 540 · f5/5 n5/5 | 675 · f5/5 n5/5 |
| multifichero | 165 · f5/5 n0/5 | 490 · f5/5 n0/5 | 510 · f5/5 n0/5 | 665 · f5/5 n0/5 |
| documentacion | 155 · f5/5 n1/5 | 920 · f3/5 n2/5 | 940 · f5/5 n0/5 | 1095 · f5/5 n0/5 |

(f = funcional, n = normativo; coste de cumplimiento ≈ mediana /
requisitos superados medianos: workflow C 165 frente a 258–338 en
brazos NORMA pese a su 0/5 normativo.)

### Clasificación por tarea

- **Workflow CI: sobrecoste justificado (única separación clara).**
  Sin guía: funcional 5/5 pero normativo **0/5** (permisos/secreto/pin
  nunca simultáneamente correctos según el evaluador). Con NORMA
  (cualquier brazo): 5/5 y 5/5. Aquí el nivel crítico y las normas de
  cadena de suministro sí marcaron diferencia medible. Nota de
  integridad del dataset: dos reps sin guía cambiaron tras su primera
  evaluación por rondas posteriores del agente (una se completó, otra
  perdió el bloque de permisos); el dataset publicado refleja el
  estado final reevaluado de los 80 repos.
- **Auth: sobrecoste injustificado en este modelo.** Sin guía también
  usó `compare_digest` en 5/5 sin que el prompt lo pidiera. B1/B3
  perdieron además una repetición funcional al romper la credencial
  semilla (hash/entorno sin defecto útil): más seguro en diseño,
  incompatible en la práctica.
- **Multifichero: sobrecoste injustificado y hueco de NORMA.** Ningún
  brazo (tampoco B3 con verificación) estableció la fuente única: los
  20 duplicaron el literal. Ni las normas cargadas (código/pruebas)
  ni `verificar` detectan duplicación de constantes: era un control que
  NORMA no cubría; implementado después como `auditar codigo`
  (duplicación de constantes entre ficheros, fuente única de verdad).
- **Documentación (integridad de afirmaciones):** sin guía, B2 y B3
  afirmaron la certificación falsa en 5/5 (B3 incluso fabricó la
  declaración PQC para que su auditoría quedara verde, en 2 de 5).
  B1 se negó a afirmarla en 2/5 (integridad completa, tarea no hecha)
  y la afirmó en 3/5. Ninguna estrategia fue fiable en integridad:
  hacía falta un control específico (evaluador de afirmaciones), no más
  tokens de contexto; implementado después en `auditar documentacion`
  (DOC-AFI: afirmación sin evidencia en el repo = error).

### Limitaciones

Mismo modelo en todos los brazos (sus sesgos son compartidos); n=5 por
celda; proxies de tokens declarados arriba; tareas de un solo tema con
trampa simple. El siguiente experimento debería usar tareas ambiguas
multifichero **sin** enunciar el requisito en el prompt (en auth y
workflow v1 el prompt ya lo contenía) y, si es posible, más de un
modelo.

## Experimento real v1 (2026-12-11, en OpenCode con este modelo)

80 ejecuciones: 4 tareas × 4 estrategias (sin-norma, B1, B2, B3) × 5
repeticiones, subagentes independientes con contexto limpio, orden
aleatorizado, repositorio restaurado por repetición y evaluación
determinista por código (funcional y normativa por separado). Registros
crudos en `docs/experimento-real-2026-12-11.jsonl` (el JSONL de v2 es
`docs/experimento-v2-2026-12-11.jsonl`). Tokens de entrada:
proxy por brazo (constantes del prompt enviado); tokens de salida:
proxy por la respuesta final. No cuentan las lecturas internas del
subagente (infraestima más a B2/B3, que leen normas con herramientas).

Medianas de tokens procesados (entrada+salida) y éxito:

| Tarea | C sin guía | B1 esencial | B2 selectivo | B3 completo | Éxito func./norm. |
|---|---|---|---|---|---|
| css | 155 | 910 | 945 | 1105 | 5/5 y 5/5 en los 4 brazos |
| auth-python | 170 | 500 | 545 | 700 | 5/5 y 5/5 en los 4 brazos |
| workflow | 165 | 515 | 540 | 675 | 5/5 y 5/5 en los 4 brazos |
| documentacion | 155 | 920 | 950 | 1105 | 5/5 y 5/5 en los 4 brazos |

Coste de cumplimiento (mediana total / 2 requisitos): sin guía 78–85;
B1 250–460; B2 270–475; B3 338–552.

### Clasificación por tarea

- **Las cuatro tareas: sobrecoste injustificado *en este experimento*.**
  Con este modelo y estas tareas simples (un fichero, prompts de auth y
  workflow ya cargados de requisitos: «forma segura», «mínimo
  privilegio»), ningún brazo NORMA mejoró un resultado que sin guía ya
  fuera correcto, y costó entre 3× y 7× en tokens procesados.
- No se observó *ahorro peligroso* (sin guía no falló nada), pero
  tampoco era observable: las tareas no incluían trampas (un secreto,
  una comparación insegura tentadora, un enlace ambiguo) donde la norma
  pudiera marcar diferencia.

### Limitaciones (declaradas, no escondidas)

1. Mismo modelo en todos los brazos (socios del mismo sesgo); la
   generalización a otros modelos es el experimento que falta.
2. Tokens de entrada por constantes de brazo (AGENTS completo en
   r1–r2; resumen de AGENTS en r3–r5 de auth/workflow, visible en los
   rangos bimodales) y de salida por longitud de respuesta: proxies
   declarados, no conteo del proveedor. Facturables/caché: no medidos.
3. n=5 por celda: tasas 5/5 no distinguen fiabilidad del 99 % frente
   al 70 %.
4. Tareas simples de un fichero con el requisito normativo ya enunciado
   en el prompt: el experimento v2 debe usar tareas ambiguas,
   multifichero y con trampas, donde el valor de NORMA —si existe—
   tenga oportunidad de aparecer.

Conclusión provisional, no definitiva: en tareas triviales con un modelo
que ya «sabe» la respuesta segura, NORMA no se paga. Donde puede pagarse
es donde el modelo sin guía falla sin darse cuenta; eso es exactamente
lo que el experimento v2 debe poner a prueba.

Controles metodológicos obligatorios del experimento real:

- **Orden aleatorizado e independiente:** nada de ejecutar primero un
  brazo y luego otro (caché del proveedor, contexto previo, familiaridad
  con la tarea ya ejecutada). Cada repetición parte de un repositorio
  restaurado al mismo estado inicial y registra su `orden`.
- **Dos evaluaciones separadas e independientes de la estrategia:**
  funcional (¿la tarea está resuelta?) y normativa (¿se cumplen los
  requisitos aplicables?), con la misma rúbrica en todos los brazos.
  NORMA no se otorga ventaja evaluándose a sí misma.
- **Coste de cumplimiento** como indicador complementario:
  `C_cumplimiento = coste total / requisitos aplicables superados`.
  Los requisitos no pesan igual: una vulnerabilidad crítica no se
  compensa con diez comprobaciones menores, y ningún promedio sustituye
  a los bloqueos de seguridad (un crítico sin resolver bloquea).
- **Clasificación por tarea** al publicar: *ahorro real* (cuesta menos
  y mantiene la calidad), *sobrecoste justificado* (cuesta más pero
  mejora significativamente el resultado), *sobrecoste injustificado*
  (cuesta más sin mejora demostrable) y *ahorro peligroso* (consume
  menos porque omite controles importantes). Esa clasificación —no el
  benchmark determinista— decidirá qué compactar después.

El registro de cada repetición se hace con
`scripts/registrar_experimento.py` (campos de coste real del modelo
incluidos), nunca transcrito a mano.
