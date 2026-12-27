# Roadmap — Acciones pendientes de NORMA

## 1. Propósito y arquitectura documental (JSON-first)

Este documento recoge **únicamente acciones y fases aún pendientes**.
Las fases, hitos y correcciones ya cerradas (`0.1.x`, `1.0.0`, `1.0.1`) se registran en [CHANGELOG.md](../CHANGELOG.md), en [docs/DECISIONES/](DECISIONES/) y en [PLAN_REMEDIACION_AUDITORIA.md](PLAN_REMEDIACION_AUDITORIA.md).

- **Fuente única de verdad (JSON):** toda la gobernanza y memoria viva del proyecto reside en JSON versionable bajo `.norma/` (empezando por [.norma/roadmap.json](../.norma/roadmap.json), ampliado en `F5.3` a ideas, decisiones, excepciones, créditos, componentes y memoria/bitácora de vibecoding sanitizada).
- **Markdown autogenerado (vista humana):** los `.md` (`docs/ROADMAP.md`, `docs/IDEAS/`, bloques de `CHANGELOG.md`, `docs/DECISIONES/README.md`, `docs/seguridad/excepciones.md`, métricas en `README.md`/`INDICE.md` y `DOCUMENTO_TECNICO_LOCAL.md`) se generan automáticamente desde el JSON **bajo demanda o al publicar/commitear**.
- **Regla de limpieza:** cuando una tarea pasa a `COMPLETED` con `release_version`, desaparece de este roadmap y pasa a `CHANGELOG.md` y a la memoria histórica del proyecto.


## 3. Criterios de aceptación y orden de ejecución (Fase 5 — `1.x`)

Orden de ejecución por impacto, precisión y dependencias técnicas:
**`F5.1` → `F5.2` → `F5.3` → `F5.4` → `F5.5` → `F5.6`**.

| Subfase | Foco | Tareas | Criterio de aceptación verificable |
|---|---|---|---|
| **`F5.1`** | **Salidas precisas y concisas** | `TSK-F51-01`..`03` | Errores ordenados siempre antes que advertencias (ningún error puede ocultarse en un recorte); `--detalle minimo` emite `incidencias: []` + `run_id` si `ok: true`, solo errores + `errores_omitidos` + `run_id` si `ok: false`, y preserva campos accionables en `preflight`/`contexto`/`cambios`/`estado`/`doctor`/`resultados`; MCP ofrece perfil compacto de 6 capacidades. |
| **`F5.2`** | **NORMA cumple NORMA al 100 %** | `TSK-F52-01`..`03` | `norma sello verificar --repo .` devuelve `ok: true` (`SEL-002` cerrado); `norma auditar seguridad --repo .` devuelve `0 fallidos, 0 advertencias`; drenaje progresivo y medible del baseline arquitectónico. |
| **`F5.3`** | **JSON-first, `.md` autogenerado y memoria de vibecoding** | `TSK-F53-01`..`04` | Fuente declarativa JSON unificada en `.norma/` + `norma documentar render` (bajo demanda y en publicación, sin depender de SQLite); `norma idea`/`adr`/`excepcion` con propagación en cascada; bitácora estructurada de vibecoding y memoria del proyecto (apps, proveedor/modelo, prompts sanitizados, operaciones y decisiones, exigida en `UNIVERSALES/trazabilidad.md` e `ia.md`); `publicar_norma.py` con pre-gate, render, versionado, SBOM, sello, integridad BD/cadena SHA-256, `gtm_ship`, reinstalación e integraciones. |
| **`F5.4`** | **Personalización y adopción unificadas** | `TSK-F54-01`..`04` | Esquema único + `norma config validar\|fijar` para `.norma/config.json` y `preferencias.json` (bloqueando rebaja de controles inmutables); `docs/PERSONALIZACION.md` completa y enlazada; perfiles (`estricto`/`estandar`/`legacy`) y reglas locales en `.norma/reglas/`; `norma adoptar` genera `.norma/roadmap.json`, baseline, sello, SBOM, `DOCUMENTO_TECNICO_LOCAL.md`, memoria JSON, workflow CI, SPDX multilenguaje y sin acoplar fases propias de NORMA. |
| **`F5.5`** | **Aceleradores opcionales `pip` y verificadores faltantes** | `TSK-F55-01`..`04` | Extras opcionales `[fast]`, `[ast]`, `[dev]`, `[security]` en `NORMA/pyproject.toml` con núcleo 100 % stdlib offline; `tree-sitter` AST multilenguaje; verificadores deterministas de Docker, SQL, Shell, TLS/CORS, PII, impacto documental y coherencia `CREDITS`/`REUSE`/`NOTICE`; `pytest-xdist` (< 25 s), `uv`, `orjson`/`pathspec`, caché incremental, SQLite FTS5, `pip-audit` y `ruff`. |
| **`F5.6`** | **Saneamiento integral y memoria consolidada** | `TSK-F56-01`..`02` | Repositorio limpio dejando solo lo versionado y vigente (retiro/archivo de `NORMA/esquema/01..09.sql`, paquetes v2 sin llamadores según `ADR-0006`, experimentos históricos y plantillas duplicadas), con constancia íntegra de lo acontecido en la memoria JSON y auditoría final en verde. |

## 4. Documentos relacionados

- [CHANGELOG.md](../CHANGELOG.md) — histórico consolidado de versiones y fases completadas
- [PLAN_REMEDIACION_AUDITORIA.md](PLAN_REMEDIACION_AUDITORIA.md) — cierre de `AUD-001`..`AUD-011`
- [DECISIONES/ADR-0006-convergencia-v1-v2.md](DECISIONES/ADR-0006-convergencia-v1-v2.md)
- [DECISIONES/ADR-0007-motor-flujos-y-detalle.md](DECISIONES/ADR-0007-motor-flujos-y-detalle.md)
- [DECISIONES/ADR-0008-arquitectura-datos-git-first.md](DECISIONES/ADR-0008-arquitectura-datos-git-first.md)
- [seguridad/matriz_ens.md](seguridad/matriz_ens.md)
- [CHECKLIST.md](../CHECKLIST.md)


<!-- NORMA:AUTO:START -->
## 2. Fases

### Fase 5.2 - NORMA cumple NORMA al 100% (Dogfooding estricto)
>Cierre de SEL-002 (.norma/sello.json), cero advertencias en auditar seguridad y drenaje progresivo de advertencias congeladas en baseline

- [ ] Reducir progresivamente y por riesgo las advertencias legacy congeladas en .norma/baseline_arquitectura.json (MEDIA) [phase: F5.2]

### Fase 5.4 - Personalizacion unificada, validada y documentada
>Esquema unico validado para .norma/config.json y preferencias.json, guia completa docs/PERSONALIZACION.md, perfiles de exigencia y reglas locales de proyecto

- [ ] Actualizar norma adoptar para proyectos ya empezados: crear .norma/roadmap.json, baseline_arquitectura.json, sello.json, sbom.spdx.json, DOCUMENTO_TECNICO_LOCAL.md, memoria JSON, workflow CI, cabeceras SPDX multilenguaje y desacoplar ensure_phases_in_db() de las fases propias de NORMA (ALTA) [phase: F5.4]

### Fase 5.6 - Saneamiento final del repositorio y memoria consolidada
>Limpieza integral dejando solo lo versionado y vigente (retiro/archivo de esquemas 01..09.sql, paquetes v2 sin uso, experimentos y plantillas duplicadas) registrando toda la historia y decisiones en la memoria JSON del proyecto

- [ ] Limpieza integral del repositorio dejando solo lo versionado y vigente (retiro/archivo de NORMA/esquema/01..09.sql, paquetes v2 sin llamadores segun ADR-0006, experimentos historicos y plantillas duplicadas) con constancia completa en la memoria JSON (ALTA) [phase: F5.6]
- [ ] Auditoria final de cierre 1.x sobre el repositorio saneado (0 fallidos y 0 advertencias evitables en todos los gates + exportacion completa de memoria e historia del proyecto desde JSON) (ALTA) [phase: F5.6]

## Activos

- [ ] Actualizar norma adoptar para proyectos ya empezados: crear .norma/roadmap.json, baseline_arquitectura.json, sello.json, sbom.spdx.json, DOCUMENTO_TECNICO_LOCAL.md, memoria JSON, workflow CI, cabeceras SPDX multilenguaje y desacoplar ensure_phases_in_db() de las fases propias de NORMA (ALTA) [phase: F5.4]
- [ ] Reducir progresivamente y por riesgo las advertencias legacy congeladas en .norma/baseline_arquitectura.json (MEDIA) [phase: F5.2]
- [ ] Limpieza integral del repositorio dejando solo lo versionado y vigente (retiro/archivo de NORMA/esquema/01..09.sql, paquetes v2 sin llamadores segun ADR-0006, experimentos historicos y plantillas duplicadas) con constancia completa en la memoria JSON (ALTA) [phase: F5.6]
- [ ] Auditoria final de cierre 1.x sobre el repositorio saneado (0 fallidos y 0 advertencias evitables en todos los gates + exportacion completa de memoria e historia del proyecto desde JSON) (ALTA) [phase: F5.6]

<!-- NORMA:AUTO:END -->