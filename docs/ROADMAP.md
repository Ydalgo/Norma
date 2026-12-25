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

Fase 0 completada. Fase 1 completada. Fase 2 completada (esquema v1, 19 acciones de CLI en 17 comandos, 17 herramientas MCP, API formal, personalizacion, medicion de tokens y `adoptar`). Fase 2.1 completada: seccion `Reglas` restaurada en arquitectura, recuentos sincronizados, `tokens` en MCP y suite de pruebas (27 tests) en el CI. Fase 3 en curso: repositorio publicado en GitHub; preset de licencia por defecto `dual-eupl-agpl-only` (modelo GuarIdA) y licencia unificada en todo el repo a `EUPL-1.2 OR AGPL-3.0-only`; primer proyecto real mergeado (PR #1 de GTM, merge commit `c256269`, CI verde); migracion documental de GTM a las zonas y activacion de `verificar.yml` mergeadas (PR #2 de GTM, merge commit `74ee4b8`). Consolidaciones recientes (`d474d2f`, `c64eb74`): `cli.py` restaurado, walker compartido respetando `.gitignore` y rutas ocultas, salida compacta en `adoptar --dry-run` con `--detallado`, reconocimiento de `REUSE.toml`, `# norma: allow-fixture` auditado, `contexto` ampliado, equivalencias en `auditar documentacion`, modulo de preferencias (`preferencias.json`), puertos dinamicos (`core/puertos.py`), integraciones opcionales de la triada, `TestFactories` aislado, `filter="data"` en `tarfile`, `.gitignore` WAL y ficha `docs/IDEAS/YDALGO_TRUST.md`.

## 4. Ideas planificadas (incubadas en NORMA)

- **Ydalgo Trust (confianza, procedencia e integridad):** evolucionar los controles actuales de SBOM (`SEC-SUP`), workflows y evidencias hacia hashes/firmas de artefactos, procedencia, reproducibilidad y atestaciones verificables bajo `norma/v1`. **No** se abre como repositorio independiente por ahora; ver [IDEAS/YDALGO_TRUST.md](IDEAS/YDALGO_TRUST.md).

## 5. Documentos relacionados

- [PLANTILLAS/FICHA_ROADMAP.md](PLANTILLAS/FICHA_ROADMAP.md)
- [IDEAS/NORMA_MEMORIA.md](IDEAS/NORMA_MEMORIA.md)
- [IDEAS/NORMA_API.md](IDEAS/NORMA_API.md)
- [IDEAS/YDALGO_TRUST.md](IDEAS/YDALGO_TRUST.md)
- [SIVP.md](../SIVP.md)
- [CHECKLIST.md](../CHECKLIST.md)
