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


## 2. Fases

### Fase 0 - Fundacion
- [x] Reestructuracion del directorio del proyecto.
- [x] AGENTS.md como router de normas.
- [x] INDICE.md como catalogo con carga selectiva.
- [x] Creacion de los niveles UNIVERSALES, TECNOLOGIAS, PROCEDIMIENTOS y VERIFICACION.

### Fase 1 - Contenido semilla
- [x] Completar las normas universales.
- [x] Completar las normas por tecnologia.
- [x] Completar los procedimientos.
- [x] Completar los criterios de verificacion.

### Fase 2 - Funciones de normas
- [x] Formalizar esquema de salida determinista y diseno de memoria de runs.
- [x] Implementar el analisis de cambios (`cambios`) con el esquema v1.
- [x] Implementar el contexto del proyecto (`contexto`) con el esquema v1.
- [x] Implementar la verificacion (`verificar`) con el esquema v1.
- [x] Implementar la auditoria documental (`auditar documentacion`) con el esquema v1.
- [x] Implementar el diagnostico de logs (`diagnostico`) con el esquema v1.
- [x] Implementar la auditoria de seguridad (`auditar seguridad`) con el esquema v1.
- [x] Implementar las baterias (`pruebas`) con el esquema v1.
- [x] Implementar la generacion de documentos (`generar documento`) con el esquema v1.
- [x] Implementar el estado del repositorio (`estado`) con el esquema v1.
- [x] Implementar la preparacion de entrega (`preparar entrega`) con el esquema v1.
- [x] Implementar la documentacion (`documentar`) con el esquema v1.
- [x] Implementar la comparacion (`comparar`) con el esquema v1.
- [x] Implementar el renombrado seguro (`renombrar`).
- [x] Integrar herramientas como servidor MCP (stdio) para Antigravity y Codex.
- [x] Disenar funciones y scripts como API de normas.
- [x] Disenar funciones de personalizacion por proyecto (glosario, estructuras, criterios).
- [x] Medir el ahorro de tokens obtenido.

### Fase 2.1 - Coherencia y pruebas
- [x] Restaurar la seccion `Reglas` en `UNIVERSALES/arquitectura.md`.
- [x] Sincronizar el recuento de comandos en `README.md`, `NORMA/README.md` y `docs/IDEAS/NORMA_API.md` (18 acciones de CLI / 16 comandos, 16 herramientas MCP).
- [x] Actualizar `NORMA_API.md`: incluir `tokens`, `licencia`, `estructura` y `renombrar`, corregir los tipos canonicos y los exit codes.
- [x] Exponer `tokens` en el servidor MCP y actualizar la lista de herramientas.
- [x] Crear una suite de pruebas del propio NORMA: esquema v1, exit codes, path traversal, auditorias y MCP.
- [x] Ejecutar la suite de pruebas en el pipeline de integracion continua.
- [x] Revisar que el roadmap, el changelog y la documentacion reflejen el estado real.
- Suite ampliada a 27 pruebas con la adopcion (`adoptar`).

### Fase 3 - Adopcion
- [x] Publicar el repositorio en GitHub (Ydalgo/Norma).
- [x] Definir el flujo de contribuciones con DCO y verificarlo en pull requests.
- [x] Normas universales de licencias, repositorio git/GitHub y criptografia postcuantica (PQC).
- [x] Herramientas `norma licencia` y `norma estructura` para aplicar el estandar y personalizarlo por proyecto.
- [x] Reglas de proyectos colaborativos con GitHub Token Manager (perfiles por persona, App acotada, DCO por persona, respaldo local por máquina).
- [x] `norma adoptar`: normaliza un proyecto ya empezado (plan v1 en dry-run, estructura y licencia no destructivas, SPDX en el código, re-auditoría con delta antes/después).
- [x] Preset de licencia por defecto `dual-eupl-agpl-only` (modelo GuarIdA: `EUPL-1.2 OR AGPL-3.0-only`, textos en `LICENSES/`, aviso `LICENSE` con SPDX y `REUSE.toml`) en `licencia aplicar`, `adoptar` y las cabeceras SPDX; suite ampliada a 28 pruebas.
- [x] Aplicar el estandar en el primer proyecto real: PR [Ydalgo/GitHub-Token-Manager#1](https://github.com/Ydalgo/GitHub-Token-Manager/pull/1) **mergeado el 2026-12-10** (rama `adoptar-norma`, commit `3e065e1` firmado con DCO, CI verde en `48484308239`; merge commit `c256269` en `main`, CI de `main` verde en run `48548998845`, rama borrada tras el merge).
- [x] Migración documental de GTM a las zonas y activación de `verificar.yml`: PR [Ydalgo/GitHub-Token-Manager#2](https://github.com/Ydalgo/GitHub-Token-Manager/pull/2) **mergeado el 2026-12-10** (rama `docs/migrar-zonas-norma`, commit `330f030` firmado con DCO; merge commit `74ee4b8` en `main` de GTM, CI de `main` verde con `ci.yml` run `48555015657` y `verificar.yml` run `48555015742`, rama borrada). `norma auditar documentacion` sobre GTM pasa de 16 fallidos a 21/21 ok, suite de GTM 106/106. La auditoría de seguridad queda asesora en GTM por falsos positivos del auditor sobre identificadores `token`/`secret` (refinado pendiente, ver auditoría completa).
- [ ] Mantener modelo central con versiones por proyecto.
- [ ] Leer y aplicar `.norma/config.json` en `contexto`, `verificar`, `auditar` y `documentar` (glosario, estructuras y criterios).
- [x] Memoria de runs v1 (`docs/IDEAS/NORMA_MEMORIA.md`): registro automatico append-only en `.norma/runs.jsonl` por accion CLI/MCP (id, timestamp, proyecto, rama, tipo, estado, resumen, bytes/tokens estimados), retencion `memoria.max_runs` y el propio JSONL como exportacion.
- [x] Benchmark A/B/C determinista de eficiencia de interaccion (`scripts/benchmark_ab.py`, paso en CI): A leer toda la normativa, B NORMA selectiva, C sin guia (prompt libre), con los ficheros de la tarea contados en los tres brazos y resultados en `docs/BENCHMARK_AB.md` (B1 esencial/B2 selectivo/B3 completo: sobrecostes medios frente a C de +49,5 %/+115,2 %/+129,1 % en lectura; B2 ahorra 73,0 % frente a A; clasificacion de nivel por tokens exactos de ruta (sin falsos positivos por subcadena) y tokens separados en procesados/facturables/cache; el sobrecoste debe compensarlo el resultado medido con ejecucion y llamadas al modelo incluidas).
- [x] Experimento real v2 ejecutado en OpenCode (2026-12-11: 80 ejecuciones, 4 tareas con trampas × 4 brazos × 5 repeticiones, subagentes independientes, orden aleatorizado, evaluacion determinista separada funcional/normativa): workflow separa (sin guia normativo 0/5 frente a 5/5 en brazos NORMA: sobrecoste justificado); auth sin diferencia (injustificado); multifichero 0/5 normativo en todos (hueco: nadie establecio fuente unica ni verificar lo detecta); documentacion: afirmacion falsa en casi todos los brazos salvo 2 negativas de B1. Crudos en `docs/experimento-v2-2026-12-11.jsonl`; detalle y limitaciones en `docs/BENCHMARK_AB.md`.
- [x] Experimento real ejecutado en OpenCode (2026-12-11, mismo modelo en subagentes independientes, orden aleatorizado, repos restaurados, evaluacion por codigo separada funcional/normativa): 80/80 ejecuciones superadas en los 4 brazos y las 4 tareas; NORMA cuesta 3-7x en tokens procesados sin ganancia de calidad medible en estas tareas simples (sobrecoste injustificado aqui; sin ahorro peligroso observado). Limitaciones y diseno del experimento v2 (tareas ambiguas/multifichero con trampas) en `docs/BENCHMARK_AB.md`; registros crudos en `docs/experimento-real-2026-12-11.jsonl`. Niveles de intervencion minimo/normal/critico calculados por `contexto` segun lo tocado y respetados por AGENTS.md.
- [x] Protocolo de experimento con modelo real instrumentado (`scripts/registrar_experimento.py` sobre la memoria de runs): orden aleatorizado, ejecuciones independientes con repo restaurado, evaluacion funcional y normativa separadas e independientes de la estrategia, coste de cumplimiento complementario (nunca sustituto de bloqueos criticos) y clasificacion por tarea (ahorro real / sobrecoste justificado / injustificado / ahorro peligroso). El A/B con modelo real (exito, correcciones, coste total) queda como harness externo sobre la memoria de runs. Tambien: `tokens` con metodologia y base reales, y `contexto` con `normas_relevantes`/`decisiones` para carga selectiva.
- [ ] Ampliar `preparar entrega` con pruebas, build, changelog y presupuesto de tokens.
- [ ] Validar el flujo completo en un proyecto real y registrar las evidencias.

### Fase 4 - Consolidacion
- [x] Ejecutor generico de baterias por configuracion: `DATOS`, `DESPLIEGUE`, `INTEGRACION`, `RENDIMIENTO` y `CUMPLIMIENTO` (y cualquier bateria SEC-*) ejecutan los comandos declarados en `baterias.<NOMBRE>.comandos` de `.norma/config.json` sin shell, sumados al resultado; sin declaracion se reportan como no implementadas. `COMPLETAS`/`PUBLICACION` fusionan verificar + documentacion + seguridad.
- [x] Convertir `verificar` en una verificacion real ejecutada por codigo: ademas del analisis de cambios, ejecuta los comandos de `verificar.comandos` de `.norma/config.json` (sin shell, con timeout) y los incorpora a `resumen`/`evidencia`; sin configuracion conserva el comportamiento anterior.
- [ ] Completar `generar documento` y `documentar` con plantillas reales y uso del contexto.
- [ ] Mejorar `diagnostico`: agrupacion de stack traces y analisis de multiples logs.
- [ ] Registrar evidencias de ejecucion y trazabilidad en `docs/PRUEBAS`.
- [ ] Documentar modulos y algoritmos en `docs/MODULOS` y `docs/ALGORITMOS`.
- [ ] Crear ADRs de las decisiones estructurales en `docs/DECISIONES`.
- [ ] Ampliar el contenido semilla de `UNIVERSALES`, `TECNOLOGIAS` y `PROCEDIMIENTOS`.
- [x] Inventario de dependencias y SBOM en el pipeline (SEC-SUP-001/002/003): generador SPDX 2.3 por codigo (`scripts/sbom.py` + `norma/core/sbom*.py`, solo biblioteca estandar, analizadores Python/npm, catalogo explicito por ecosistema), estados declarada/resuelta/verificada sin inventar versiones ni hashes, deteccion de deriva sin reescribir el SBOM versionado en CI. Perfil en `UNIVERSALES/cadena_suministro.md`. NORMA genera y comprueba su propio `sbom.spdx.json` (dogfooding; suite: 24 pruebas nuevas, 105 en total).
- [ ] Escaneo de vulnerabilidades de dependencias (SEC-SUP-004) como ampliacion posterior y offline: un SBOM correcto no demuestra ausencia de vulnerabilidades; sin base de datos externa obligatoria.
- [x] Controles derivados del experimento v2 (suite: 124 pruebas): (1) higiene de workflows reforzada en `auditar seguridad` (permissions explicitos, acciones por SHA completo, sin `contents: write`; check dinamico —el unico control con separacion medida en v2, conservado y reforzado); (2) `auditar codigo` nuevo (CLI + MCP n.18): duplicacion de constantes entre ficheros sin fuente unica de verdad (advertencia si coinciden, error si divergen; excluye plantillas y `TIPO` por diseno) —cierra el hueco multifichero 0/5 de v2—; (3) verificacion de afirmaciones documentales (DOC-AFI) en `auditar documentacion`: «certificado» y «usa postcuantica» exigen evidencia en el repo; el agente ya no se autocertifica.
- [x] Fragmentacion por niveles (ADR-0002, sustituye a ADR-0001): 1000 lineas = revision arquitectonica obligatoria, no particion automatica; error en CI solo >1500 salvo excepcion (automaticas: generado, legal, migraciones, pruebas/fixtures, normas; declaradas con motivo en config). El script avisa ademas funciones extensas y complejidad ciclomática (AST). Pendiente declarado: acoplamiento, dependencias circulares y testabilidad aislada como metricas.
- [x] Refinar el auditor de seguridad (`docs/AUDITORIA_COMPLETA.md` S1-S4): patrones de formato real (tokens de GitHub, `github_pat_`, PEM, JWT, `sk-`) y credenciales asignadas con valor citado o largo, exclusiones configurables (`seguridad.excluir`), asignaciones en prosa `.md` como advertencia, falso positivo de `PROTOCOL_TLSv1_2` corregido, declaración PQC estricta y patrón de escaneo compartido con el workflow y la plantilla. En GTM las incidencias bajan de ~90 a 19 (fixtures de `tests/`, excluibles por config).
- [x] Correcciones P0 de la auditoria completa (`docs/AUDITORIA_COMPLETA.md`): fusión de config en `personalizar` (no sobrescribe la licencia), batería SEGURIDAD operativa, errores estructurados sin traceback en CLI y `contexto`, `fallidos=1` en errores, semántica de `resumen` coherente en documental y seguridad, redacción de coincidencias en el auditor de seguridad y guardarraíl anti-sobrescritura en `generar documento` (suite ampliada a 37 pruebas).
- [x] Validación central del esquema v1 en `build_result`: tipos canónicos, estados válidos y claves exactas de `resumen`; `preparar entrega` emite el tipo canónico `preparacion`.
- [x] `contexto` emite los datos calculados en `evidencia` (estructura, tecnologias, puntos de entrada, modulos, comandos y git) e implementado `--modo`: `vibecoding` compacta las incidencias a 20 con resumen por grupos (sin cambiar `resumen` ni exit codes) y `governance` emite la lista completa; MCP aplica la compactación.
- [x] Emitir en `evidencia` las listas calculadas por `cambios` y `estado` (modificados/añadidos/eliminados; rama, cambios y sin agregar), como ya hacía `contexto`.
- [x] Perfiles de documentos obligatorios por nivel (`config.estructura.nivel`: `basica` 12 documentos, `completa` 21) aplicados por la auditoria documental y `documentar`, con modulo unico de configuración (`norma/core/config.py`) usado por licencias, estructura, adoptar, seguridad y personalizar.
- [x] Lint con ruff en el CI propio (`ruff check norma tests` en verde) y pins por SHA de `actions/checkout`/`actions/setup-python` en el workflow propio y en la plantilla de `estructura`.
- [x] `renombrar` completo: acepta ficheros y directorios, recodifica referencias en todo el proyecto y su CLI emite esquema v1 (`renombrado`) con exit code según las operaciones fallidas.
- [x] Norma de límite de ficheros: umbral de 500 líneas (advertencia) y 1000 líneas (error); script `scripts/check_ficheros_grandes.py` en CI; ADR asociada y norma de prevención para nuevos proyectos (Fase 4).
- [x] NORMA-SEC-001 Fase 1 (consolidación normativa): `seguridad.md` como puerta de entrada (ENS ALTA de referencia, offline, híbrida, excepciones; jerarquía M/C/R/P) y `criptografia.md` corregida (protección completa, HSM condicionado, compensatorios por riesgo, inventario+plan verificables por código); sub-normas por área, procedimientos de seguridad, `VERIFICACION/SECURITY/catalogo.md` y matriz ENS inicial. Pendientes Fase 2-3: matriz ENS medida a medida, motor de baterías SEC en código y bloqueo de publicación en CI.
- [ ] Cobertura de pruebas del resto de acciones (p. ej. exit codes de extremo a extremo vía subprocess).
- [ ] **Automatizacion determinista roadmap/CHANGELOG desde base de datos (Fase 4.1)**: sincronizacion automatica bidireccional entre `roadmap_tasks` (SQLite, estados `TaskState`) y artefactos de proyecto:
    - `docs/ROADMAP.md` (fases estratégicas, checkboxes) ↔ tareas operativas por fase/hito
    - `CHANGELOG.md` (releases) ← tareas `COMPLETED` agrupadas por release/version
    - Vistas separadas automáticas: activos (`PENDING`/`IN_PROGRESS`/`BLOCKED`) vs completados (`COMPLETED`/`CANCELLED`) en `reporting/roadmap.py` y `docs/ROADMAP.md`
    - Motor de eventos en `persistence/` (triggers/listeners append-only en `.norma/events.jsonl`) que disparan actualizaciones atómicas sin intervención de modelo
    - CLI `norma roadmap sync` (esquema v1) y herramienta MCP para forzar/verificar sincronización
    - Criterio de aceptación: tras cualquier `RoadmapTask.complete()` o cambio de fase, `docs/ROADMAP.md` y `CHANGELOG.md` reflejan el estado real sin edición manual; `norma --modo vibecoding verificar` incluye check `roadmap-sync` (exit 1 si hay deriva)

## 3. Estado actual

Fase 0 completada. Fase 1 completada. Fase 2 completada (esquema v1, 19 acciones de CLI en 17 comandos, 17 herramientas MCP, API formal, personalizacion, medicion de tokens y `adoptar`). Fase 2.1 completada: seccion `Reglas` restaurada en arquitectura, recuentos sincronizados, `tokens` en MCP y suite de pruebas (27 tests) en el CI. Fase 3 en curso: repositorio publicado en GitHub; preset de licencia por defecto `dual-eupl-agpl-only` (modelo GuarIdA); primer proyecto real mergeado (PR #1 de GTM, merge commit `c256269`, CI verde); migracion documental de GTM a las zonas y activacion de `verificar.yml` mergeadas (PR #2 de GTM, merge commit `74ee4b8`); pendientes versiones por proyecto, config en todas las acciones, memoria de runs y validacion completa con evidencias.

## 4. Documentos relacionados

- [PLANTILLAS/FICHA_ROADMAP.md](PLANTILLAS/FICHA_ROADMAP.md)
- [IDEAS/NORMA_MEMORIA.md](IDEAS/NORMA_MEMORIA.md)
- [IDEAS/NORMA_API.md](IDEAS/NORMA_API.md)
- [SIVP.md](../SIVP.md)
- [CHECKLIST.md](../CHECKLIST.md)
