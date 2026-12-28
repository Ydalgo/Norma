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

### Fase 6 — Skills gobernadas, admisión segura, flujo de ingeniería y arquitectura auditable (`1.x`)

Orden de ejecución por seguridad, dependencias técnicas y valor operativo:
**`F6.1` → `F6.2` → `F6.3` → `F6.4`**.

| Subfase | Foco | Tareas | Criterio de aceptación verificable |
|---|---|---|---|
| **`F6.1`** | **Seguridad de admisión de skills y MCP** *(Snyk Agent Scan, Trail of Bits, OWASP, OpenSSF)* | `TSK-F61-01`..`03` | `analyzers/admision_skills.py` evalúa el gate estático/política `ADM-001`..`007` offline sobre `SKILL.md` (`modo_estricto=True`) y esquemas MCP sin ejecutar código no confiado, con puerto opcional para **AntiFugas** (sin acoplamiento); `aprobar_skill_externa` y `promover_skill_global` bloqueadas para agentes en `core/politicas.py` (`POL-001`); pruebas unitarias en verde. |
| **`F6.2`** | **Catálogo gobernado de 3 niveles** *(`agentskills.io`, Anthropic/OpenAI, Awesome)* | `TSK-F62-01`..`03` | `core/skills_catalogo.py` valida frontmatter YAML (stdlib), SemVer, licencia SPDX y SHA-256; `.norma/skills_catalogo.json` único con doble eje (`ambito`: `universal`/`especializada`/`proyecto`; confianza: `oficial`/`curada`/`cuarentena`), matriz multi-agente y sin duplicar normas existentes (skills solo como capa de activación); divulgación progresiva en `preflight` y acceso en las 6 capacidades MCP compactas. |
| **`F6.3`** | **Flujo de ingeniería y verificación de pruebas** *(Superpowers + JOVD83)* | `TSK-F63-01`..`03` | Puertas `diseno`/`plan`/`tdd`/`revision` en `preflight` solo para tareas no `fast_path`; flujo `ingenieria` con operadores cerrados en `core/flujos.py` y aviso `ENT-PRE-001` en `entrega`; controles `PRU-001`..`004` y budget opcional de rendimiento seguro. |
| **`F6.4`** | **Arquitectura auditable y `ADR-0009`** *(Archify + ecosistema 5 proyectos)* | `TSK-F64-01`..`03` | `ADR-0009` publicado con el contrato de interoperabilidad desacoplada entre **NORMA**, **GuarIdA**, **GTM**, **GT** y **AntiFugas**; diagramas deterministas Mermaid y HTML+SVG inline (cero JS externo) generados desde el grafo real de `auditor.py`, `flujos.py` y `tools.py`; detección de deriva `DOC-ARQ-001` en `auditar documentacion`. |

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

### Fase 6.1 - Seguridad de admision de skills y servidores MCP externos
>Gate estatico/politica ADM-001..007 offline sobre SKILL.md (modo estricto) y esquemas MCP, referencias de seguridad (Snyk Agent Scan, Trail of Bits, OWASP, OpenSSF Scorecard), puerto opcional para AntiFugas (sin acoplamiento) y frontera humana en core/politicas.py

- [ ] Crear analyzers/admision_skills.py con gate estatico offline ADM-001..007 sobre SKILL.md (modo_estricto=True), scripts/, references/ y assets/ reutilizando security.py y security_ia.py, con puerto opcional para delegar escaneo profundo a AntiFugas sin acoplamiento (CRITICA) [phase: F6.1]
- [ ] Implementar inspeccion estatica offline de esquemas JSON de servidores MCP externos (name, description, inputSchema) con reglas ADM-002/003/004 sin ejecutar codigo no confiado ni requerir cloud (ALTA) [phase: F6.1]
- [ ] Ampliar ACCIONES_SOLO_HUMANO en core/politicas.py con aprobar_skill_externa y promover_skill_global, emitiendo veredicto determinista (rechazada, cuarentena, apta_para_aprobacion) con pruebas unitarias (ALTA) [phase: F6.1]

### Fase 6.2 - Catalogo gobernado de skills de 3 niveles
>Catalogo unico .norma/skills_catalogo.json (agentskills.io, Anthropic/OpenAI, Awesome) con doble eje (ambito: universal/especializada/proyecto y confianza: oficial/curada/cuarentena), version, licencia SPDX, SHA-256, compatibilidad multi-agente y regla de no duplicar normas existentes

- [ ] Crear core/skills_catalogo.py con parser stdlib estricto del frontmatter YAML de SKILL.md (agentskills.io), validacion SemVer/SPDX y digest SHA-256 reutilizando core/sello.py (ALTA) [phase: F6.2]
- [ ] Definir .norma/skills_catalogo.json unico con doble eje (ambito: universal/especializada/proyecto; confianza: oficial/nucleo, curada/equipo, externa/cuarentena), ciclo de vida, compatibilidad multi-agente y principio de skills como capa de activacion sin duplicar normas existentes (ALTA) [phase: F6.2]
- [ ] Integrar divulgacion progresiva Nivel 1 del catalogo en core/preflight.py y exponer consulta/auditoria dentro de las 6 capacidades MCP compactas (norma_inspeccionar skills, norma_auditar skills) (MEDIA) [phase: F6.2]

### Fase 6.3 - Flujo de ingenieria disciplinado y verificacion de pruebas
>Secuencia brainstorming/diseno -> plan -> TDD -> revision (Superpowers) para tareas no fast_path, mas revision determinista de calidad de pruebas PRU-001..004 y budget de rendimiento seguro (JOVD83)

- [ ] Incorporar puertas de fase (diseno, plan, tdd, revision) en core/preflight.py para tareas no fast_path (normal/critico), manteniendo via rapida sin friccion para cambios triviales (ALTA) [phase: F6.3]
- [ ] Anadir flujo ingenieria y operadores cerrados (tiene_plan_activo, hay_tests_nuevos_o_modificados) en core/flujos.py, mas aviso ENT-PRE-001 en runners/entrega.py si falta preflight previo en .norma/runs.jsonl (ALTA) [phase: F6.3]
- [ ] Implementar revision determinista de calidad de pruebas PRU-001..004 (aserciones reales, casos negativos, oraculos no tautologicos, trazabilidad requisito-prueba) y budget opcional de rendimiento seguro (ALTA) [phase: F6.3]

### Fase 6.4 - Documentacion de arquitectura auditable y ADR-0009
>ADR-0009 con contrato de interoperabilidad desacoplada entre los 5 proyectos (NORMA, GuarIdA, GTM, GT, AntiFugas) y generacion determinista de diagramas Mermaid/SVG inline respaldados por codigo real (Archify) con deteccion de deriva DOC-ARQ-001

- [ ] Redactar docs/DECISIONES/ADR-0009-skills-admision-y-flujo-ingenieria.md formalizando skills_catalogo.json, ADM-001..007, flujo ingenieria, PRU-001..004, mapas auditables y el contrato de interoperabilidad desacoplada entre NORMA, GuarIdA, GTM, GT y AntiFugas (MEDIA) [phase: F6.4]
- [ ] Generar diagramas deterministas Mermaid y HTML autocontenido con SVG inline (cero JS externo) desde el grafo real de auditor.py, los DAG de flujos.py y las 6 capacidades MCP de tools.py (MEDIA) [phase: F6.4]
- [ ] Anadir deteccion de deriva documental de arquitectura (DOC-ARQ-001) en analyzers/documentation.py comparando hash del grafo real y resumen visual de impacto por diff en norma documentar (MEDIA) [phase: F6.4]

## Activos

- [ ] Crear analyzers/admision_skills.py con gate estatico offline ADM-001..007 sobre SKILL.md (modo_estricto=True), scripts/, references/ y assets/ reutilizando security.py y security_ia.py, con puerto opcional para delegar escaneo profundo a AntiFugas sin acoplamiento (CRITICA) [phase: F6.1]
- [ ] Implementar inspeccion estatica offline de esquemas JSON de servidores MCP externos (name, description, inputSchema) con reglas ADM-002/003/004 sin ejecutar codigo no confiado ni requerir cloud (ALTA) [phase: F6.1]
- [ ] Ampliar ACCIONES_SOLO_HUMANO en core/politicas.py con aprobar_skill_externa y promover_skill_global, emitiendo veredicto determinista (rechazada, cuarentena, apta_para_aprobacion) con pruebas unitarias (ALTA) [phase: F6.1]
- [ ] Crear core/skills_catalogo.py con parser stdlib estricto del frontmatter YAML de SKILL.md (agentskills.io), validacion SemVer/SPDX y digest SHA-256 reutilizando core/sello.py (ALTA) [phase: F6.2]
- [ ] Actualizar norma adoptar para proyectos ya empezados: crear .norma/roadmap.json, baseline_arquitectura.json, sello.json, sbom.spdx.json, DOCUMENTO_TECNICO_LOCAL.md, memoria JSON, workflow CI, cabeceras SPDX multilenguaje y desacoplar ensure_phases_in_db() de las fases propias de NORMA (ALTA) [phase: F5.4]
- [ ] Definir .norma/skills_catalogo.json unico con doble eje (ambito: universal/especializada/proyecto; confianza: oficial/nucleo, curada/equipo, externa/cuarentena), ciclo de vida, compatibilidad multi-agente y principio de skills como capa de activacion sin duplicar normas existentes (ALTA) [phase: F6.2]
- [ ] Incorporar puertas de fase (diseno, plan, tdd, revision) en core/preflight.py para tareas no fast_path (normal/critico), manteniendo via rapida sin friccion para cambios triviales (ALTA) [phase: F6.3]
- [ ] Integrar divulgacion progresiva Nivel 1 del catalogo en core/preflight.py y exponer consulta/auditoria dentro de las 6 capacidades MCP compactas (norma_inspeccionar skills, norma_auditar skills) (MEDIA) [phase: F6.2]
- [ ] Anadir flujo ingenieria y operadores cerrados (tiene_plan_activo, hay_tests_nuevos_o_modificados) en core/flujos.py, mas aviso ENT-PRE-001 en runners/entrega.py si falta preflight previo en .norma/runs.jsonl (ALTA) [phase: F6.3]
- [ ] Implementar revision determinista de calidad de pruebas PRU-001..004 (aserciones reales, casos negativos, oraculos no tautologicos, trazabilidad requisito-prueba) y budget opcional de rendimiento seguro (ALTA) [phase: F6.3]
- [ ] Reducir progresivamente y por riesgo las advertencias legacy congeladas en .norma/baseline_arquitectura.json (MEDIA) [phase: F5.2]
- [ ] Redactar docs/DECISIONES/ADR-0009-skills-admision-y-flujo-ingenieria.md formalizando skills_catalogo.json, ADM-001..007, flujo ingenieria, PRU-001..004, mapas auditables y el contrato de interoperabilidad desacoplada entre NORMA, GuarIdA, GTM, GT y AntiFugas (MEDIA) [phase: F6.4]
- [ ] Generar diagramas deterministas Mermaid y HTML autocontenido con SVG inline (cero JS externo) desde el grafo real de auditor.py, los DAG de flujos.py y las 6 capacidades MCP de tools.py (MEDIA) [phase: F6.4]
- [ ] Anadir deteccion de deriva documental de arquitectura (DOC-ARQ-001) en analyzers/documentation.py comparando hash del grafo real y resumen visual de impacto por diff en norma documentar (MEDIA) [phase: F6.4]

<!-- NORMA:AUTO:END -->