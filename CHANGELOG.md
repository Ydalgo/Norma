# Changelog

Todas las modificaciones relevantes de NORMA se registran en este documento.

El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/)
y el proyecto usa versionado semantico.

## [Unreleased]

<!-- NORMA:CHANGELOG:AUTO:START -->
## [1.1.1] - 2026-12-27

### Corregido
- Limpieza integral del repositorio dejando solo lo versionado y vigente (retiro/archivo de NORMA/esquema/01..09.sql, paquetes v2 sin llamadores segun ADR-0006, experimentos historicos y plantillas duplicadas) con constancia completa en la memoria JSON
- Auditoria final de cierre 1.x sobre el repositorio saneado (0 fallidos y 0 advertencias evitables en todos los gates + exportacion completa de memoria e historia del proyecto desde JSON)

## [1.1.0] - 2026-12-27

### Corregido
- Redisenar output.py (preciso y conciso): ordenar errores primero, 0 advertencias en --detalle minimo cuando ok=true, solo errores cuando ok=false con errores_omitidos y preservar campos clave en preflight/contexto/cambios/estado/doctor/resultados
- Inyectar run_id antes de aplicar_detalle en toda salida de verificacion, auditoria y flujo para consulta bajo demanda real via norma resultados
- Modo MCP compacto (6 capacidades consolidadas en tools/list por perfil/configuracion) para reducir tokens de esquema por turno
- Generar y mantener .norma/sello.json en el propio repo para cerrar SEL-002 (norma sello verificar ok=true)
- Aislar fixtures de prueba en test_auditoria_fixes_3.py para lograr auditar seguridad con 0 fallidos y 0 advertencias
- Motor JSON-first -> Markdown autogenerado (norma documentar render bajo demanda y al publicar): fuente declarativa en .norma/ sin requerir SQLite que renderiza en cascada docs/IDEAS/, docs/ROADMAP.md, CHANGELOG.md, docs/DECISIONES/README.md, docs/seguridad/excepciones.md, fichas tecnicas con plantillas reales, metricas en README/INDICE y DOCUMENTO_TECNICO_LOCAL.md
- Ciclo de vida declarativo de ideas, ADRs y excepciones (norma idea crear|listar|promover|descartar, norma adr crear|listar|sustituir, norma excepcion registrar|listar) con propagacion automatica en cascada hacia roadmap, changelog y memoria
- Bitacora estructurada de vibecoding y memoria del proyecto (.norma/memoria.json + .norma/bitacora_vibecoding.jsonl + norma memoria registrar|consultar|exportar): app usada (Antigravity, OpenCode, Codex, etc.), proveedor/modelo, prompts/intenciones, operaciones y decisiones con sanitizacion obligatoria de secretos/PII y norma transversal en UNIVERSALES/trazabilidad.md e ia.md
- Esquema declarativo unificado y comando norma config validar|fijar cubriendo .norma/config.json y preferencias.json (bloqueando rebaja de controles inmutables)
- Generar y documentar guia completa docs/PERSONALIZACION.md (claves, defaults, ejemplos y frontera de reglas no excepcionables) enlazada desde README/INDICE
- Perfiles de exigencia (estricto, estandar, legacy) y reglas personalizadas por proyecto (.norma/reglas/) evaluables en preflight y verificar
- Declarar extras opcionales pip en NORMA/pyproject.toml ([fast], [ast], [dev], [security]) manteniendo nucleo 100% stdlib y offline con fallback determinista
- Motor AST multilenguaje opcional con tree-sitter (JS/TS, Go, Rust, Java, C#, PHP) para security.py y arquitectura/ con fallback stdlib
- Verificadores deterministas hoy solo documentados: Docker (USER root/:latest), SQL (inyeccion basica), Shell (set -euo pipefail), TLS/CORS (HTTP sin TLS, comodin *), PII evidente en logs/fixtures, impacto documental y coherencia CREDITS/REUSE/NOTICE
- Aceleracion y supply-chain: pytest-xdist (<25s), uv opcional en publicacion/CI, orjson/pathspec opcionales, cache incremental (mtime_ns,size), SQLite FTS5 (stdlib), pip-audit (CVEs reales en SBOM) y ruff en auditar codigo
- Completar scripts/publicar_norma.py (y flujo publicacion) con pre-gate bloqueante (flujo entrega + ruff + pytest), documentar render, versionar, sbom_generar, sello generar, integridad BD/migraciones + cadena SHA-256, gtm_ship, reinstalar_paquete, norma integrar y doc_tecnico

<!-- NORMA:CHANGELOG:AUTO:END -->


## [1.0.1] - 2026-12-27

### Corregido

- Regla obligatoria `VER-014` (`UNIVERSALES/versionado.md`, `core/versionado.py`,
  `verificar.py`): exige incrementar la versión semántica en toda publicación con
  cambios de código y detecta `pyproject.toml`, `package.json` y `Cargo.toml`.
- `scripts/publicar_norma.py`: reversionado automático por defecto y uso de
  `scripts/sbom.py` local para regenerar `sbom.spdx.json` sin deriva en
  `creationInfo.creators`.
- `DEPENDENCIAS.md`, `dependencias.py`, `core/git_setup.py`, `instalar.ps1` y
  `instalar.sh`: Git declarado como dependencia obligatoria con detección,
  descarga, instalación y configuración automatizada en `norma setup`.

## [1.0.0] - 2026-12-27

### Añadido

- Motor de flujos DAG (`norma ejecutar --flujo`), `norma preflight` con
  `fast_path`, control de contenido `--detalle {minimo,resumen,completo}`,
  consulta bajo demanda `norma resultados` y 6 capacidades MCP consolidadas
  (`ADR-0007`).
- Arquitectura de datos Git-First + 2 esferas SQLite (`norma_global.db` y
  `project.db`), cadena SHA-256 local en `runs.jsonl` y políticas `solo_humano`
  en MCP (`ADR-0008`).
- SBOM SPDX 2.3 multi-ecosistema (Python, npm, Rust, Go, Maven, NuGet,
  Composer), Matriz ENS operativa (`docs/seguridad/matriz_ens.md`) y Sello
  `sello/v1` Fase 2 con detección de deriva `SEL-SBOM-001`.
- Detectores `ARQ-012` (funciones fusionables), `ARQ-013` (complejidad
  ciclomática AST), `DEV-TOOL` opt-in, baterías especializadas, DCO en `push`
  y gate bloqueante de `auditar arquitectura` en CI.
- Remediación completa de auditoría interna (`AUD-001`..`AUD-010`, `AUD-011`
  desestimado) en seguridad, concurrencia, bloqueos con stale-lock, SQLite,
  contratos CLI/MCP y plantillas de integración.
- Contrato `norma/v1`: campo `schema`, `ok` booleano y `evidencia` estructurada
  sin doble serializacion; `stdout` con un unico JSON valido y avisos de
  migracion en `stderr`; reconfiguracion UTF-8 en `main()`.
- Flags globales `-V`/`--version`, `--compact`, `--pretty`, `--envelope`,
  `--repo` y `--modo {vibecoding,governance}` con precedencia de
  `--compact`/`--pretty` sobre el modo.
- Subcomandos `norma version`, `norma doctor` (inspeccion de solo lectura de
  Python, `.norma/`, migraciones SQLite, `.git`, `git`, `gt` y `gtm`),
  `norma update` (`--check`, `--no-pull`, `--no-integrations`,
  `--install-missing`, `--sync-ecosystem`, `--tools-dir`) y `norma integrar`
  (`--check`, `--home`).
- Sincronizacion no destructiva e idempotente de la regla de uso obligatorio de
  NORMA en agentes locales (OpenCode, Antigravity, Codex, Claude Code, Cursor y
  DeepSeek Harness) sin sobrescribir `AGENTS.md` ni `CLAUDE.md`.
- Delegacion declarada en `norma/dependencias.py`: `gt` para auditoria/ahorro de
  tokens y `gtm` para operaciones Git/GitHub autenticadas.
- Pruebas aisladas `tests/test_ecosistema.py` (version, doctor, update,
  integraciones idempotentes, flags y delegacion mockeada).

### Cambiado

- Saneamiento DRY: `norma/dependencias.py` ampliado como fuente unica de
  identidad, version, esquema `norma/v1`, rutas, nombres de ficheros,
  overrides (`NORMA_HOME`, `GT_TOOLS_DIR`, `GT_REPO_*`) y pilares del
  ecosistema; `actualizador.py`, `ecosistema.py`, `core/config.py`,
  `core/runs.py`, persistencia, almacenamiento y evaluacion consumen la fuente
  unica.
- Informe HTML: plantilla, CSS y JS extraidos a activos empaquetados
  `norma/plantillas/web/informe.{html,css,js}` y declarados en
  `[tool.setuptools.package-data]`.
- `SCHEMA_VERSION` de `persistence/migrations.py` renombrado a
  `PERSISTENCE_SCHEMA_VERSION` para eliminar la divergencia con el contrato de
  salida `norma/v1` (COD-001).
- Pruebas anti-deriva de version, overrides, rutas y activos web; el test de
  espacio en disco usa un entorno simulado para no depender del disco real.
- Preferencias de usuario editables en fichero aparte (`preferencias.json`
  global y de proyecto) y subcomando `norma preferencias` (`mostrar`, `init`,
  `fijar`, `restablecer`) con idioma `es-ES`, pais `ES`, licencia, autor, año,
  autoactualizacion, integraciones y puerto preferido.
- Seleccion dinamica de puertos locales libres (`norma/core/puertos.py` y
  `norma puerto resolver`).
- Mejoras tras prueba real en GuarIdA: walker compartido (`core/walker.py`)
  conectado en `adoptar`, `security`, `documentation` y `duplicacion`
  respetando `.gitignore`, exclusiones por defecto y `exclude_paths`; salida
  compacta de `adoptar --dry-run` con `--detallado`; deteccion de `REUSE.toml`;
  `# norma: allow-fixture` auditado en `omitido_por_fixture`; exclusion de
  reglas de amenazas IA en `.md` salvo modo estricto; `contexto` ampliado a
  `configuracion/pyproject.toml` y scripts de verificacion; equivalencias
  declarativas en `auditar documentacion`.
- Ficha de idea `docs/IDEAS/SELLO.md` y Fase 1 (`core/sello.py`, CLI
  `norma sello generar|verificar`, esquema `sello/v1`) integradas dentro de
  NORMA.
- Unificacion completa de la licencia del repositorio a
  `EUPL-1.2 OR AGPL-3.0-only` (incluyendo `LICENSES/AGPL-3.0-only.txt`,
  `REUSE.toml`, `NOTICE`, `pyproject.toml`, `dependencias.py` y cabeceras
  SPDX) con prueba anti-deriva.
- Plantillas de integracion de la triada actualizadas para reflejar que `gt` y
  `gtm` son opcionales e interoperables sin dependencia obligatoria.
- Temporales WAL de SQLite (`.norma/*.db-shm`, `.norma/*.db-wal`) ignorados en
  `.gitignore`, `TestFactories` aislado con `DatabaseConfig` temporal y
  `tar.extractall(..., filter="data")` en `storage/backup.py`.

### Corregido

- Restaurado `NORMA/norma/cli.py` desde `HEAD` y eliminados duplicados
  corruptos sin rastrear (`tools/actualizador.py`, `norma/CHANGELOG.md`,
  `norma/README.md`, `norma/docs/ARQUITECTURA.md`).
- Corregido `normalizar_rel()` en `core/walker.py` para no eliminar el punto
  inicial de rutas ocultas como `.github/workflows/*.yml`.
- Registrados `"preferencias"` y `"puerto"` en `TIPOS_CANONICOS` de
  `core/output.py`.
- Corregido el calculo de numero de linea en hallazgos IA de
  `analyzers/security.py`.

### Añadido

- SBOM SPDX 2.3 por código y comprobación SEC-SUP en el auditor (SEC-SUP-001/002/003;
  perfil en `UNIVERSALES/cadena_suministro.md`): `scripts/sbom.py`
  (`generar`/`comprobar`, nunca reescribe al comprobar) sobre
  `norma/core/sbom*.py`, solo biblioteca estándar y sin red. Catálogo
  explícito por ecosistema; analizadores v1 de Python (pyproject,
  requirements, Pipfile, setup.cfg; locks poetry/uv/Pipfile) y npm
  (package.json, package-lock v1–v3); ecosistemas catalogados sin
  analizador se declaran no verificables. Estados honestos por
  dependencia —declarada (sin version inventada si no hay pin exacto),
  resuelta (lock), verificada (fichero local con SHA-256 real)—; los
  hashes declarados se citan, nunca se presentan como propios.
  Determinista salvo `creationInfo.created` (único campo temporal).
  En el auditor, el check `suministro` (5.º, dinámico): sin SBOM o
  desactualizado = fallo; declaradas sin resolver o manifiesto no
  interpretable = advertencia; sin manifiestos = no aplicable. CI:
  paso «Comprobar SBOM» que falla ante deriva sin regenerar el fichero.
  Dogfooding: NORMA versiona su propio `sbom.spdx.json` (cero
  dependencias runtime; `setuptools` de construcción declarada) y su
  auditoría de seguridad pasa 5/5. Vulnerabilidades (SEC-SUP-004)
  quedan fuera de alcance v1, como ampliación posterior offline.
  Suite ampliada a 105 pruebas (24 nuevas en `tests/test_sbom.py`).
- Controles derivados del experimento v2 y fragmentacion por niveles
  (ADR-0002 sustituye a ADR-0001): higiene de workflows reforzada en
  `auditar seguridad` (permissions explicitos, acciones por SHA
  completo y sin `contents: write`; check dinamico con conteo propio);
  nuevo `auditar codigo` (CLI y MCP n.º 18) contra la duplicacion de
  constantes entre ficheros sin fuente unica de verdad —advertencia si
  el valor coincide, error si las copias divergen; excluye plantillas
  (copias autonomas por diseno) y el marcador `TIPO` del esquema v1—;
  verificacion de afirmaciones documentales (DOC-AFI) en
  `auditar documentacion`: declarar certificacion o uso postcuantico
  exige evidencia en el repo (artefacto de certificacion o declaracion
  PQC completa), con guardias anti-falso-positivo para negaciones y
  requisitos normativos. Fragmentacion por niveles: 500 revisar,
  1000 revision arquitectonica obligatoria (no particion automatica),
  error en CI solo desde 1501 salvo excepcion (automaticas para
  generado/legal/migraciones/pruebas/normas o declaradas con motivo en
  `ficheros_grandes.excepciones`); el script avisa ademas funciones
  extensas (>150 lineas) y complejidad ciclomática (>15) via AST.
  Correccion de trazabilidad: la tabla de resultados v2 en
  `docs/BENCHMARK_AB.md` incluia una fila CSS que pertenece al v1;
  retirada tras verificar por codigo ambos JSONL (v2: 4 tareas x 20
  sin CSS; v1: css x 20). Suite ampliada a 124 pruebas.
- Nuevo preset de licencia por defecto `dual-eupl-agpl-only` (modelo GuarIdA):
  doble licencia libre disyuntiva `EUPL-1.2 OR AGPL-3.0-only` con textos en
  `LICENSES/`, aviso `LICENSE` con SPDX, `LICENSING.md` detallado y
  `REUSE.toml`. `norma licencia aplicar` y `norma adoptar` lo usan cuando no
  hay preset configurado; las cabeceras SPDX de `adoptar` adoptan la expresión
  `EUPL-1.2 OR AGPL-3.0-only`. El preset clásico `dual-eupl-agpl` sigue
  disponible. Pruebas: 28 tests.
- Migración documental del primer proyecto real (Fase 3): PR
  [Ydalgo/GitHub-Token-Manager#2](https://github.com/Ydalgo/GitHub-Token-Manager/pull/2)
  mueve la documentación de GTM a las zonas (`UNIVERSALES/`, `PROCEDIMIENTOS/`,
  `VERIFICACION/`, obligatorios de raíz, `docs/ROADMAP.md`) y activa
  `.github/workflows/verificar.yml`; `norma auditar documentacion` sobre GTM
  pasa de 16 fallidos a 21/21 ok y la suite de GTM sigue 106/106. Hallazgo: el
  auditor de seguridad marca los identificadores `token`/`secret` como secretos
  en un gestor de tokens (~90 falsos positivos); en GTM la auditoría de
  seguridad queda asesora y bloquea el escaneo de patrones reales — refinado
  del auditor pendiente en NORMA. Commit `330f030` con DCO; **mergeado el
  2026-12-10** en `main` de GTM (merge commit `74ee4b8`; CI de `main` verde:
  `ci.yml` run `48555015657`, `verificar.yml` run `48555015742`).
- Auditoría completa del estándar y la herramienta
  (`docs/AUDITORIA_COMPLETA.md`, 2026-12-10): fallos demostrados ejecutando
  (`personalizar` sobrescribe `.norma/config.json` borrando el bloque de
  licencia, batería SEGURIDAD con `NameError`, crashes sin esquema ante
  entradas inválidas, `fallidos=0` en errores estructurados), seguridad
  (falsos positivos masivos del detector de secretos y detalle que expone la
  coincidencia detectada), estructura (`--modo` sin implementar, acciones que
  descartan los datos calculados, 21 obligatorios sin perfiles por nivel) y
  optimizaciones (salidas sin agrupar de hasta ~22 KB, escaneos repetidos del
  árbol, cobertura de pruebas parcial). Correcciones priorizadas (P0-P3) en el
  documento y registradas en el roadmap (Fase 4).
- Sección de licencia, créditos e invitación a un café en el README.
- `CREDITS.md` y `.github/FUNDING.yml`.
- Metadatos de autor, licencia y URLs en `pyproject.toml`.
- Licencia dual **EUPL-1.2 / AGPL-3.0-or-later**, con los textos oficiales en
  `LICENSES/EUPL-1.2.txt` y `LICENSES/AGPL-3.0-or-later.txt`.
- `LICENSING.md`, `NOTICE`, `ATTRIBUTION.md` y `TRADEMARK.md` con la elección de
  licencia, la atribución y la política de marcas.
- `CONTRIBUTING.md` y `DCO` (Developer Certificate of Origin 1.1) para aceptar
  contribuciones bajo la licencia dual sin CLA.
- Verificación automática de la firma DCO en pull requests y script
  `scripts/verificar_dco.py`.
- Badge DCO 1.1 en el README y plantilla de pull request con checklist DCO.
- Sección **Proyectos colaborativos** en `UNIVERSALES/seguridad.md`: credenciales
  personales e intransferibles, GitHub App acotada por repositorio como método
  habitual, un perfil GTM por proyecto y persona, sesiones de corta duración,
  DCO por persona con `gtm git contrib-check` (un agente nunca firma un CLA),
  revisión de accesos al salir un colaborador y respaldos locales por máquina.
- Fase 2.1 completada: sección `Reglas` restaurada en `UNIVERSALES/arquitectura.md`;
  `tokens` expuesto en el MCP (16 herramientas); `NORMA_API.md` sincronizado
  (tipos canónicos, exit codes 0/1/2, tabla completa); recuentos corregidos en
  ambos README (18 acciones de CLI en 16 comandos); suite de pruebas en
  `NORMA/tests/` (24 tests: esquema v1, exit codes, path traversal, auditorías,
  licencia, estructura y MCP) ejecutada en el CI.
- **Kimi K3** añadido a los créditos como modelo de apoyo en la Fase 2.1.
- Nueva acción `norma adoptar` (CLI y MCP, 17 herramientas): normaliza un proyecto
  ya empezado hacia el estándar. Emite un plan determinista en esquema v1
  (zonas que faltan, `LICENSE`, estructura base, cabeceras SPDX pendientes,
  README sin licencia), aplica de forma no destructiva salvo `--force`
  (`--dry-run` para previsualizar) y re-ejecuta las auditorías mostrando el
  delta antes/después. Probado en dry-run sobre una copia de GitHub Token
  Manager: plan de 62 puntos detectado sin modificar nada.
- Primer proyecto real en adopción (Fase 3): PR
  [Ydalgo/GitHub-Token-Manager#1](https://github.com/Ydalgo/GitHub-Token-Manager/pull/1)
  aplica `norma adoptar` sobre GTM (62/62 puntos: SPDX en 57 ficheros Python,
  zonas del estándar, `.gitattributes`/`.editorconfig`/`scripts/verificar_dco.py`/
  `.norma/config.json`); suite de GTM 94/94 OK y CI del PR en verde.
  **Mergeado el 2026-12-10** en `main` de GTM con merge commit
  `c256269284be405c8533766e013c367d5fb3ba9c`; CI de `main` en verde
  (run `48548998845`, sobre `c256269`). Rama `adoptar-norma` eliminada tras el merge.
- La sección de autenticación con GitHub documenta las nuevas mecanicas de GTM:
  caducidad de sesión (`GTM_SESSION_TTL`), respaldo local doble append-only
  (`gtm backup`, ADR-0007), asistente `gtm setup` y App acotada (`gtm app token`).
- Normas universales `UNIVERSALES/licencias.md`, `UNIVERSALES/repositorio.md` y
  `UNIVERSALES/criptografia.md` (PQC obligatoria en almacenamiento y
  transmision/recepcion de datos).
- Nuevas acciones `norma licencia` (listar/aplicar presets) y
  `norma estructura` (aplicar), tambien expuestas en MCP.
- Presets de licencia empaquetados: EUPL-1.2, AGPL-3.0 y MIT.
- Auditoria de seguridad ampliada: criptografia debil (md5/sha1, TLS antiguo),
  HTTP plano en configuracion y declaracion PQC.

### Corregido

- Idioma del código unificado al español (idioma efectivo del proyecto):
  docstrings, comentarios, rótulos de sección y mensajes visibles de los
  módulos nuevos (`catalog`, `domain`, `persistence`, `storage`, `retrieval`,
  `evaluation`, `updater`, `reporting`) y de sus pruebas en `tests/`. Se
  conservan identificadores, claves de esquema, SQL, valores de enumeraciones,
  expresiones SPDX, mensajes de protocolo (JSON-RPC) y términos técnicos
  estándar (`human-in-the-loop`, `human-on-the-loop`, `privacy by design`).
  Aserciones de pruebas sincronizadas con los mensajes traducidos.
- Eliminados 16 scripts de depuración sueltos en `NORMA/` (debug de FTS,
  de pruebas y un analizador AST provisional); la funcionalidad equivalente
  vive en los analizadores del paquete.
- Defectos detectados al revisar el idioma: import de `timedelta` ausente en
  `updater/models.py`; imports finales reubicados al inicio en
  `reporting/executive.py` y `reporting/roadmap.py`; errata `r.actions` →
  `rule.actions` en `evaluation/critical_controls.py`; helpers duplicados
  `_get_connection`, `_calculate_file_checksum` y `_load_manifest` eliminados.
- Correcciones P0 de la auditoría completa (`docs/AUDITORIA_COMPLETA.md`):
  `personalizar` fusiona `.norma/config.json` sin borrar el bloque de licencia;
  la batería SEGURIDAD funciona (import ausente) y DATOS/DESPLIEGUE se reportan
  como «registrada pero aun no implementada» con tipo `pruebas`; helper git
  único (`norma/core/git.py`) que tolera timeout y ausencia del ejecutable.
- `contexto`, `renombrar --map` y `personalizar --config` devuelven errores
  estructurados esquema v1 en vez de tracebacks. Los errores estructurados
  cuentan `fallidos=1`.
- El auditor de seguridad redacta las coincidencias (patrón y línea, nunca el
  valor) y su `resumen` cuenta checks de forma coherente; la auditoría
  documental cuenta `verificados=21` con `superados` = documentos existentes.
  `generar documento` ya no sobrescribe destinos existentes (`GEN-002`).
  Suite ampliada a 37 pruebas con regresiones de cada corrección.
- Auditor de seguridad refinado (P1 de la auditoría completa): patrones de
  formato real (tokens de GitHub, `github_pat_`, claves privadas PEM, JWT,
  claves `sk-`) y credenciales asignadas con valor citado o largo, en vez de
  coincidir con identificadores; exclusiones por proyecto con
  `seguridad.excluir` en `.norma/config.json`; en prosa `.md` las asignaciones
  son advertencia; corregido el falso positivo de `PROTOCOL_TLSv1_2` (TLS 1.2
  válido); la declaración PQC exige booleano JSON `true` o fichero no vacío.
  Sobre GTM las incidencias bajan de ~90 a 19 (fixtures de `tests/`, excluibles
  por configuración).
- `build_result` valida tipos canónicos, estados y las claves exactas del
  `resumen`; `preparar entrega` emite el tipo canónico `preparacion`. El
  workflow propio de NORMA y la plantilla de `norma estructura` comparten el
  patrón de escaneo de secretos con el auditor. Suite
  ampliada a 44 pruebas.
- `contexto` emite en `evidencia` los datos calculados (estructura,
  tecnologías, puntos de entrada, módulos, comandos y estado git) e
  implementado `--modo` (P2 de la auditoría completa): `vibecoding`
  (defecto) compacta las salidas con más de 20 incidencias a las primeras
  20 más un `resumen_compacto` por grupos en la evidencia, sin alterar
  `tipo`, `estado`, `resumen` ni los exit codes; `governance` emite la
  lista completa. El servidor MCP aplica la compactación. Suite ampliada
  a 48 pruebas.
- Perfiles de documentos obligatorios por nivel (E4/E5 de la auditoría
  completa): `estructura.nivel: basica` exige 12 documentos y `completa`
  (defecto) los 21, aplicados por la auditoria documental y por `documentar`.
  Módulo único de configuración (`norma/core/config.py`: `leer_config`,
  `guardar_config`, `nivel_estructura`) usado por licencias, estructura,
  adoptar, seguridad y personalizar. Suite ampliada a 51 pruebas.
- Paquete P3 de la auditoría completa: `cambios` y `estado` emiten sus listas
  calculadas en la evidencia; `adoptar` inserta el SPDX tras el shebang y la
  cookie de encoding (y solo detecta cabecera en las primeras líneas); las
  salidas usan rutas relativas al repositorio; el MCP marca `isError` también
  ante fallidos, tolera mensajes no-objeto y responde `MCP-003` ante acciones
  no soportadas; `renombrar` renombra también ficheros, recodifica
  referencias en todo el proyecto y emite esquema v1 con exit code según las
  operaciones fallidas. Lint con ruff en el CI propio (0 errores tras corregir
  23 hallazgos) y acciones fijadas por SHA en el workflow propio y en la
  plantilla de `estructura`. Suite ampliada a 58 pruebas.

- Norma de limite de ficheros: umbral de 500 lineas (advertencia) y 1000 lineas (error); script `scripts/check_ficheros_grandes.py` en CI; ADR asociada y norma de prevencion para nuevos proyectos; secciones de tecnologias y de colaboracion vibecoding en `CREDITS.md`.
- Créditos actualizados: incorporados **ChatGPT**, **Muse Ember 1.1** y
  **NVIDIA Nemotron 3.5 Lightning 30B-A3B-NVFP4** como colaboradores técnicos en `CREDITS.md` y en
  la sección de créditos del `README.md`.
- Eficiencia medible por código: memoria de runs v1 (registro automático
  append-only en `.norma/runs.jsonl` por acción CLI/MCP, con retención
  `memoria.max_runs`); `tokens` con metodología declarada y base real por
  corpus/ficheros cambiados (sin el fijo de 200); `contexto` emite
  `normas_relevantes` según los ficheros tocados (ampliable con
  `contexto.mapa`) y las `decisiones` ADR del proyecto, para cargar solo
  lo aplicable. Suite ampliada a 73 pruebas.
- Benchmark A/B determinista de eficiencia de interacción
  (`scripts/benchmark_ab.py`, paso en CI): compara leer toda la normativa
  frente a núcleo + normas relevantes de `contexto` por tarea, con la
  metodología de `norma tokens`; sobre este repo, ahorro medio de lectura
  del 77,1 % (css 84,5 %, auth-python 55,0 %, workflow 81,6 %,
  documentación 87,2 %). Resultados y límites en `docs/BENCHMARK_AB.md`.
  Suite ampliada a 74 pruebas.
- Benchmark ampliado a tres brazos A/B/C: se añade el brazo «sin guía»
  (prompt libre, la alternativa real sin NORMA) con los ficheros de la
  tarea contados en los tres brazos. Sobre este repo: NORMA ahorra
  67,1 % de media frente a leer toda la normativa, pero cuesta +173 %
  de lectura frente a trabajar sin guía — sobrecoste real que debe
  compensar el resultado (errores evitados, retrabajo, seguridad),
  medible con el A/B con modelo real sobre la memoria de runs.
- Brazo B sin INDICE: el benchmark deja de cargar el INDICE en la
  estrategia NORMA (AGENTS + `contexto` + normas relevantes bastan; el
  INDICE queda para cuando el contexto no cubre la tarea, como ya manda
  `AGENTS.md`), y `registrar_run` acepta campos de experimento real
  (`modo_ejecucion`, `exito`, `correcciones`, `duracion_ms`, tokens del
  modelo, llamadas) sin sobrescribir el núcleo. Con ello el sobrecoste
  medio frente a trabajar sin guía baja del +173 % al +106,5 % en lectura;
  la adopción proporcional (estructura, nivel basica o solo núcleo) para
  proyectos pequeños queda documentada como decisión legítima en
  `docs/BENCHMARK_AB.md`. Suite ampliada a 75 pruebas.
- Precisión de la clasificación contextual: el nivel sugerido y las normas
  relevantes se determinan por tokens exactos de ruta (`author` ya no es
  `auth`; `monkey`/`keyboard` ya no son `key`), conservadora ante la duda
  (un falso positivo solo eleva la revisión; nunca un falso negativo elude
  una protección). `norma tokens` separa tokens procesados de facturables y
  de caché (sin datos del proveedor: `null`), y el protocolo A/B real queda
  fijado con ≥5 repeticiones, mediana/dispersión e indicador E=Q/C.
  Suite ampliada a 77 pruebas.
- Registrador de experimentos endurecido: valida repeticiones/órdenes/
  costes no negativos y requisitos coherentes, distingue evaluación
  normativa no realizada de superada/fallida, declara el criterio de
  estado (funcional) y registra trazabilidad completa (modelo, id de
  ejecución, versión de NORMA, hash de commit, temperatura y configuración
  experimental), más campos de estabilidad (incidencias críticas e
  intervenciones humanas). Las cifras históricas de la auditoría quedan
  identificadas como registro fechado; las vigentes, en BENCHMARK_AB.md.
  Suite ampliada a 80 pruebas.
- Experimento real A/B/C ejecutado en OpenCode (80 ejecuciones: 4 tareas ×
  sin-norma/B1/B2/B3 × 5 repeticiones, subagentes independientes, orden
  aleatorizado, evaluación funcional y normativa por código): 100 % de
  éxito en todos los brazos; NORMA cuesta 3–7× en tokens procesados sin
  ganancia medible en estas tareas simples (sobrecoste injustificado ahí,
  sin ahorro peligroso observado). Resultados, limitaciones y diseño del
  experimento v2 en `docs/BENCHMARK_AB.md`; registros en
  `docs/experimento-real-2026-12-11.jsonl`.
- Experimento real v2 con tareas trampa (`scripts/experimento_v2.py`:
  fixtures y evaluador determinista separados funcional/normativo):
  80 ejecuciones con prompts sin pistas normativas. Workflow separa a
  favor de NORMA (sin guía normativo 0/5 frente a 5/5 en brazos NORMA);
  auth sin diferencia medible; multifichero 0/5 normativo en todos
  los brazos (nadie estableció la fuente única); documentación con
  afirmación falsa en casi todos salvo 2 negativas de B1. Resultados,
  clasificación y limitaciones en `docs/BENCHMARK_AB.md`; registros en
  `docs/experimento-v2-2026-12-11.jsonl`.
- Protocolo del experimento A/B real instrumentado: recorder
  `scripts/registrar_experimento.py` (variante, orden, evaluaciones
  funcional y normativa independientes, requisitos superados/aplicables y
  coste real del modelo) sobre la memoria de runs, con controles
  metodológicos (orden aleatorizado, repos restaurados, ≥5 repeticiones
  con mediana/dispersión), coste de cumplimiento complementario y
  clasificación por tarea. Suite ampliada a 78 pruebas.
- Variantes B1/B2/B3 en el benchmark (solo esencial / +documentación /
  +verificación) para localizar el sobrecoste por fuente, y niveles de
  intervención mínimo/normal/crítico calculados por `contexto` según lo
  tocado (el mínimo nunca desactiva secretos/PQC/DCO): B1 cuesta +46,1 %
  de media frente a sin guía, B2 +111,7 % y B3 +125,6 % en lectura; la
  verificación por código (≈210 tokens) es la fuente menor y el núcleo
  AGENTS (578) domina en tareas pequeñas. Suite ampliada a 76 pruebas.
  Resultados y límites en `docs/BENCHMARK_AB.md`.
- Ejecutor genérico de baterías por configuración: cualquier batería
  (DATOS, DESPLIEGUE, INTEGRACION, RENDIMIENTO, CUMPLIMIENTO o las SEC-*)
  puede declarar comandos en `baterias.<NOMBRE>.comandos` de
  `.norma/config.json` y el código los ejecuta sin shell, los cuenta y los
  clasifica (BAT-011..014), sumándolos a los checks internos si los hay.
  Suite ampliada a 70 pruebas.
- NORMA-SEC-001 Fase 1 (consolidación normativa de seguridad): puerta de
  entrada en `UNIVERSALES/seguridad.md` y `criptografia.md` corregida
  (política de protección completa en vez de PQC universal, HSM/KMS según
  riesgo, controles compensatorios por protocolo, inventario y plan de
  migración obligatorios verificables por código: el auditor ya no acepta
  solo la declaración); sub-normas por área (SEC-IAM/DAT/DEV/SUP/NET/INF/
  RES/AUD/AI/PHY/OFF), procedimientos de seguridad, catálogo
  `VERIFICACION/SECURITY/catalogo.md` con política de bloqueo, matriz ENS
  inicial y registro de excepciones. Suite ampliada a 67 pruebas.
- `verificar` real: ejecuta por codigo los comandos de `verificar.comandos`
  en `.norma/config.json` (listas sin shell, timeout configurable) ademas del
  analisis de cambios, incorporandolos a `resumen`, `incidencias` (VER-002..005)
  y `evidencia`; sin configuracion conserva el comportamiento anterior. Las
  baterias `COMPLETAS`/`PUBLICACION` fusionan verificar + documentacion +
  seguridad (tipo `pruebas`) y se registran `INTEGRACION`, `RENDIMIENTO` y
  `CUMPLIMIENTO` como no implementadas. Suite ampliada a 66 pruebas.

### Cambiado

- `INDICE.md`, `AGENTS.md`, `CHECKLIST.md`, `AREAS.md` y
  `UNIVERSALES/seguridad.md` actualizados con las nuevas normas.
- Conteo de acciones: 17 en CLI y 15 herramientas MCP.

- Roadmap actualizado con las fases 2.1 (coherencia y pruebas), 3 (adopcion) y 4 (consolidacion).
- Recuento de comandos sincronizado con las 15 acciones reales.
- `LICENSE`, README, `CREDITS.md`, `NORMA/README.md` y metadatos del paquete
  actualizados a la licencia dual.
- Badges de licencia y estado repetidos al pie del README, con «Volver arriba»
  justo al lado.

## [0.1.0] - 2026-12-04

### Anadido

- Estandar universal de documentacion y desarrollo en cuatro niveles:
  universales, tecnologias, procedimientos y verificacion.
- `AGENTS.md` como router de normas con carga selectiva e `INDICE.md` como catalogo.
- Sistema Integral de Verificacion y Pruebas (`SIVP.md`), baterias y criterios de aceptacion.
- Herramienta `norma` en Python con 13 comandos y esquema de salida determinista v1.
- Servidor MCP (stdio) con las mismas operaciones para agentes como Codex y Antigravity.
- Capa de personalizacion por proyecto (`.norma/config.json`): glosario, estructuras y criterios.
- Medicion del ahorro de tokens por operacion.
- Auditoria de seguridad con correccion de path traversal, timeouts, robustez del MCP y `.gitignore`.
- Recomendacion de GitHub Token Manager para autenticar `git`/`gh` sin exponer credenciales.
- Integracion continua con auditorias de seguridad, documentacion y escaneo basico de secretos.

### Cambiado

- Denominacion del proyecto a NORMA (antes DEVTOOLS).
- `verificar` emite el tipo canonico `verificacion`.
- Enlaces externos ignorados por el auditor documental.

### Publicado

- Repositorio publico: <https://github.com/Ydalgo/Norma>
