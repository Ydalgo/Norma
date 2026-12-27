# ADR-0005: Modularidad idiomática por lenguaje

- **Estado:** Aceptada (2026-12-26)
- **Relacionada con:** ADR-0001 (sustituida), ADR-0002 (vigente, niveles de tamaño), ADR-0003 (rediseño arquitectónico)
- **Contexto:** ADR-0001 y ADR-0002 establecieron umbrales de líneas para frenar
  macroficheros generados por IA. Sin embargo, el tamaño de un archivo o una
  función es solo un **síntoma**, no la causa del desorden. Partir archivos
  únicamente para cumplir un número produce fragmentos artificiales con el
  mismo acoplamiento, la misma lógica repetida y peor legibilidad. Cada lenguaje
  y tecnología dispone de convenciones estructurales normalizadas que resuelven
  la modularidad de raíz: cohesión por responsabilidad, fronteras de
  dependencia claras, despacho declarativo y separación entre orquestación,
  dominio y entrada/salida.

## Decisión

1. **Prioridad de criterios:** al evaluar o refactorizar un módulo, el orden
   de prioridad es:
   1. **Cohesión y responsabilidad única:** cada módulo y función resuelve un
      concepto o caso de uso identificable.
   2. **Estructura idiomática del lenguaje:** aplicar las convenciones
      normalizadas definidas en `TECNOLOGIAS/` para la tecnología del módulo.
   3. **Fronteras y acoplamiento:** dependencias unidireccionales, sin ciclos,
      con contratos explícitos entre capas (entrada/orquestación, dominio,
      aplicación/servicios, infraestructura/E/S).
   4. **Datos sobre código repetitivo:** preferir tablas de despacho,
      registros declarativos y esquemas de datos frente a cadenas extensas de
      `if/elif`, `switch` o cargadores duplicados.
   5. **Métricas de tamaño y complejidad:** se conservan como **alertas de
      revisión** (no como objetivo en sí mismo ni justificación para partir
      artificialmente código cohesivo).

2. **Normas por tecnología en `TECNOLOGIAS/`:** cada ficha tecnológica define
   sus patrones idiomáticos de modularidad, estructura recomendada, gestión de
   dependencias y antipatrones concretos:
   - [TECNOLOGIAS/NORMA_DEV.md](../../TECNOLOGIAS/NORMA_DEV.md)
   - [TECNOLOGIAS/python.md](../../TECNOLOGIAS/python.md)
   - [TECNOLOGIAS/javascript.md](../../TECNOLOGIAS/javascript.md)
   - [TECNOLOGIAS/typescript.md](../../TECNOLOGIAS/typescript.md)
   - [TECNOLOGIAS/rust.md](../../TECNOLOGIAS/rust.md)
   - [TECNOLOGIAS/sql.md](../../TECNOLOGIAS/sql.md)
   - [TECNOLOGIAS/docker.md](../../TECNOLOGIAS/docker.md)
   - [TECNOLOGIAS/html.md](../../TECNOLOGIAS/html.md)
   - [TECNOLOGIAS/css.md](../../TECNOLOGIAS/css.md)

3. **Distinción entre norma y verificación automatizada:** las comprobaciones
   ya implementadas en `norma auditar arquitectura` (líneas, longitud de
   funciones, bloques duplicados, ciclos de imports, cohesión de *entrypoints*
   y pruebas para módulos nuevos) actúan como red de seguridad determinista.
   Las reglas semánticas por lenguaje definidas en `TECNOLOGIAS/` que aún no
   tengan analizador específico se declaran como criterio de diseño y revisión,
   sin simular verificaciones inexistentes.

## Alternativas consideradas

- **Basar la modularidad únicamente en umbrales de líneas más estrictos:**
  descartada porque induce fragmentación artificial (múltiples archivos vacíos
  de significado o pasamanos innecesarios) y no corrige responsabilidades
  mezcladas en puntos de entrada o servicios.
- **Un único patrón estructural para todos los lenguajes:** descartada porque
  ignora las convenciones nativas de cada ecosistema (paquetes Python, módulos
  ES, tipado estructural TypeScript, migraciones SQL, capas *multi-stage* en
  Docker).

## Consecuencias

- **Las refactorizaciones se guían por límites de dominio y convenciones del
  lenguaje**, no por recortar líneas arbitrariamente.
- **También se considera antipatrón la sobre-fragmentación artificial:**
  dividir un módulo cohesivo en micro-archivos pasamanos (que solo reenvían
  llamadas o carecen de contrato/responsabilidad propia) empeora la
  navegabilidad, multiplica saltos entre archivos y oculta el flujo real.
- Los umbrales de ADR-0002 y `UNIVERSALES/arquitectura_modular.md` siguen
  vigentes como señales tempranas de deuda técnica.
- Cualquier nueva comprobación estática por lenguaje deberá implementarse
  sobre analizadores deterministas y con pruebas asociadas.

## Documentos relacionados

- [UNIVERSALES/arquitectura.md](../../UNIVERSALES/arquitectura.md)
- [UNIVERSALES/arquitectura_modular.md](../../UNIVERSALES/arquitectura_modular.md)
- [ADR-0002-fragmentacion-por-niveles.md](ADR-0002-fragmentacion-por-niveles.md)
- [TECNOLOGIAS/python.md](../../TECNOLOGIAS/python.md)
