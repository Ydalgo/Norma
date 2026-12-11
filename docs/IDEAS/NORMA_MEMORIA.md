# Norma - Diseno de memoria de runs

## Proposito
Disenar el registro de ejecuciones para dejar memoria de prompts, acciones y resultados.

## Registro de run (version 1)

{
  "run_id": "uuid",
  "timestamp": "ISO-8601",
  "proyecto": "string",
  "rama": "string",
  "prompt": "string",
  "contexto": "string",
  "acciones": ["string"],
  "resultado": { "schema": "salida determinista" },
  "estado": "ok|incidencias|error"
}

## Politica de retencion

- Basica: retencion por proyecto y rama.
- Configurable: ultimos N runs.
- Exportacion separada de borrado.

## Exportacion

- Formato JSON o Markdown.

## Estado de implementacion (2026-12-11)

- Registro automatico v1 implementado en `norma/core/runs.py`: cada
  accion CLI/MCP anade una linea JSON a `.norma/runs.jsonl` (append-only,
  gitignored) con `run_id`, `timestamp` UTC, `proyecto`, `rama`, `tipo`,
  `estado`, `resumen`, `exit`, `bytes_salida` y `tokens_est` (bytes/4).
  El prompt y el texto de contexto no se guardan (solo su efecto medible).
- Retencion: `memoria.max_runs` en `.norma/config.json` (defecto 1000;
  al superarlo se conservan las ultimas N lineas). Exportacion: el propio
  JSONL es el formato; su lectura la hacen las herramientas del agente.
- `norma tokens` mide con metodologia declarada en su evidencia
  (base por corpus de texto versionado o por ficheros cambiados, nunca
  un numero fijo), base para comparaciones A/B futuras.

## Protocolo A/B de eficiencia

- Nivel determinista ( implementado ): `scripts/benchmark_ab.py` compara tres brazos —A: leer toda la normativa; B: NORMA selectiva (AGENTS + contexto, sin INDICE); C: sin guía (prompt libre)—, con el mismo conteo que `norma tokens` y los ficheros de la tarea en los tres brazos. Resultados en `docs/BENCHMARK_AB.md` (B ahorra 73,0 % frente a A y cuesta +115,2 % de lectura frente a C); paso propio en CI (`benchmark_ab.json`).
- Nivel con modelo real: ejecutar las mismas tareas con y sin NORMA
  (mismo modelo, configuración y caché) y comparar sobre el consumo total
  (`ahorro = 1 - tokens_NORMA/tokens_base`), llamadas, lecturas, errores,
  tiempo y éxito. El registro común es esta memoria de runs; el harness
  que ejecuta agentes es externo a NORMA (p. ej. GuarIdA) y puede añadir
  a cada línea los campos opcionales `modo_ejecucion`
  (`norma`|`sin-norma`), `exito`, `correcciones`, `duracion_ms`,
  `tokens_entrada_modelo`, `tokens_salida_modelo`, `tokens_cache`,
  `llamadas`, `lecturas` y, cuando el proveedor lo permita, el desglose
  por fase (`tokens_instrucciones`, `tokens_descubrimiento`,
  `tokens_implementacion`, `tokens_verificacion`, `tokens_correccion`),
  siguiendo este mismo formato JSONL (con
  `registrar_run(..., extra=...)`, que nunca sobrescribe el núcleo). La
  publicación de un A/B real debe incluir el coste total con ejecución y
  llamadas al modelo: si NORMA sale más caro sin mejorar el resultado,
  no adoptarla —o adoptar proporcionalmente (estructura, nivel basica,
  solo núcleo)— es una decisión legítima y registrable. Diseño del
  experimento: mismas tareas, modelo, temperatura, herramientas y permisos
  en cada brazo (`sin-norma`, B1, B2, B3), al menos 5 repeticiones por
  variante y tarea con mediana y dispersión, evaluación funcional/
  calidad/seguridad, y coste total (tokens de entrada/salida/caché,
  llamadas y tiempo). Indicador: `E = Q/C` (calidad por coste). Reportar
  también estabilidad por variante: dispersión del coste (IQR o
  desviación), tasas de éxito funcional y normativo, incidencias críticas
  por repetición e intervenciones humanas; y coste de cumplimiento
  `C = coste total / requisitos aplicables superados` como indicador
  complementario ponderado por severidad (nunca sustituto de bloqueos).

  Controles metodológicos: orden de variantes aleatorizado y ejecuciones
  independientes con el repositorio restaurado al mismo estado inicial en
  cada repetición (caché, contexto previo y familiaridad sesgan si no);
  evaluación funcional y evaluación normativa separadas, con la misma
  rúbrica para todos los brazos e independientes de la estrategia (NORMA
  no se autoevalúa). Indicador complementario: coste de cumplimiento
  `C = coste total / requisitos aplicables superados`, ponderado por
  severidad —un crítico no se compensa con menores y nunca sustituye a
  los bloqueos de seguridad—. Al publicar, cada tarea se clasifica como
  ahorro real, sobrecoste justificado, sobrecoste injustificado o ahorro
  peligroso. Registro de repeticiones: `scripts/registrar_experimento.py`.

## Documentos relacionados

- [../../SIVP.md](../../SIVP.md)
- [../../CHECKLIST.md](../../CHECKLIST.md)