# ADR-0006: Estrategia de convergencia entre runtime v1 y paquetes v2

- **Estado:** Aceptada (2026-12-27)
- **Relacionada con:** ADR-0003 (rediseño arquitectónico), ADR-0004 (roadmap/CHANGELOG), ADR-0005 (modularidad idiomática)
- **Contexto:** La auditoría de código sobre `NORMA/norma/` (`129` archivos, `36.244` líneas) confirmó que aproximadamente el **42 %** del código está conectado directamente al runtime CLI/MCP (`analyzers`, `core`, `generadores`, `runners`, `reporting/roadmap_sync.py`), mientras que alrededor del **58 % (~21.000 L)** corresponde a paquetes v2 todavía aislados o con conexión parcial (`catalog`, `domain`, `evaluation`, `msda`, `persistence`, `retrieval`, `storage`, `updater`). Además existen dos implementaciones paralelas de actualización normativa (`core/actualizador_normativo.py` conectado a `norma normativa` y el paquete `updater/` sin exposición CLI/MCP) y dos modelos de persistencia (2 BD en `persistence/connection.py` frente a 9 esquemas SQL en `NORMA/esquema/`).

## Decisión

1. **Mantener `norma/v1` como contrato estable:** no se rompe ninguna interfaz CLI ni MCP existente ni se expone en CLI/MCP ningún paquete v2 sin pruebas de contrato `norma/v1` y validación de seguridad.
2. **Clasificación explícita de paquetes v2:**
   - **Conectar por fases (aportan valor directo):**
     - `catalog` + `evaluation` + `reporting` → exponer gradualmente `norma evaluar` (cumplimiento basado en evidencias) y vistas de roadmap runtime.
     - `persistence` + `storage` → fuente única de estado local (`.norma/project.db`), alineada progresivamente con los esquemas de `NORMA/esquema/` cuando exista caso de uso real.
     - `retrieval` → mantener como librería opcional de consulta híbrida hasta que exista un comando/herramienta CLI/MCP concreto que la consuma.
   - **Consolidar (`P2-2`):**
     - **`core/actualizador_normativo.py`** es la fuente activa de `norma normativa`.
     - **`updater/`** (1.853 L) no se expone de forma paralela: sus utilidades reutilizables (p. ej. `diff.py` y conectores) se integrarán progresivamente bajo `norma normativa`, retirando duplicaciones una vez cubiertas por pruebas.
   - **En replanteamiento arquitectónico (`P2-3` — actualizado 2026-12-27):**
     - La estrategia original de fragmentar la persistencia en **9 bases SQLite + `msda/`** (*Transactional Outbox* entre 9 ficheros) pasa de «diferida» a **«en replanteamiento arquitectónico»**: hoy 2–3 BD locales (`GlobalDatabase`, `ProjectDatabase`, `EphemeralDatabase`), fuentes JSON declarativas versionables (`.norma/roadmap.json`) y el motor DAG en proceso (`core/flujos.py`, [ADR-0007](ADR-0007-motor-flujos-y-detalle.md)) cubren las necesidades reales con mucho menor coste operativo. Antes de activar `msda/`, se evaluarán alternativas más simples (esquemas particionados en una única BD de proyecto o proyecciones derivadas desde JSON).
     - Se **desestima `AUD-011`** (partición masiva de archivos >650 L solo por número de líneas): cualquier futura división debe responder a un cambio funcional o de acoplamiento real ([ADR-0005](ADR-0005-modularidad-idiomatica-por-lenguaje.md)).
3. **Prioridad de calidad antes de conectar:**
   - Ningún paquete v2 se expone en CLI/MCP con errores `F821`/`E722`/`DTZ003` (cerrados en `P0-3` y `AUD-007`), sin cobertura de pruebas y sin respetar `DEV-LANG-PY`.
4. **Frontera congelada para paquetes sin llamadores (`AUD-007`, actualizado 2026-12-27):**
   - El análisis estático sobre `NORMA/norma/` (`135` archivos) confirma que `msda/`, `updater/`, `retrieval/`, `catalog/` y `storage/` tienen **0 llamadores desde CLI/MCP/runners/analyzers/core**.
   - Se congela la adición de nuevas funcionalidades en esos 5 paquetes mientras permanezcan desconectados del runtime; cualquier capacidad nueva se construye sobre el motor activo (`core/flujos.py`, `core/actualizador_normativo.py`, `core/runs.py`) o promoviendo módulos concretos con contrato `norma/v1` verificado.

## Alternativas consideradas

- **Conectar todos los paquetes v2 de golpe:** descartada porque introduce una gran superficie de riesgo sin casos de uso verificados y rompe la estabilidad del contrato `norma/v1`.
- **Eliminar todos los paquetes v2 ahora:** descartada porque contienen modelos, motores de aplicabilidad, cálculo de criticidad, *diffs* y pruebas útiles ya verificados (`476` tests en verde).

## Consecuencias

- La evolución hacia NORMA v2 se ejecuta mediante **puentes incrementales y reversibles**, exponiendo cada capacidad solo cuando tiene contrato `norma/v1`, pruebas y documentación sincronizada.
- Se evita la duplicación de actualizadores normativos y la confusión entre capacidades operativas y capacidades planificadas.

## Documentos relacionados

- [docs/ROADMAP.md](../ROADMAP.md)
- [docs/ARQUITECTURA.md](../ARQUITECTURA.md)
- [docs/ARQUITECTURA_MSDA.md](../ARQUITECTURA_MSDA.md)
- [ADR-0003-rediseño-arquitectónico.md](ADR-0003-rediseño-arquitectónico.md)
- [ADR-0005-modularidad-idiomatica-por-lenguaje.md](ADR-0005-modularidad-idiomatica-por-lenguaje.md)
