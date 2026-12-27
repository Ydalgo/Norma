# ADR-0008: Arquitectura de datos Git-First, separación de esferas y reemplazo de `P2-3` (9 BD / MSDA)

- **Estado:** Aceptado (2026-12-27)
- **Sustituye parcialmente a:** `ADR-0003` (sección de fragmentación en 9 bases SQLite y motor MSDA cross-BD)
- **Relacionado con:** [ADR-0006](ADR-0006-convergencia-v1-v2.md), [ADR-0007](ADR-0007-motor-flujos-y-detalle.md)

## Contexto

El diseño inicial de `P2-3` planteaba dividir la persistencia de NORMA en **9 ficheros SQLite independientes** (`01_normativa.sql` .. `09_automatizacion.sql`) coordinados mediante un motor MSDA con *Transactional Outbox*, *dead-letter queues*, integridad referencial manual en Python y reglas *JSONLogic*.

La experiencia real de operación demostró cuatro hechos decisivos:
1. **Choque con Git:** SQLite es binario y vive en `.gitignore`; fragmentar en 9 ficheros multiplica el estado no reproducible entre clones y CI.
2. **Pérdida innecesaria de ACID:** SQLite ofrece transacciones ACID y claves foráneas nativas dentro de una sola base; dividir en 9 ficheros obliga a reimplementar transacciones distribuidas en una herramienta CLI/MCP local sin demonio.
3. **Separación real de responsabilidades:** existen solo **dos esferas de persistencia** bien diferenciadas — el **proyecto concreto supervisado** (`.norma/`) y el **núcleo global de NORMA** (`~/.norma/`), más cachés efímeras descartables.
4. **Control de hashes (local frente a Internet):**
   - **Datos locales bajo control total** (`.norma/runs.jsonl`, `sello/v1`, artefactos del repo): los hashes SHA-256 y su encadenamiento son deterministas, reproducibles y verificables.
   - **Fuentes de Internet** (BOE, EUR-Lex, normativa externa): el contenido remoto cambia por ruido de servidor/HTML y **no** debe tratarse como cadena inmutable bloqueante, sino como señal informativa (`REG-002`) para reevaluar, descargar y actualizar con revisión humana.

## Decisión

Se **desestima la migración a 9 bases SQLite + MSDA cross-BD (`P2-3`)** y se adopta la arquitectura **Git-First + 2 esferas SQLite + DAG en proceso**:

### 1. Esfera del proyecto supervisado (`<proyecto>/.norma/`)
- **Fuente de verdad versionada en Git (texto plano, auditable por `git diff`):**
  - `.norma/config.json` (configuración y excepciones auditables)
  - `.norma/roadmap.json` (fases, tareas y releases)
  - `.norma/baseline_arquitectura.json` (trinquete de archivos, funciones y duplicados)
  - `sbom.spdx.json` (cadena de suministro SPDX 2.3)
- **Registro de actividad local verificable:**
  - `.norma/runs.jsonl` (append-only con bloqueo cooperativo `core/locks.py` y **cadena SHA-256 local** `prev_hash → hash` mediante `core/cadena_runs.py`).
- **Índice/proyección SQLite única del proyecto (`.norma/project.db`, en `.gitignore`):**
  - Una sola BD ACID por proyecto para consultas relacionales y sincronización (`roadmap_sync`), reconstruible desde las fuentes declarativas de Git.

### 2. Esfera del núcleo de NORMA (`~/.norma/` en el equipo)
- **Una sola BD SQLite global (`norma_global.db`):** catálogo regulatorio, seguimiento de fuentes externas (`normative_sources`, avisos informativos cada 24 h), métricas agregadas y conocimiento reutilizable entre proyectos.
- **Almacenamiento efímero descartable (`ephemeral.db` / cachés en memoria `(mtime_ns, size)`):** eliminable sin pérdida de estado.

### 3. Orquestación y control de autorizaciones
- **Motor único de ejecución:** `core/flujos.py` (DAG determinista en proceso con paralelismo de solo lectura, caché compartida `CacheSesionArchivos` y operadores cerrados, [ADR-0007](ADR-0007-motor-flujos-y-detalle.md)).
- **Frontera explícita de aprobación humana:** `core/politicas.py` codifica las acciones `solo_humano` que ningún agente puede ejecutar ni auto-aprobar por MCP (`aprobar_excepcion_critica`, `promover_norma_global`, `renombrar_destructivo`, `desinstalar_global`, `borrar_purga`).
- **Paquete `msda/` y `NORMA/esquema/01..09.sql`:** se conservan congelados como referencia de diseño histórica mientras no exista un requisito demostrado de servidor multi-tenant; no se añade nueva lógica en ellos.

## Consecuencias

- **Cero dependencias externas** mantenidas (100 % biblioteca estándar de Python `>= 3.9`).
- **Reproducibilidad completa** entre desarrolladores, máquinas y CI.
- **Integridad criptográfica aplicada donde corresponde:** cadena SHA-256 verificable en `.norma/runs.jsonl` y `sello/v1`; señal informativa flexible en fuentes de Internet.
- **Menor superficie de mantenimiento** y claridad absoluta sobre qué motor y qué almacenamiento son oficiales.
