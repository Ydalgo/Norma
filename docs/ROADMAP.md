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
>Funciones de normas: esquema v1, acciones CLI, herramientas MCP, API formal, personalizacion, adoptar

- [ ] *Sin tareas asignadas*

### Fase 2.1 - Coherencia y pruebas
>Coherencia y pruebas: seccion Reglas, recuentos sincronizados, tokens en MCP, suite de tests en CI

- [ ] *Sin tareas asignadas*

### Fase 3 - Adopcion
>Adopcion: repositorio publico, DCO, PQC, licencia/estructura, adoptar, primer proyecto real (GTM)

- [ ] *Sin tareas asignadas*

### Fase 4 - Consolidacion
>Consolidacion: baterias genericas, verificar real, SBOM/SEC-SUP, controles v2, fragmentacion, auditoria seguridad, NORMA-SEC-001, ADR-0005/0006

- [ ] *Sin tareas asignadas*

### Fase 4.1 - Automatizacion roadmap/CHANGELOG
>Automatizacion determinista roadmap/CHANGELOG, preflight, motor de flujos DAG (ADR-0007), detalle adaptativo y pipeline unico

- [x] Motor de flujos DAG, preflight con fast_path y --detalle (ADR-0007) (ALTA) [phase: F4.1] [release: 0.1.2] (COMPLETED)

### Fase 4.2 - Remediacion auditoria tecnica (AUD-001..011)
>Cierre de hallazgos de seguridad, concurrencia, fugas de recursos, SQLite, contratos CLI/MCP, baseline CI y consolidacion v1/v2

- [x] Remediacion de seguridad, concurrencia, SQLite y contratos CLI/MCP (AUD-001..010) (CRITICA) [phase: F4.2] [release: 0.1.2] (COMPLETED)
- [x] Exigencia P1: ARQ-012/ARQ-013, DEV-TOOL opt-in, baterias especializadas y DCO en push (ALTA) [phase: F4.2] [release: 0.1.2] (COMPLETED)
- [x] ADR-0008: arquitectura Git-First + 2 esferas SQLite, cadena SHA-256 local en runs y politicas solo_humano (ALTA) [phase: F4.2] [release: 0.1.2] (COMPLETED)
- [x] SBOM multi-ecosistema (Rust/Go/Maven/NuGet/Composer), Matriz ENS operativa y Sello Fase 2 (ALTA) [phase: F4.2] [release: 0.1.2] (COMPLETED)

## Activos

*Sin tareas activas*

## Completados

- [x] Motor de flujos DAG, preflight con fast_path y --detalle (ADR-0007) (ALTA) [phase: F4.1] [release: 0.1.2]
- [x] Remediacion de seguridad, concurrencia, SQLite y contratos CLI/MCP (AUD-001..010) (CRITICA) [phase: F4.2] [release: 0.1.2]
- [x] Exigencia P1: ARQ-012/ARQ-013, DEV-TOOL opt-in, baterias especializadas y DCO en push (ALTA) [phase: F4.2] [release: 0.1.2]
- [x] SBOM multi-ecosistema (Rust/Go/Maven/NuGet/Composer), Matriz ENS operativa y Sello Fase 2 (ALTA) [phase: F4.2] [release: 0.1.2]
- [x] ADR-0008: arquitectura Git-First + 2 esferas SQLite, cadena SHA-256 local en runs y politicas solo_humano (ALTA) [phase: F4.2] [release: 0.1.2]

<!-- NORMA:AUTO:END -->

## 3. Estado actual (diagnóstico verificado)

- **Fase 0 — Fundación:** completada (`AGENTS.md`, `INDICE.md`, zonas `UNIVERSALES/`, `TECNOLOGIAS/`, `PROCEDIMIENTOS/`, `VERIFICACION/`).
- **Fase 1 — Contenido semilla:** completada (normas universales, tecnologías, procedimientos y criterios de verificación).
- **Fase 2 — Funciones de normas:** completada (esquema `norma/v1`, API formal, personalización, medición de tokens y `adoptar`). Actualmente la CLI expone **35 subcomandos** (incluyendo `preflight`, `ejecutar`, `resultados`, `doc-tecnico`) y el servidor MCP expone **26 herramientas** (20 heredadas + 6 capacidades consolidadas de [ADR-0007](DECISIONES/ADR-0007-motor-flujos-y-detalle.md), `test_tools_list_26`).
- **Fase 2.1 — Coherencia y pruebas:** completada; la suite actual asciende a **530 pruebas** en `NORMA/tests/` (**525 passed**, `5 skipped`, **0 fallos**).
- **Fase 3 — Adopción:** en curso (repositorio público en GitHub; licencia unificada `EUPL-1.2 OR AGPL-3.0-only`; primer proyecto real mergeado en GTM).
- **Fase 4 — Consolidación:** completada en su base: walker compartido con `.gitignore`, `REUSE.toml`, `# norma: allow-fixture`, `contexto` con selección automática de fichas `DEV-LANG-*`, detección determinista `DEV-TOOL` (`core/herramientas_dev.py`), `preferencias.json`, puertos dinámicos (`core/puertos.py`), SBOM SPDX 2.3 + cruce offline `SEC-SUP-004` (`core/sbom_vulns.py`), Sello Fase 1 (`core/sello.py`), fragmentación por niveles (`ADR-0002`), `NORMA-SEC-001` Fase 1, familia `NORMA-DEV` (`14` fichas `LANG-001`..`LANG-014` + `ADR-0005`), detector `ARQ-012` (funciones fusionables), `NOR-001`..`NOR-014` y primera tanda de modularización real (`cli.py`, `mcp/server.py` + `mcp/tools.py`, `catalog/loader.py`, `actualizador.py`, `ecosistema.py`, `docs/ARQUITECTURA_MSDA.md`).
- **Fase 4.1 — Automatización `ROADMAP.md`/`CHANGELOG.md` y flujos (`ADR-0007`):** implementada (`roadmap_sync.py`, `.norma/roadmap.json` para fases, `norma preflight` con `fast_path`, `norma ejecutar --flujo`, `--detalle`, `norma resultados`, 6 capacidades MCP y pipeline único `scripts/publicar_norma.py`).
- **Fase 4.2 — Remediación auditoría técnica (`AUD-001`..`AUD-011`):** planificada en [PLAN_REMEDIACION_AUDITORIA.md](PLAN_REMEDIACION_AUDITORIA.md).
- **Estado de calidad y exigencia medido en el repositorio:**
  - `NORMA/norma/` suma **133 archivos Python (37.523 líneas)**: 5 paquetes v2 (`msda`, `updater`, `retrieval`, `catalog`, `storage`) tienen **0 llamadores** desde el runtime operativo CLI/MCP.
  - `check_ficheros_grandes.py` pasa con `exit 0`; `ruff check` (`ruff.toml`, `py39`, reglas `E`/`F`) pasa con **0 errores**; `auditar codigo`, `auditar documentacion`, `auditar seguridad` y `roadmap sync --check-only` pasan en verde (`fallidos: 0`).
  - `auditar arquitectura` cuenta con `.norma/baseline_arquitectura.json` (29 archivos legacy → 65 `ARQ-004` de función pendientes) y corre en modo informativo en CI (`continue-on-error: true`).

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
  - *Hecho:* ampliados `_EXT_TEXTO`, `_EXT_CODIGO` y `_PATRONES_CRYPTO_DEBIL` (`NOR-010`) a Python, JS/TS, Java, Go, Rust, C# y PHP.
  - *Pendiente:* sustituir exclusiones anchas de `.norma/config.json` por marcas por línea.
- **`P1-3` · Gobernanza técnica de excepciones de seguridad:** exigir motivo, responsable y fecha de caducidad/reevaluación en `# norma: ignore-*` y `.norma/config.json`, definir controles críticos no excepcionables y bloquear en código la auto-aprobación por agentes.
- **`P1-4` · Corregir y ampliar `auditar codigo` (`analyzers/duplicacion.py`, en curso):** conectadas `_exclusiones()` y `_excluido()` dentro de `auditar_codigo()` (respetando `seguridad.excluir`). Pendiente: extender el análisis de fuentes únicas de verdad a otros lenguajes de `NORMA-DEV`.
- **`P1-5` · Unificar el motor de arquitectura (`check_ficheros_grandes.py` + `analyzers/arquitectura/`, en curso):**
  - *Hecho:* `detectar_bloques_duplicados` ignora líneas `import ` / `from ... import` para evitar falsos positivos entre módulos del mismo paquete.
  - *Pendiente:* fusionar complejidad ciclomática AST y niveles de `ADR-0002` dentro de `norma auditar arquitectura`, fusionar ventanas solapadas consecutivas, mejorar funciones/imports JS/TS y añadir métricas de acoplamiento (*fan-in*/*fan-out*).
- **`P1-6` · Ejecución opt-in de verificadores `DEV-TOOL`:** evolucionar `core/herramientas_dev.py` de detección pasiva a ejecución configurable (`verificar.dev_tools` / `--dev-tools`), traduciendo las salidas de `ruff`, `mypy`, `eslint`, `tsc`, `clippy`, `stylelint`, `shellcheck` y `sqlfluff` al esquema canónico `norma/v1`.
- **`P1-7` · Especializar baterías de pruebas (`runners/baterias.py`) y 5 dimensiones:** diferenciar `RAPIDAS`, `CAMBIOS`, `CODIGO`, `REGRESION` y `FUNCIONALES` (hoy alias idénticos de `verificar`), incluir `auditar_codigo`, `roadmap_sync`, `sello` y SBOM offline en `COMPLETAS`/`PUBLICACION`, y cubrir las 5 dimensiones de [UNIVERSALES/pruebas.md](../UNIVERSALES/pruebas.md) (incluida ejecución real web/Linux o `NO_VERIFICABLE` explícito).

- **`P1-8` · Hallazgos de la auditoría externa (cerrados):** `NOR-001` (baterías vacías/tipo inválido), `NOR-002` (marcadores y limpieza de bloque obsoleto en `roadmap_sync.py`), `NOR-005` (`PERSISTENCE_SCHEMA_VERSION = 3`, migración 2 idempotente e irreversibilidad explícita), `NOR-006` (validación estricta JSON-RPC en `mcp/server.py`), `NOR-007` (lock portable `_inbox_lock` en `core/jobs.py`), `NOR-008` (`transaction`/`execute`/`executemany`/`executescript` serializados con `RLock`), `NOR-009` (captura acotada `_ejecutar_acotado` de 64 KiB con indicador `truncado`) y `NOR-013` (contradicción `default`/`required` en `mcp/tools.py`).

### 4.3 Convergencia arquitectónica v1 ↔ v2 y paridad de contratos (P1/P2)

- **`P2-1` · Puente explícito entre runtime v1 y paquetes v2 (cerrado como decisión en [ADR-0006](DECISIONES/ADR-0006-convergencia-v1-v2.md)):** clasificados todos los paquetes v2 (conectar por fases `catalog`/`evaluation`/`reporting`/`persistence`/`storage`, mantener `retrieval` como librería opcional, consolidar `updater/` bajo `core/actualizador_normativo.py` y diferir `msda/` hasta completar migración de BD).
- **`P2-2` · Unificar los dos actualizadores normativos (decidido en [ADR-0006](DECISIONES/ADR-0006-convergencia-v1-v2.md)):** `core/actualizador_normativo.py` queda como fuente activa; pendiente integrar utilidades reutilizables de `updater/` (`diff.py`, conectores) con pruebas y retirar duplicaciones.
- **`P2-3` · Cerrado y sustituido por [ADR-0008](DECISIONES/ADR-0008-arquitectura-datos-git-first.md):** se descarta la fragmentación en 9 bases SQLite + MSDA cross-BD en favor de **Git-First + 2 esferas SQLite (`norma_global.db` del núcleo de NORMA y `project.db` único por proyecto supervisado) + cadena SHA-256 local en `runs.jsonl` + `core/politicas.py` (`solo_humano`)**. Los hashes de Internet (`normativa`) se mantienen como aviso informativo, nunca como cadena bloqueante.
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

- **SBOM multi-ecosistema (cerrado):** analizadores stdlib implementados en `core/sbom_ecosistemas.py` para **Python, npm, Rust (`Cargo.toml`/`Cargo.lock`), Go (`go.mod`), Java (`pom.xml`), C# (`*.csproj`) y PHP (`composer.json`/`composer.lock`)**, junto con cruce offline `SEC-SUP-004` (`core/sbom_vulns.py`).
- **Matriz ENS Anexo II medida a medida (cerrado):** [seguridad/matriz_ens.md](seguridad/matriz_ens.md) incluye desglose medida a medida RD 311/2022 + categoría ALTA y tabla verificable separando controles automatizados de medidas organizativas/manuales.
- **Catálogo regulatorio España/UE:** seguimiento automatizado cada 24 h en `core/actualizador_normativo.py` + `core/normativa_http.py` (ENS, EU AI Act, RGPD, NIS2, CRA).
- **Sello `sello/v1` Fase 2 (cerrado):** `core/sello.py` vincula atestación de `HEAD`, `ultimo_run_id` y SHA-256 de `sbom.spdx.json` con detección de deriva `SEL-SBOM-001`.

### 4.5 Optimizaciones de rendimiento, ahorro de tokens y DX (P2/P3)

- **`P3-1` · Sesión única de caché de archivos y AST (cerrado):** `verificar.py` envuelve todo su flujo (`_verificar_en_sesion`) en `with sesion_cache_archivos():` y `analyzers/arquitectura/metricas.py` reutiliza `_parse_python_ast()` (caché LRU) para evitar el doble `ast.parse` entre funciones e imports.
- **`P3-2` · Análisis incremental por `(mtime_ns, size)` / hash:** cachear métricas AST y firmas de bloques en `.norma/` para evitar recalcular todo el repositorio en cada ejecución y agrupar bloques duplicados contiguos.
- **`P3-3` · Caché de configuración y conexiones SQLite (en curso):**
  - *Hecho:* `leer_config()` en `core/config.py` usa caché invalidada por `(mtime_ns, size)` y `guardar_config()` la invalida al escribir.
  - *Pendiente:* reutilizar conexiones SQLite en modo WAL dentro de un mismo comando.
- **`P3-4` · Detección completa de tecnologías en `contexto.py` (cerrado):** reconoce `tsconfig.json`, `composer.json`, `CMakeLists.txt`, `Makefile`, `*.csproj`/`*.sln` y manifiestos en subdirectorios de primer nivel (incluyendo `NORMA/pyproject.toml` en el propio repo NORMA).
- **`P3-5` · Carga selectiva granular de normas (`NORMA-DEV`), `preflight` y compactación (en curso):**
  - *Hecho:* implementado `norma preflight` (`core/preflight.py`) — contrato previo *shift-left* compacto (0–8 reglas verificables con ID, sin reescribir el prompt humano y con retorno vacío `[]` en tareas triviales).
  - *Pendiente:* exponer `preflight` en MCP, permitir consultar secciones específicas (`LANG-001`..`LANG-014`) y añadir fichas `DEV-FWK` (React, FastAPI, Django) bajo demanda.
- **`P3-6` · Optimización de la suite de pruebas:** reducir el tiempo total de `NORMA/tests/` (~97 s en Windows) sustituyendo invocaciones redundantes de subprocesos CLI/`git` por llamadas en proceso en pruebas unitarias, preservando los *smoke tests* de integración real.

### 4.6 Plan de remediación de auditoría interna (`F4.2` — `AUD-001`..`AUD-011`)

Detalle completo de contratos, archivos, criterios de aceptación y orden de ejecución en [PLAN_REMEDIACION_AUDITORIA.md](PLAN_REMEDIACION_AUDITORIA.md):

- **Fase A (Seguridad y recursos — cerrada):** `AUD-001` (`walker.py` separa `seguridad.excluir` y `.norma/config.json` deja de excluir `security.py` y `UNIVERSALES/**`), `AUD-002` (`normativa_http.py` valida esquema `https`/`http`, bloquea loopback/IP privadas y acota descargas a 10 MiB), `AUD-004` (`with Popen` + cierre de pipes en `comandos.py` y captura acotada de 2 MiB en `jobs.py`).
- **Fase B (Concurrencia e integridad SQLite — cerrada):** `AUD-003` (`CacheSesionArchivos` con `RLock` + `ContextVar` propagado en `ThreadPoolExecutor` de `flujos.py`), `AUD-005` (`core/locks.py` con stale-lock y `TimeoutError`, aplicado a `jobs.py`/`runs.py` + cierre de `ProjectDatabase` en `finally`), `AUD-006` (`as_uri()` en escritura, sin `WAL` en `readonly=True` y retirada de `_thread_local` en `persistence/connection.py`).
- **Fase C (Gobernanza y contratos CLI/MCP — cerrada):** `AUD-008` (`.norma/roadmap.json` y `roadmap_fuente.py` sincronizan fases y tareas), `AUD-009` (`ContextoSalida` inmutable en `cli.py`, validación `-32602` y orden `compactar → aplicar_detalle` en `mcp/server.py`), `AUD-010` (baseline extendida a funciones `ARQ-004`, 68 archivos congelados, y actualización de las 6 plantillas de `norma integrar`).
- **Fase D (Consolidación v1/v2 — `AUD-007` cerrado, `AUD-011` desestimado):** eliminados los 28 `datetime.utcnow()` en `msda/`, regla Ruff `DTZ003` activada en `ruff.toml`, frontera experimental congelada en [ADR-0006](DECISIONES/ADR-0006-convergencia-v1-v2.md); `AUD-011` queda formalmente desestimado (solo se refactoriza ante cambio funcional, `ADR-0005`).

## 5. Documentos relacionados

- [PLAN_REMEDIACION_AUDITORIA.md](PLAN_REMEDIACION_AUDITORIA.md)
- [ARQUITECTURA.md](ARQUITECTURA.md)
- [ARQUITECTURA_MSDA.md](ARQUITECTURA_MSDA.md)
- [DECISIONES/ADR-0003-rediseño-arquitectónico.md](DECISIONES/ADR-0003-rediseño-arquitectónico.md)
- [DECISIONES/ADR-0004-roadmap-changelog-automatizacion.md](DECISIONES/ADR-0004-roadmap-changelog-automatizacion.md)
- [DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md](DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md)
- [DECISIONES/ADR-0006-convergencia-v1-v2.md](DECISIONES/ADR-0006-convergencia-v1-v2.md)
- [DECISIONES/ADR-0007-motor-flujos-y-detalle.md](DECISIONES/ADR-0007-motor-flujos-y-detalle.md)
- [DECISIONES/ADR-0008-arquitectura-datos-git-first.md](DECISIONES/ADR-0008-arquitectura-datos-git-first.md)
- [PLANTILLAS/FICHA_ROADMAP.md](PLANTILLAS/FICHA_ROADMAP.md)
- [IDEAS/NORMA_MEMORIA.md](IDEAS/NORMA_MEMORIA.md)
- [IDEAS/NORMA_API.md](IDEAS/NORMA_API.md)
- [IDEAS/SELLO.md](IDEAS/SELLO.md)
- [seguridad/matriz_ens.md](seguridad/matriz_ens.md)
- [SIVP.md](../SIVP.md)
- [CHECKLIST.md](../CHECKLIST.md)
