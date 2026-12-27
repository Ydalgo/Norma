# Roadmap - Estandar Universal de Proyectos

## 1. Proposito

Definir la evolucion del estandar hacia un sistema de normas escalable, con carga selectiva, verificacion automatizada y ahorro de tokens.

## 1.1 Definiciones y distinciones (criterio NORMA)

| Termino | Ubicacion | Naturaleza | Actualizacion |
|---|---|---|---|
| **CHANGELOG.md** | Raiz del repo (`/CHANGELOG.md`) | Historico inmutable de releases | En cada release/publicacion (PROCEDIMIENTOS/publicar.md) |
| **Roadmap (planificacion)** | `docs/ROADMAP.md` | Planificacion estrategica multi-fase con criterios de aceptacion | Cuando cambian fases, objetivos o hitos (Fase 0-4) |
| **roadmap (runtime)** | `norma/reporting/roadmap.py` + vistas `OperationalSummary`/`DetailedRoadmap`/`History` | Artefacto generado *en tiempo de evaluacion* a partir de hallazgos, tareas, decisiones y criticidad | Automatico en cada `norma evaluar` / `generar informe` |

**Regla de oro para «Roadmap y CHANGELOG.md actualizados» (publicar.md, CHECKLIST.md):**
- **CHANGELOG.md** siempre (histórico de la release).
- **docs/ROADMAP.md** si la release cierra/abre fases o hitos del plan estratégico.
- **roadmap (runtime)** no se versiona: se genera bajo demanda y se adjunta al informe de evaluacion.


<!-- NORMA:AUTO:START -->
## 2. Fases

### Fase 0 - Fundacion
>Fundacion del proyecto: AGENTS.md, INDICE.md, niveles UNIVERSALES/TECNOLOGIAS/PROCEDIMIENTOS/VERIFICACION

- [ ] *Sin tareas asignadas*

### Fase 1 - Contenido semilla
>Contenido semilla: normas universales, tecnologias, procedimientos, criterios de verificacion

- [ ] *Sin tareas asignadas*

### Fase 2 - Funciones de normas
>Funciones de normas: esquema v1, 19 acciones CLI, 17 herramientas MCP, API formal, personalizacion, adoptar

- [ ] *Sin tareas asignadas*

### Fase 2.1 - Coherencia y pruebas
>Coherencia y pruebas: seccion Reglas, recuentos sincronizados, tokens en MCP, suite 27 tests en CI

- [ ] *Sin tareas asignadas*

### Fase 3 - Adopcion
>Adopcion: repositorio publico, DCO, PQC, licencia/estructura, adoptar, primer proyecto real (GTM)

- [ ] *Sin tareas asignadas*

### Fase 4 - Consolidacion
>Consolidacion: baterias genericas, verificar real, SBOM/SEC-SUP, controles v2, fragmentacion niveles, auditoria seguridad, renombrar, limite ficheros, NORMA-SEC-001

- [ ] *Sin tareas asignadas*

### Fase 4.1 - Automatizacion roadmap/CHANGELOG
>Automatizacion determinista roadmap/CHANGELOG desde BD: fases<->tareas, tasks COMPLETED->releases, vistas activos/completados, event log, CLI/MCP sync, check en verificar

- [ ] *Sin tareas asignadas*

## Activos

*Sin tareas activas*

## Completados

*Sin tareas completadas*

<!-- NORMA:AUTO:END -->

## 3. Estado actual (diagnóstico verificado)

- **Fase 0 — Fundación:** completada (`AGENTS.md`, `INDICE.md`, zonas `UNIVERSALES/`, `TECNOLOGIAS/`, `PROCEDIMIENTOS/`, `VERIFICACION/`).
- **Fase 1 — Contenido semilla:** completada (normas universales, tecnologías, procedimientos y criterios de verificación).
- **Fase 2 — Funciones de normas:** completada (esquema `norma/v1`, API formal, personalización, medición de tokens y `adoptar`). Actualmente la CLI expone **32 subcomandos** y el servidor MCP expone **20 herramientas** (`test_tools_list_20`).
- **Fase 2.1 — Coherencia y pruebas:** completada; la suite actual asciende a **481 pruebas** en `NORMA/tests/` (**476 passed**, `5 skipped`, **0 fallos**).
- **Fase 3 — Adopción:** en curso (repositorio público en GitHub; licencia unificada `EUPL-1.2 OR AGPL-3.0-only`; primer proyecto real mergeado en GTM).
- **Fase 4 — Consolidación:** completada en su base: walker compartido con `.gitignore`, `REUSE.toml`, `# norma: allow-fixture`, `contexto` con selección automática de fichas `DEV-LANG-*`, detección determinista `DEV-TOOL` (`core/herramientas_dev.py`), `preferencias.json`, puertos dinámicos (`core/puertos.py`), SBOM SPDX 2.3 + cruce offline `SEC-SUP-004` (`core/sbom_vulns.py`), Sello Fase 1 (`core/sello.py`), fragmentación por niveles (`ADR-0002`), `NORMA-SEC-001` Fase 1, familia `NORMA-DEV` (`14` fichas `LANG-001`..`LANG-014` + `ADR-0005`) y primera tanda de modularización real (`cli.py` 1477→251 L, `mcp/server.py` + `mcp/tools.py`, `catalog/loader.py` 778→57 L, `actualizador.py` 926→532 L, `ecosistema.py`, `docs/ARQUITECTURA.md` → `docs/ARQUITECTURA_MSDA.md`).
- **Fase 4.1 — Automatización `ROADMAP.md`/`CHANGELOG.md`:** implementada en `NORMA/norma/reporting/roadmap_sync.py` y `verificar.py` (`VER-006`). `adoptar` inicializa `.norma/project.db` con `roadmap_phases`. Pendiente de corrección de diseño (ver `P0-7`).
- **Estado de calidad y exigencia medido en el repositorio:**
  - `norma/norma/` suma **129 archivos Python (36.244 líneas)**: ~42 % conectados al runtime CLI/MCP y ~58 % (~21.000 L) correspondientes a paquetes v2 aún aislados de CLI/MCP (`msda`, `persistence`, `domain`, `evaluation`, `retrieval`, `storage`, `catalog`, `updater`, resto de `reporting`).
  - `check_ficheros_grandes.py` pasa con `exit 0`; `ruff check` (`ruff.toml`, `py39`, reglas `E`/`F`) pasa con **0 errores**; `auditar codigo`, `auditar documentacion` (`23/23`) y `auditar seguridad` (`8/8`) pasan en verde (`0` incidencias).
  - `auditar arquitectura` presenta `118` fallidos (sin `.norma/baseline_arquitectura.json`), `0` ciclos de imports y `0` incidencias de cohesión en *entrypoints*; no está activado aún en CI.

## 4. Plan de correcciones, mejoras de exigencia, arquitectura y optimizaciones

### 4.1 Correcciones críticas inmediatas (P0 — bugs activos, CI y compatibilidad)

- **`P0-1`..`P0-5` · Cerrados:** corregidos los 3 `NameError` en `cli_handlers_gobernanza.py` (con pruebas de regresión), `test_sbom.py` usando `norma.__version__`, los 36 `F821` + 2 `E722` + `uuid7` en `msda/`/`persistence/`/`domain/`/`evaluation/`, `COD-001`/`COD-002` (`MODOS` y `RAIZ`), y añadido `ruff.toml` (`target-version = "py39"`, `select = ["E", "F"]`) con **0 errores** en `ruff check`. Pendiente de evolución gradual en Ruff: activar reglas secundarias (`BLE001`, `S110`, `PLW1510`, `DTZ003`) tras limpiar `datetime.utcnow()`.
- **`P0-6` · Compatibilidad real `requires-python = ">=3.9"` (en curso):** añadido `from __future__ import annotations` en `cli.py`, `analyzers/documentation.py`, `domain/identifiers.py` y `domain/states.py`, y protección `ImportError` para `tomllib` en `contexto.py`. Pendiente: sustituir las 28 llamadas a `datetime.utcnow()` por `datetime.now(timezone.utc)` y añadir matriz Python `3.9` + `3.12` en CI.
- **`P0-7` · Correcciones de diseño en `roadmap_sync.py` (Fase 4.1, en curso):**
  - *Hecho:* `load_roadmap_from_db()` ya infiere `project_id` real desde la tabla `project` en lugar de `"PRJ-1"` fijo; `ensure_phases_in_db()` acepta `phases_config` para evitar imponer las fases de NORMA a proyectos externos.
  - *Pendiente:* resolver la paradoja entre `.gitignore` (`**/.norma/*.db`) y el bloque `NORMA:AUTO` mediante una fuente declarativa versionable (p. ej. `.norma/roadmap.json` o `events.jsonl`).
- **`P0-8` · Robustez de `norma doctor` en entornos restringidos (cerrado):** `ECO-003` sobre `norma_global.db` se degrada a `advertencia` cuando falla por permisos de solo lectura / `unable to open database file`. Pendiente: mejorar la resolución de `project_root` en instalaciones globales no-editables.

### 4.2 Endurecimiento de la exigencia de NORMA (P1 — cerrar brechas y activar dogfooding)

- **`P1-1` · Dogfooding real en CI y `.norma/config.json` (en curso):**
  - *Hecho:* añadido `norma --modo vibecoding roadmap sync --check-only --repo .` en `.github/workflows/verificar.yml`.
  - *Pendiente:* generar `.norma/baseline_arquitectura.json`, configurar `verificar.comandos`, activar `norma verificar`/`norma auditar arquitectura`/`mypy` en CI, extender DCO a `push` en `main` y eliminar el `grep` de secretos duplicado.
- **`P1-2` · Cerrar puntos ciegos de `auditar seguridad` (`analyzers/security.py`, en curso):**
  - *Hecho:* ampliados `_EXT_TEXTO` y `_EXT_CODIGO` a todos los lenguajes de `NORMA-DEV` (`.js`, `.ts`, `.jsx`, `.tsx`, `.mjs`, `.cjs`, `.go`, `.rs`, `.java`, `.cs`, `.php`, `.c`, `.h`, `.cpp`, `.hpp`, `.sql`, `.html`, `.htm`, `.css`, `.env`).
  - *Pendiente:* ampliar `_PATRONES_CRYPTO_DEBIL` a JS/Node, Java, Go, Rust, C# y PHP y sustituir exclusiones anchas de `.norma/config.json` por marcas por línea.
- **`P1-3` · Gobernanza técnica de excepciones de seguridad:** exigir motivo, responsable y fecha de caducidad/reevaluación en `# norma: ignore-*` y `.norma/config.json`, definir controles críticos no excepcionables y bloquear en código la auto-aprobación por agentes.
- **`P1-4` · Corregir y ampliar `auditar codigo` (`analyzers/duplicacion.py`, en curso):** conectadas `_exclusiones()` y `_excluido()` dentro de `auditar_codigo()` (respetando `seguridad.excluir`). Pendiente: extender el análisis de fuentes únicas de verdad a otros lenguajes de `NORMA-DEV`.
- **`P1-5` · Unificar el motor de arquitectura (`check_ficheros_grandes.py` + `analyzers/arquitectura/`, en curso):**
  - *Hecho:* `detectar_bloques_duplicados` ignora líneas `import ` / `from ... import` para evitar falsos positivos entre módulos del mismo paquete.
  - *Pendiente:* fusionar complejidad ciclomática AST y niveles de `ADR-0002` dentro de `norma auditar arquitectura`, fusionar ventanas solapadas consecutivas, mejorar funciones/imports JS/TS y añadir métricas de acoplamiento (*fan-in*/*fan-out*).
- **`P1-6` · Ejecución opt-in de verificadores `DEV-TOOL`:** evolucionar `core/herramientas_dev.py` de detección pasiva a ejecución configurable (`verificar.dev_tools` / `--dev-tools`), traduciendo las salidas de `ruff`, `mypy`, `eslint`, `tsc`, `clippy`, `stylelint`, `shellcheck` y `sqlfluff` al esquema canónico `norma/v1`.
- **`P1-7` · Especializar baterías de pruebas (`runners/baterias.py`) y 5 dimensiones:** diferenciar `RAPIDAS`, `CAMBIOS`, `CODIGO`, `REGRESION` y `FUNCIONALES` (hoy alias idénticos de `verificar`), incluir `auditar_codigo`, `roadmap_sync`, `sello` y SBOM offline en `COMPLETAS`/`PUBLICACION`, y cubrir las 5 dimensiones de [UNIVERSALES/pruebas.md](../UNIVERSALES/pruebas.md) (incluida ejecución real web/Linux o `NO_VERIFICABLE` explícito).

- **`P1-8` · Hallazgos restantes de la auditoría externa (`NOR-005`, `NOR-007`, `NOR-008`, `NOR-009`):**
  - *Cerrados en esta tanda:* `NOR-001` (baterías vacías/tipo inválido en `baterias.py`), `NOR-002` (marcadores y limpieza de bloque obsoleto en `roadmap_sync.py`), `NOR-006` (validación estricta JSON-RPC en `mcp/server.py`) y `NOR-013` (contradicción `default`/`required` en `mcp/tools.py`).
  - *Pendientes:* `NOR-005` (rollback real/irreversibilidad explícita y versión en `persistence/migrations.py`), `NOR-007` (bloqueo entre procesos para `jobs/inbox.jsonl` en `core/jobs.py`), `NOR-008` (aislamiento transaccional real en `persistence/connection.py`) y `NOR-009` (captura acotada de `stdout`/`stderr` en `core/comandos.py` y `core/jobs.py`).

### 4.3 Convergencia arquitectónica v1 ↔ v2 y paridad de contratos (P1/P2)

- **`P2-1` · Puente explícito entre runtime v1 y paquetes v2 (cerrado como decisión en [ADR-0006](DECISIONES/ADR-0006-convergencia-v1-v2.md)):** clasificados todos los paquetes v2 (conectar por fases `catalog`/`evaluation`/`reporting`/`persistence`/`storage`, mantener `retrieval` como librería opcional, consolidar `updater/` bajo `core/actualizador_normativo.py` y diferir `msda/` hasta completar migración de BD).
- **`P2-2` · Unificar los dos actualizadores normativos (decidido en [ADR-0006](DECISIONES/ADR-0006-convergencia-v1-v2.md)):** `core/actualizador_normativo.py` queda como fuente activa; pendiente integrar utilidades reutilizables de `updater/` (`diff.py`, conectores) con pruebas y retirar duplicaciones.
- **`P2-3` · Convergencia de persistencia y MSDA ([ARQUITECTURA.md](ARQUITECTURA.md) / [ADR-0003](DECISIONES/ADR-0003-rediseño-arquitectónico.md)):** alinear las 2 BD actuales (`persistence/connection.py`) con las **9 bases SQLite independientes** (`NORMA/esquema/01_normativa.sql` … `09_automatizacion.sql`), conectar `norma.msda` (DAG, *Transactional Outbox*, integridad cross-BD, concurrencia optimista), `UUIDv7` (`BLOB` 16B), `norma_auditoria.sqlite` append-only con hash encadenado y registro cerrado `VERIFICADORES = {id: callable}`.
- **`P2-4` · Paridad CLI (32) ↔ MCP (20) ↔ documentación (`UNIVERSALES/arquitectura.md`, en curso):**
  - *Hecho:* sincronizados recuentos y tablas en `AGENTS.md` (20 MCP, 481 pruebas) y [IDEAS/NORMA_API.md](IDEAS/NORMA_API.md) (añadido `auditar_arquitectura` y 20 herramientas MCP).
  - *Pendiente:* exponer en MCP las operaciones de lectura y gestión seguras pendientes (`doctor`, `version`, `versionar`, `beneficios`, `jobs`, `preferencias`, `puerto`, `sello`, `sbom`, `normativa`, `integrar`), manteniendo `renombrar` exclusivo de CLI por seguridad.
- **`P2-5` · Modularización idiomática (`DEV-LANG-PY`) y reducción de complejidad restante (en curso):**
  - *Hecho:* `auditar_seguridad()` (`security.py`, CC `~50 → ~22`, sin doble lectura de disco), `verificar.py` (`_encontrar_repo_root`, `_verificar_roadmap_sync`) y `auditar_arquitectura()` (`_evaluar_tamano_archivo`, `_evaluar_funciones_archivo`, sin `FUNCION EXTENSA`); además de los refactors previos de `cli.py`, `mcp/server.py`, `catalog/loader.py`, `actualizador.py` y `ecosistema.py`.
  - *Pendiente:* reorganizar los 23 archivos sueltos de la raíz de `norma/` y descomponer `persistence/repositories.py` (1.186 L), `persistence/connection.py` (961 L, `_create_schema` 302/201 L), `domain/contracts.py` (758 L), `evaluation/engine.py` (707 L), `domain/entities.py` (702 L), `dependencias.py` (667 L), `retrieval/hybrid.py` (589 L), `updater/service.py` (571 L), `reporting/roadmap_sync.py` (564 L), `msda/validacion.py` (563 L), `core/sbom.py` (553 L), `storage/backup.py` (552 L), `storage/migration.py` (544 L), `actualizador.py` (532 L), `core/actualizador_normativo.py` (518 L), `cli_parsers.py` (474 L), `cli_handlers_gobernanza.py` (387 L) y `core/sello.py` (CC ~24).

- **`P2-6` · Propagación documental determinista desde fuente única (JSON + Python; SQLite solo como caché local):**
  - En lugar de triggers SQL frágiles, usar **fuente declarativa JSON versionable + generadores Python deterministas** (legible en `git diff`, portable y offline) y SQLite únicamente como índice local regenerable.
  - *Hecho:* generador automático `NORMA/norma/core/doc_tecnico.py` + comando CLI `norma doc-tecnico generar` (propaga altas/bajas de módulos, normas, ADRs, comandos CLI, herramientas MCP y `DEV-TOOL` en `docs/DOCUMENTO_TECNICO_LOCAL.md`); y `NORMA/norma/core/roadmap_fuente.py` conectado a `roadmap_sync.py` para propagar altas/bajas de fases desde `.norma/roadmap.json` hacia `.norma/project.db`.
  - *Pendiente:* crear y versionar `.norma/roadmap.json` propio de NORMA, ampliar la propagación JSON → SQLite a `roadmap_tasks` y exponer `doc_tecnico` en MCP.

### 4.4 Seguridad avanzada, cadena de suministro y cumplimiento normativo (P2)

- **SBOM multi-ecosistema y `SEC-SUP-004` avanzado:** ampliar analizadores SBOM más allá de Python y npm (Rust/Cargo, Go, Java/Maven-Gradle, C#/NuGet, PHP/Composer); cruzar vulnerabilidades offline (`core/sbom_vulns.py`) con licencias efectivas y sincronización opcional de bases de avisos.
- **Matriz ENS medida a medida:** evolucionar [seguridad/matriz_ens.md](seguridad/matriz_ens.md) desde el mapeo por familias al desglose del Anexo II (incluidos refuerzos de categoría ALTA) por proyecto.
- **Catálogo regulatorio España/UE:** poblar con fuentes oficiales verificables y reglas de aplicabilidad explícita (ENS RD 311/2022, Reglamento IA 2024/1689, RGPD/LOPDGDD, CRA, NIS2).
- **Sello `sello/v1` Fase 2+:** procedencia de dependencias externas, reproducibilidad de builds, atestaciones JSON vinculando commits/pruebas/auditorías y puerta `trust verify`; ver [IDEAS/SELLO.md](IDEAS/SELLO.md).

### 4.5 Optimizaciones de rendimiento, ahorro de tokens y DX (P2/P3)

- **`P3-1` · Sesión única de caché de archivos y AST (cerrado):** `verificar.py` envuelve todo su flujo (`_verificar_en_sesion`) en `with sesion_cache_archivos():` y `analyzers/arquitectura/metricas.py` reutiliza `_parse_python_ast()` (caché LRU) para evitar el doble `ast.parse` entre funciones e imports.
- **`P3-2` · Análisis incremental por `(mtime_ns, size)` / hash:** cachear métricas AST y firmas de bloques en `.norma/` para evitar recalcular todo el repositorio en cada ejecución y agrupar bloques duplicados contiguos.
- **`P3-3` · Caché de configuración y conexiones SQLite (en curso):**
  - *Hecho:* `leer_config()` en `core/config.py` usa caché invalidada por `(mtime_ns, size)` y `guardar_config()` la invalida al escribir.
  - *Pendiente:* reutilizar conexiones SQLite en modo WAL dentro de un mismo comando.
- **`P3-4` · Detección completa de tecnologías en `contexto.py` (cerrado):** reconoce `tsconfig.json`, `composer.json`, `CMakeLists.txt`, `Makefile`, `*.csproj`/`*.sln` y manifiestos en subdirectorios de primer nivel (incluyendo `NORMA/pyproject.toml` en el propio repo NORMA).
- **`P3-5` · Carga selectiva granular de normas (`NORMA-DEV`) y compactación:** permitir consultar secciones específicas (`LANG-001`..`LANG-014`) sin cargar la ficha entera, mejorar la compactación `vibecoding` de `auditar arquitectura` y añadir fichas `DEV-FWK` (React, FastAPI, Django, etc.) bajo demanda.
- **`P3-6` · Optimización de la suite de pruebas:** reducir el tiempo total de `NORMA/tests/` (~98 s en Windows) sustituyendo invocaciones redundantes de subprocesos CLI/`git` por llamadas en proceso en pruebas unitarias, preservando los *smoke tests* de integración real.

## 5. Documentos relacionados

- [ARQUITECTURA.md](ARQUITECTURA.md)
- [ARQUITECTURA_MSDA.md](ARQUITECTURA_MSDA.md)
- [DECISIONES/ADR-0003-rediseño-arquitectónico.md](DECISIONES/ADR-0003-rediseño-arquitectónico.md)
- [DECISIONES/ADR-0004-roadmap-changelog-automatizacion.md](DECISIONES/ADR-0004-roadmap-changelog-automatizacion.md)
- [DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md](DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md)
- [PLANTILLAS/FICHA_ROADMAP.md](PLANTILLAS/FICHA_ROADMAP.md)
- [IDEAS/NORMA_MEMORIA.md](IDEAS/NORMA_MEMORIA.md)
- [IDEAS/NORMA_API.md](IDEAS/NORMA_API.md)
- [IDEAS/SELLO.md](IDEAS/SELLO.md)
- [seguridad/matriz_ens.md](seguridad/matriz_ens.md)
- [SIVP.md](../SIVP.md)
- [CHECKLIST.md](../CHECKLIST.md)
