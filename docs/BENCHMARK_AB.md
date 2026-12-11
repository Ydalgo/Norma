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
