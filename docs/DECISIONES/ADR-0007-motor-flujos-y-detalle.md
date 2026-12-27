# ADR-0007: Motor determinista de flujos (DAG) y niveles de detalle de salida

- **Estado:** Aceptado (implantación incremental)
- **Fecha:** 2026-12-27
- **Relacionado con:** ADR-0005, ADR-0006

## Contexto

NORMA dispone de más de 30 subcomandos CLI y 20 herramientas MCP. Obligar a un agente a descubrir, encadenar e interpretar cada llamada por separado aumenta el consumo de tokens, duplica recorridos del repositorio y propicia omisiones de controles. Además, un JSON compactado en una sola línea puede seguir conteniendo listas extensas de comprobaciones superadas innecesarias para la decisión del ejecutor.

## Decisión

1. **Tres niveles sin reescribir el núcleo:**
   - Nivel 1: Interfaces públicas (CLI, MCP, API) orientadas a capacidades.
   - Nivel 2: Orquestador determinista de flujos (`NORMA/norma/core/flujos.py`).
   - Nivel 3: Ejecutores existentes (analizadores, verificadores, `preflight`).
2. **Perfiles frente a flujos:**
   - Un *perfil* define qué comprobaciones se ejecutan (`RAPIDAS`, `CODIGO`, `SEGURIDAD`, `COMPLETAS`, `PUBLICACION`).
   - Un *flujo* define orden, dependencias, paralelismo de solo lectura y condiciones (`rapido`, `cambios`, `entrega`, `publicacion`).
3. **Operadores de condición cerrados (sin ejecución arbitraria):**
   - El motor solo evalúa operadores deterministas declarados (`todos_superados`, `alguno_fallido`, `existen_cambios`, `hay_archivos_de_tipo`, `preflight_superado`, `tiene_incidencias_de_severidad`). Prohibido `eval` o código aportado por el modelo.
4. **Honestidad de resultados:**
   - Ningún paso omitido por condición se contabiliza como superado; se registra explícitamente en `evidencia.omitidos`.
5. **Niveles de detalle de salida (`--detalle {minimo,resumen,completo}`):**
   - Controlan el *contenido* enviado por stdout, no solo los espacios.
   - El resultado íntegro sigue registrándose en `.norma/runs.jsonl` para auditoría posterior.
   - `completo` (por defecto para compatibilidad): sobre `norma/v1` íntegro.
   - `resumen`: conserva incidencias y claves escalares/resúmenes de evidencia.
   - `minimo`: conserva decisión (`ok`, `estado`), `resumen`, `incidencias` y `run_id` si existe.
6. **Transición compatible:**
   - Todos los comandos CLI y herramientas MCP actuales se conservan como fachadas compatibles. La consolidación de MCP (20 → 6 capacidades) se abordará en una fase posterior.

## Plan incremental

1. **Fase 1 (actual):** `ADR-0007`, `--detalle {minimo,resumen,completo}` y `norma ejecutar --flujo {rapido,cambios,entrega,publicacion}`.
2. **Fase 2:** Consulta de ejecuciones bajo demanda (`norma resultados <run_id> --detalle completo`).
3. **Fase 3:** Consolidación gradual de herramientas MCP hacia 6 capacidades con esquemas estrictos.
