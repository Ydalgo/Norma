# Ficha de Fase — Roadmap

## 1. Identificación

- **Nombre:** Automatización determinista roadmap/CHANGELOG desde base de datos
- **Identificador:** F4.1
- **Fecha de inicio:** 2026-12-12
- **Fecha de cierre:**
- **Estado:** Planificada
- **Prioridad:** Alta

## 2. Objetivo

- **Objetivo principal:** Eliminar la edición manual de `docs/ROADMAP.md` y `CHANGELOG.md` mediante sincronización automática, determinista y transaccional desde la base de datos (`roadmap_tasks` SQLite) tras cada cambio de estado de tarea o fase.
- **Objetivos secundarios:**
  - Vistas separadas persistentes: activos vs completados en `docs/ROADMAP.md`
  - Event log append-only (`.norma/events.jsonl`) para trazabilidad completa
  - Check `roadmap-sync` en `verificar` que bloquea CI si hay deriva
  - CLI `norma roadmap sync` y herramienta MCP (esquema v1)

## 3. Alcance

- **Dentro de alcance:**
  - Migración BD: campos `phase_id`, `milestone_id`, `release_version` en `roadmap_tasks`; tabla `roadmap_phases`
  - Event logger en `persistence/` (save/update_state → append `.norma/events.jsonl`)
  - Generador `docs/ROADMAP.md` desde BD (fases ↔ tareas, checkboxes actualizados, secciones Activos/Completados)
  - Generador `CHANGELOG.md` desde tareas `COMPLETED` agrupadas por `release_version` (Keep a Changelog)
  - CLI `norma roadmap sync [--check-only]` + MCP tool `roadmap_sync` (tipo `roadmap_sync`, esquema v1)
  - Check `roadmap-sync` integrado en `norma --modo vibecoding verificar`
  - Tests `tests/test_roadmap_sync.py` (cobertura 100% ramas principales)
  - ADR-0004 documentando la decisión

- **Fuera de alcance:**
  - UI gráfica / web para roadmap
  - Notificaciones push / webhooks externos
  - Migración de roadmaps existentes de otros proyectos (solo NORMA dogfooding)
  - Integración con GitHub Projects / Jira / etc.

## 4. Decisiones

- **ADRs asociadas:** ADR-0004 (esta ficha)
- **Principio:** determinista, sin modelo, transaccional con BD, append-only events

## 5. Criterios de aceptación

1. Tras `RoadmapTask.complete()` con `release_version="0.2.0"`:
   - `docs/ROADMAP.md` muestra la tarea en sección `## Completados` (no checkbox)
   - `CHANGELOG.md` tiene entrada bajo `## [0.2.0] - YYYY-MM-DD` en `### Corregido`/`### Añadido` según tipo
2. `norma roadmap sync --check-only` exit 0 ⇔ artefactos reflejan BD exactamente
3. `norma --modo vibecoding verificar` incluye check `roadmap-sync`; exit 1 si deriva
4. `.norma/events.jsonl` tiene entrada `roadmap.task.changed` por cada transición de estado
5. Tests cubren: creación tarea → fase → completado → release → sync → verificación

## 6. Entregables

- Migración SQL + script Python (`persistence/migrations/000X_roadmap_phase_release.py`)
- `norma/persistence/events.py` (event logger append-only)
- `norma/reporting/roadmap_sync.py` (generador dual ROADMAP.md + CHANGELOG.md)
- `norma/cli.py` comando `roadmap sync`
- `norma/mcp/server.py` tool `roadmap_sync`
- `tests/test_roadmap_sync.py`
- `docs/DECISIONES/ADR-0004-roadmap-changelog-automatizacion.md`
- Actualización `docs/ROADMAP.md` (checkbox `[x]` en F4.1)

## 7. Dependencias y riesgos

- **Dependencias:** Fase 4 completada (BD, repositorio, entidades, reporting, CLI, MCP, esquema v1, verificar)
- **Riesgos:**
  - Conflictos de edición concurrente (mitigado: BD es fuente única; `sync` es idempotente y atómico)
  - Pérdida de formato manual en CHANGELOG (mitigado: plantilla base + secciones inyectadas; secciones manuales preservadas con marcadores `<!-- NORMA:AUTO:START -->`/`<!-- NORMA:AUTO:END -->`)
  - Rendimiento event log (mitigado: append-only JSONL, rotación por `memoria.max_runs` existente)

## 8. Estado final y próxima acción

- **Estado:** Planificada
- **Próxima acción:** Crear migración BD (paso 1) y event logger (paso 2) en rama `feat/F4.1-roadmap-sync`
