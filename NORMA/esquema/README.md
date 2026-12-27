# Esquemas SQL históricos (9 bases)

> **Estado:** **Superados por [ADR-0008](../../docs/DECISIONES/ADR-0008-arquitectura-datos-git-first.md)**.

Estos nueve archivos (`01_normativa.sql`..`09_automatizacion.sql`) corresponden al
diseño inicial de nueve bases SQLite independientes. No son referenciados por el
runtime operativo ni por la suite de pruebas actual.

La arquitectura activa de NORMA (`1.x`) utiliza:
- **Git-First JSON** bajo `.norma/` (`roadmap.json`, `ideas.json`, `adrs.json`,
  `excepciones.json`, `memoria.json`, `bitacora_vibecoding.jsonl`, `config.json`).
- **Dos esferas SQLite** (`norma_global.db` global y `project.db` local por proyecto).

Se conservan únicamente como referencia histórica y trazabilidad arquitectónica.
