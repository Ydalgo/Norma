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

## 3. Estado actual

- **Fase 0 — Fundación:** completada (`AGENTS.md`, `INDICE.md`, zonas `UNIVERSALES/`, `TECNOLOGIAS/`, `PROCEDIMIENTOS/`, `VERIFICACION/`).
- **Fase 1 — Contenido semilla:** completada (normas universales, tecnologías, procedimientos y criterios de verificación).
- **Fase 2 — Funciones de normas:** completada (esquema `norma/v1`, 17 comandos CLI / 19 acciones, servidor MCP, API formal, personalización, medición de tokens y `adoptar`).
- **Fase 2.1 — Coherencia y pruebas:** completada (sección Reglas en arquitectura, recuentos sincronizados, `tokens` en MCP y suite inicial en CI).
- **Fase 3 — Adopción:** en curso (repositorio público en GitHub; preset de licencia `dual-eupl-agpl-only` y licencia unificada `EUPL-1.2 OR AGPL-3.0-only`; primer proyecto real mergeado en GTM, PR #1 `c256269` y PR #2 `74ee4b8`).
- **Fase 4 — Consolidación:** completada en su base (`d474d2f`, `c64eb74`): `cli.py` restaurado, walker compartido respetando `.gitignore`, salida compacta en `adoptar --dry-run` con `--detallado`, reconocimiento de `REUSE.toml`, `# norma: allow-fixture`, `contexto` ampliado, equivalencias documentales, `preferencias.json`, puertos dinámicos (`core/puertos.py`), `filter="data"` en `tarfile`, `.gitignore` WAL, SBOM SPDX 2.3 (`SEC-SUP-001/002/003`), fragmentación por niveles (`ADR-0002`) y `NORMA-SEC-001` Fase 1.
- **Fase 4.1 — Automatización `ROADMAP.md`/`CHANGELOG.md`:** implementada en `NORMA/norma/reporting/roadmap_sync.py` y `verificar.py` (`VER-006`). `adoptar` ya inicializa `.norma/project.db` y sus fases canónicas (`roadmap_phases`) automáticamente para que el proyecto nazca listo sin depender de la inicialización perezosa de `roadmap_sync`.

## 4. Nuevas características y hoja de ruta pendiente (NORMA v2)

### 4.1 Arquitectura modular y datos ([ARQUITECTURA.md](ARQUITECTURA.md) / [ADR-0003](DECISIONES/ADR-0003-rediseño-arquitectónico.md))
- **9 bases SQLite independientes** en `datos/{dominio}/*.sqlite` (`norma_catalogo`, `norma_proyectos`, `norma_verificacion`, `norma_evidencias`, `norma_conocimiento`, `norma_generacion`, `norma_auditoria`, `norma_seguridad`, `norma_automatizacion`). Esquemas SQL definidos en `NORMA/esquema/01_normativa.sql` … `09_automatizacion.sql`; integración runtime pendiente.
- **Motor de sincronización centralizado (`norma.msda`):** librería embebida con 6 componentes, planificador DAG (orden topológico + detección de ciclos), *Transactional Outbox* por BD, validación de integridad referencial cross-BD (sin `FK` ni `ATTACH` entre archivos) y control de concurrencia optimista.
- **Identificadores y versionado:** `UUIDv7` (RFC 9562) como `BLOB` de 16 bytes en BD, versionado por registro + SemVer por publicación + *snapshots* reproducibles firmados con hash canónico.
- **Ejecución segura y *offline-first*:** registro cerrado `VERIFICADORES = {id: callable}`, reglas declarativas en BD (nunca código ejecutable), paquetes normativos firmados verificables sin conexión y `norma_auditoria.sqlite` append-only con hash encadenado.

### 4.2 Adopción y sincronización de proyecto
- **Inicialización de `.norma/project.db` en `adoptar`:** implementada (`inicializar-db` en `NORMA/norma/adoptar.py`; respeta `--dry-run`, crea la BD con migraciones y carga las fases canónicas).
- **Sincronización bidireccional `ROADMAP.md` / `CHANGELOG.md`:** consolidar el uso real de `roadmap_tasks` y `roadmap_phases` en `.norma/project.db` junto con el registro `.norma/events.jsonl` (`ADR-0004`).

### 4.3 Seguridad, cadena de suministro y cumplimiento
- **Escaneo de vulnerabilidades offline (`SEC-SUP-004`):** cruce offline implementado en `NORMA/norma/core/sbom_vulns.py` (configurable vía `seguridad.vulns_db` en `.norma/config.json`, sin red ni dependencias externas). Pendiente: cruce con licencias efectivas y sincronización opcional de bases de avisos.
- **Analizadores SBOM adicionales:** ampliar más allá de Python y npm.
- **Matriz ENS medida a medida:** evolucionar [seguridad/matriz_ens.md](seguridad/matriz_ens.md) desde el mapeo por familias al desglose del Anexo II (incluidos refuerzos de categoría ALTA) por proyecto.
- **Catálogo regulatorio España/UE:** poblar con fuentes oficiales y reglas de aplicabilidad explícita (ENS RD 311/2022, Reglamento IA 2024/1689, RGPD/LOPDGDD, CRA, NIS2).
- **Gobernanza técnica de excepciones:** caducidad/reevaluación automática, controles críticos no excepcionables y bloqueo en código de auto-aprobación por agentes.

### 4.4 Ideas incubadas y calidad técnica
- **Sello (integridad, procedencia y atestación `sello/v1`):** Fase 1 implementada en `NORMA/norma/core/sello.py`. Pendiente: procedencia de dependencias externas, reproducibilidad de builds, atestaciones JSON vinculando commits/pruebas/auditorías y puerta `trust verify`; ver [IDEAS/SELLO.md](IDEAS/SELLO.md).
- **Métricas estructurales avanzadas (`ADR-0002`):** acoplamiento, ciclos entre módulos y testabilidad (hoy se miden tamaño, longitud de función, complejidad y duplicación).
- **Baterías de pruebas en 5 dimensiones ([UNIVERSALES/pruebas.md](../UNIVERSALES/pruebas.md)):** sintaxis, funcionalidad, precisión, diseño y **ejecución real** (web con navegador real; scripts Linux desde Windows en WSL/Docker/CI Linux o `NO_VERIFICABLE` explícito).
- **Pendientes técnicos menores ([AUDITORIA_COMPLETA.md](AUDITORIA_COMPLETA.md)):** *(Todos cerrados: `E10`, `S6`, `S7`, `O2` caché transversal `sesion_cache_archivos()` en `walker.py`/`entrega.py`/`adoptar.py`, `O3` índice documental previo en `documentation.py`, `O4` streaming/agrupación en `diagnostico.py` y recuentos MCP sincronizados a 19).*
- **Coherencia documental:** sincronizar recuentos MCP (17 vs 18 herramientas entre [IDEAS/NORMA_API.md](IDEAS/NORMA_API.md), `AGENTS.md` y [ADR-0003](DECISIONES/ADR-0003-rediseño-arquitectónico.md)).

## 5. Documentos relacionados

- [ARQUITECTURA.md](ARQUITECTURA.md)
- [DECISIONES/ADR-0003-rediseño-arquitectónico.md](DECISIONES/ADR-0003-rediseño-arquitectónico.md)
- [DECISIONES/ADR-0004-roadmap-changelog-automatizacion.md](DECISIONES/ADR-0004-roadmap-changelog-automatizacion.md)
- [PLANTILLAS/FICHA_ROADMAP.md](PLANTILLAS/FICHA_ROADMAP.md)
- [IDEAS/NORMA_MEMORIA.md](IDEAS/NORMA_MEMORIA.md)
- [IDEAS/NORMA_API.md](IDEAS/NORMA_API.md)
- [IDEAS/SELLO.md](IDEAS/SELLO.md)
- [seguridad/matriz_ens.md](seguridad/matriz_ens.md)
- [SIVP.md](../SIVP.md)
- [CHECKLIST.md](../CHECKLIST.md)
