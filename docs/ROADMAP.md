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

- [x] AGENTS.md + INDICE.md + 4 niveles normativos (ALTA) [phase: F0] [milestone: MS-F0-BASE] [release: 0.1.0] (COMPLETED)

### Fase 1 - Contenido semilla
>Contenido semilla: normas universales, tecnologias, procedimientos, criterios de verificacion

- [x] Normas universales, tecnologías, procedimientos, criterios verificación (ALTA) [phase: F1] [milestone: MS-F1-CONTENT] [release: 0.1.0] (COMPLETED)

### Fase 2 - Funciones de normas
>Funciones de normas: esquema v1, 19 acciones CLI, 17 herramientas MCP, API formal, personalizacion, adoptar

- [x] Esquema v1 + 19 acciones CLI + 17 herramientas MCP + API formal + adoptar (ALTA) [phase: F2] [milestone: MS-F2-CLI] [release: 0.1.0] (COMPLETED)

### Fase 2.1 - Coherencia y pruebas
>Coherencia y pruebas: seccion Reglas, recuentos sincronizados, tokens en MCP, suite 27 tests en CI

- [x] Sección Reglas restaurada + recuentos sincronizados + tokens en MCP + suite 27 tests CI (MEDIA) [phase: F2.1] [milestone: MS-F2.1-TESTS] [release: 0.1.0] (COMPLETED)

### Fase 3 - Adopcion
>Adopcion: repositorio publico, DCO, PQC, licencia/estructura, adoptar, primer proyecto real (GTM)

- [x] Repositorio público GitHub + DCO (ALTA) [phase: F3] [milestone: MS-F3-REPO] [release: 0.1.0] (COMPLETED)
- [x] Licencia dual EUPL-1.2 / AGPL-3.0 (preset dual-eupl-agpl-only) (ALTA) [phase: F3] [milestone: MS-F3-LIC] [release: 0.1.0] (COMPLETED)
- [x] Primer proyecto real: GitHub Token Manager (GTM) (ALTA) [phase: F3] [milestone: MS-F3-GTM] [release: 0.1.0] (COMPLETED)
- [ ] Versiones por proyecto + config en todas las acciones (MEDIA) [phase: F3] [milestone: MS-F3-VERS] [release: 0.2.0] (IN_PROGRESS)
- [ ] Validación completa con evidencias (MEDIA) [phase: F3] [milestone: MS-F3-EVID] [release: 0.2.0]

### Fase 4 - Consolidacion
>Consolidacion: baterias genericas, verificar real, SBOM/SEC-SUP, controles v2, fragmentacion niveles, auditoria seguridad, renombrar, limite ficheros, NORMA-SEC-001

- [ ] Baterías genéricas (DATOS, DESPLIEGUE, INTEGRACION, RENDIMIENTO, CUMPLIMIENTO) (ALTA) [phase: F4] [milestone: MS-F4-BATTERIES] [release: 0.3.0]
- [ ] Auditoría seguridad refinada (patrones reales, exclusiones, PQC) (ALTA) [phase: F4] [milestone: MS-F4-SEC] [release: 0.3.0]
- [ ] Controles v2: duplicación constantes, afirmaciones, límite ficheros (ALTA) [phase: F4] [milestone: MS-F4-CONTROLS] [release: 0.3.0]

### Fase 4.1 - Automatizacion roadmap/CHANGELOG
>Automatizacion determinista roadmap/CHANGELOG desde BD: fases<->tareas, tasks COMPLETED->releases, vistas activos/completados, event log, CLI/MCP sync, check en verificar

- [x] Implementar MSDA EventStore y RuleEngine (ALTA) [phase: F4.1] [milestone: MS-F4.1-CORE] [release: 0.2.0] (COMPLETED)
- [x] Implementar MSDA Planificador y ActionExecutor (ALTA) [phase: F4.1] [milestone: MS-F4.1-CORE] [release: 0.2.0] (COMPLETED)
- [x] Implementar MSDA GestorRecuperacion y ValidadorConsistencia (ALTA) [phase: F4.1] [milestone: MS-F4.1-CORE] [release: 0.2.0] (COMPLETED)
- [x] Implementar Transactional Outbox por BD (MEDIA) [phase: F4.1] [milestone: MS-F4.1-OUTBOX] [release: 0.2.0] (COMPLETED)
- [x] Verificadores allowlist (VERIFICADORES_AUTORIZADOS) (MEDIA) [phase: F4.1] [milestone: MS-F4.1-VERIF] [release: 0.2.0] (COMPLETED)
- [x] Automatizaciones declarativas (JSONLogic + DAG + versionado) (ALTA) [phase: F4.1] [milestone: MS-F4.1-AUTOM] [release: 0.2.0] (COMPLETED)
- [x] Generador docs/ROADMAP.md desde BD (CLI + MCP) (ALTA) [phase: F4.1] [milestone: MS-F4.1-SYNC] [release: 0.2.0] (COMPLETED)
- [x] Generador CHANGELOG.md desde tareas COMPLETED (MEDIA) [phase: F4.1] [milestone: MS-F4.1-SYNC] [release: 0.2.0] (COMPLETED)
- [x] Tests roadmap_sync (10 passed, 5 skipped Windows) (MEDIA) [phase: F4.1] [milestone: MS-F4.1-TEST] [release: 0.2.0] (COMPLETED)
- [x] Auditorías documentación y seguridad OK (ALTA) [phase: F4.1] [milestone: MS-F4.1-AUDIT] [release: 0.2.0] (COMPLETED)
- [x] Corrección sintaxis executor.py (_notificar_proyectos) (BAJA) [phase: F4.1] [milestone: MS-F4.1-FIX] [release: 0.2.0] (COMPLETED)

## Activos

- [ ] Baterías genéricas (DATOS, DESPLIEGUE, INTEGRACION, RENDIMIENTO, CUMPLIMIENTO) (ALTA) [phase: F4] [milestone: MS-F4-BATTERIES] [release: 0.3.0]
- [ ] Auditoría seguridad refinada (patrones reales, exclusiones, PQC) (ALTA) [phase: F4] [milestone: MS-F4-SEC] [release: 0.3.0]
- [ ] Controles v2: duplicación constantes, afirmaciones, límite ficheros (ALTA) [phase: F4] [milestone: MS-F4-CONTROLS] [release: 0.3.0]
- [ ] Versiones por proyecto + config en todas las acciones (MEDIA) [phase: F3] [milestone: MS-F3-VERS] [release: 0.2.0] (IN_PROGRESS)
- [ ] Validación completa con evidencias (MEDIA) [phase: F3] [milestone: MS-F3-EVID] [release: 0.2.0]

## Completados

- [x] Corrección sintaxis executor.py (_notificar_proyectos) (BAJA) [phase: F4.1] [milestone: MS-F4.1-FIX] [release: 0.2.0]
- [x] Auditorías documentación y seguridad OK (ALTA) [phase: F4.1] [milestone: MS-F4.1-AUDIT] [release: 0.2.0]
- [x] Tests roadmap_sync (10 passed, 5 skipped Windows) (MEDIA) [phase: F4.1] [milestone: MS-F4.1-TEST] [release: 0.2.0]
- [x] Generador CHANGELOG.md desde tareas COMPLETED (MEDIA) [phase: F4.1] [milestone: MS-F4.1-SYNC] [release: 0.2.0]
- [x] Generador docs/ROADMAP.md desde BD (CLI + MCP) (ALTA) [phase: F4.1] [milestone: MS-F4.1-SYNC] [release: 0.2.0]
- [x] Automatizaciones declarativas (JSONLogic + DAG + versionado) (ALTA) [phase: F4.1] [milestone: MS-F4.1-AUTOM] [release: 0.2.0]
- [x] Verificadores allowlist (VERIFICADORES_AUTORIZADOS) (MEDIA) [phase: F4.1] [milestone: MS-F4.1-VERIF] [release: 0.2.0]
- [x] Implementar Transactional Outbox por BD (MEDIA) [phase: F4.1] [milestone: MS-F4.1-OUTBOX] [release: 0.2.0]
- [x] Implementar MSDA GestorRecuperacion y ValidadorConsistencia (ALTA) [phase: F4.1] [milestone: MS-F4.1-CORE] [release: 0.2.0]
- [x] Implementar MSDA Planificador y ActionExecutor (ALTA) [phase: F4.1] [milestone: MS-F4.1-CORE] [release: 0.2.0]
- [x] Implementar MSDA EventStore y RuleEngine (ALTA) [phase: F4.1] [milestone: MS-F4.1-CORE] [release: 0.2.0]
- [x] Primer proyecto real: GitHub Token Manager (GTM) (ALTA) [phase: F3] [milestone: MS-F3-GTM] [release: 0.1.0]
- [x] Sección Reglas restaurada + recuentos sincronizados + tokens en MCP + suite 27 tests CI (MEDIA) [phase: F2.1] [milestone: MS-F2.1-TESTS] [release: 0.1.0]
- [x] Licencia dual EUPL-1.2 / AGPL-3.0 (preset dual-eupl-agpl-only) (ALTA) [phase: F3] [milestone: MS-F3-LIC] [release: 0.1.0]
- [x] Repositorio público GitHub + DCO (ALTA) [phase: F3] [milestone: MS-F3-REPO] [release: 0.1.0]
- [x] Esquema v1 + 19 acciones CLI + 17 herramientas MCP + API formal + adoptar (ALTA) [phase: F2] [milestone: MS-F2-CLI] [release: 0.1.0]
- [x] Normas universales, tecnologías, procedimientos, criterios verificación (ALTA) [phase: F1] [milestone: MS-F1-CONTENT] [release: 0.1.0]
- [x] AGENTS.md + INDICE.md + 4 niveles normativos (ALTA) [phase: F0] [milestone: MS-F0-BASE] [release: 0.1.0]

<!-- NORMA:AUTO:END -->

## 3. Estado actual

Fase 0 completada. Fase 1 completada. Fase 2 completada (esquema v1, 19 acciones de CLI en 17 comandos, 17 herramientas MCP, API formal, personalizacion, medicion de tokens y `adoptar`). Fase 2.1 completada: seccion `Reglas` restaurada en arquitectura, recuentos sincronizados, `tokens` en MCP y suite de pruebas (27 tests) en el CI. Fase 3 en curso: repositorio publicado en GitHub; preset de licencia por defecto `dual-eupl-agpl-only` (modelo GuarIdA); primer proyecto real mergeado (PR #1 de GTM, merge commit `c256269`, CI verde); migracion documental de GTM a las zonas y activacion de `verificar.yml` mergeadas (PR #2 de GTM, merge commit `74ee4b8`); pendientes versiones por proyecto, config en todas las acciones, memoria de runs y validacion completa con evidencias.

## 4. Documentos relacionados

- [PLANTILLAS/FICHA_ROADMAP.md](PLANTILLAS/FICHA_ROADMAP.md)
- [IDEAS/NORMA_MEMORIA.md](IDEAS/NORMA_MEMORIA.md)
- [IDEAS/NORMA_API.md](IDEAS/NORMA_API.md)
- [SIVP.md](../SIVP.md)
- [CHECKLIST.md](../CHECKLIST.md)
