# ADR-0004: Automatización determinista roadmap/CHANGELOG desde base de datos

- **Estado:** Propuesta (2026-12-12)
- **Contexto:** NORMA dispone de capa de persistencia (`roadmap_tasks` en SQLite, repositorio `SQLiteRoadmapTaskRepository`, estados `TaskState`: `PENDING`, `IN_PROGRESS`, `BLOCKED`, `COMPLETED`, `CANCELLED`) y generador runtime (`reporting/roadmap.py` con 3 vistas: `OperationalSummary`, `DetailedRoadmap`, `History`). Sin embargo, la sincronización con artefactos de proyecto es manual:
  - `docs/ROADMAP.md` (fases estratégicas, checkboxes) no refleja automáticamente el estado de `roadmap_tasks`
  - `CHANGELOG.md` (Keep a Changelog) no se genera desde tareas `COMPLETED`
  - No hay vistas separadas persistentes de activos vs completados
  - La regla «Roadmap y CHANGELOG.md actualizados» (PROCEDIMIENTOS/publicar.md, CHECKLIST.md) depende de edición manual, no de automatización determinista
- **Principio rector:** NORMA debe automatizar lo decidible (AGENTS.md §11). El modelo no debe decidir qué actualizar; la base de datos debe disparar actualizaciones atómicas.

## Decisión

1. **Motor de eventos en `persistence/`** (Fase 4.1):
   - Append-only event log en `.norma/events.jsonl` (tipo `roadmap.task.changed`, `roadmap.phase.changed`, `release.created`)
   - Listeners/registros en `SQLiteRoadmapTaskRepository.save()` / `update_state()` que emiten eventos tras commit exitoso
   - Sin triggers SQL (portabilidad); lógica en Python, transaccional con la misma conexión

2. **Sincronización bidireccional determinista**:
   - `docs/ROADMAP.md` ← fases/checkboxes mapeados a `roadmap_tasks.phase_id` / `roadmap_tasks.milestone_id` (nuevos campos opcionales en entidad)
   - `CHANGELOG.md` ← entradas `### Añadido`/`### Corregido` generadas desde tareas `COMPLETED` agrupadas por `release_version` (nuevo campo en `RoadmapTask` o tabla `releases`)
   - Escritura atómica: leer plantilla base, inyectar secciones generadas, escribir con LF/UTF-8; idempotente

3. **Vistas separadas persistentes**:
   - `reporting/roadmap.py` ya filtra por `TaskState`; se extiende para exportar dos secciones en `docs/ROADMAP.md`:
     - `## Activos` (PENDING, IN_PROGRESS, BLOCKED)
     - `## Completados` (COMPLETED, CANCELLED) — solo resumen, no checkboxes

4. **Interfaz CLI/MCP** (esquema v1, tipo `roadmap_sync`):
   - `norma roadmap sync --repo . [--check-only]` → exit 0 si sincronizado, 1 si hay deriva
   - MCP tool `roadmap_sync` para agentes
   - Incluido en `norma --modo vibecoding verificar` como check `roadmap-sync`

5. **Mapeo fase ↔ tareas** (configurable en `.norma/config.json`):
   ```json
   "roadmap": {
     "phase_field": "custom_phase_id",
     "milestone_field": "custom_milestone_id",
     "release_field": "release_version"
   }
   ```

## Alternativas consideradas

- **Solo CLI manual `norma roadmap sync`**: no garantiza consistencia tras cada cambio; el modelo olvida invocarlo.
- **Hooks Git (pre-commit)**: acopla a Git, no a transacción de BD; no cubre MCP/CLI sin commit.
- **Generación solo en `publicar`**: tarde; la deriva se detecta en release, no en desarrollo.
- **Triggers SQLite**: no portables; la lógica de mapeo fase↔tarea es de dominio, no de BD.

## Consecuencias

- **Nuevos campos en `RoadmapTask`** (opcionales, migración Fase 4.1):
  - `phase_id: Optional[str]` — p.ej. `F4.1`, `F3`
  - `milestone_id: Optional[str]` — p.ej. `M4.1-automatizacion-roadmap`
  - `release_version: Optional[str]` — p.ej. `0.2.0`
- **Nueva tabla `roadmap_phases`** (opcional): `id`, `name`, `order`, `description` para fases estratégicas persistentes
- **Event log `.norma/events.jsonl`**: trazabilidad completa, base para auditoría y debugging
- **Check `roadmap-sync` en `verificar`**: exit 1 si `docs/ROADMAP.md` o `CHANGELOG.md` no reflejan BD → CI bloquea publicación hasta sincronizar
- **Cero dependencia de modelo**: todo código Python determinista en `persistence/`, `reporting/`, `cli.py`

## Plan de implementación (Fase 4.1)

| Paso | Entregable | Criterio de aceptación |
|---|---|---|
| 1 | Migración BD: `phase_id`, `milestone_id`, `release_version` en `roadmap_tasks`; tabla `roadmap_phases` | `norma --modo vibecoding verificar` pasa migración |
| 2 | Event logger en `persistence/connection.py` / `repositories.py` | `.norma/events.jsonl` append-only tras cada `save`/`update_state` |
| 3 | Generador `docs/ROADMAP.md` desde BD (`reporting/roadmap_sync.py`) | `norma roadmap sync --check-only` exit 0 en repo limpio |
| 4 | Generador `CHANGELOG.md` desde tareas `COMPLETED` agrupadas por `release_version` | Entradas Keep a Changelog idénticas a manual |
| 4 | CLI `norma roadmap sync` + MCP tool | Esquema v1 tipo `roadmap_sync` |
| 5 | Check `roadmap-sync` en `verificar` | Exit 1 si deriva detectada |
| 6 | Tests: `tests/test_roadmap_sync.py` | 100% cobertura ramas principales |

## Referencias

- `docs/ROADMAP.md` ítem «Automatizacion determinista roadmap/CHANGELOG desde base de datos (Fase 4.1)»
- `PROCEDIMIENTOS/publicar.md` L11, `CHECKLIST.md` L13
- `UNIVERSALES/repositorio.md` L17 (distinciones roadmap/CHANGELOG)
- `NORMA/norma/domain/entities.py` `RoadmapTask`, `TaskState`
- `NORMA/norma/persistence/repositories.py` `SQLiteRoadmapTaskRepository`
- `NORMA/norma/reporting/roadmap.py` vistas 1/2/3
