# Plan de diseño y remediación técnica (`AUD-001`..`AUD-011`)

- **Fecha:** 2026-12-27
- **Ámbito:** Corrección integral de los hallazgos confirmados en la auditoría arquitectónica sobre `main` (`133` archivos Python, `37.523` líneas, `530` pruebas en verde).
- **Principio rector:** Cambios incrementales, reversibles y verificables sin romper el contrato `norma/v1` ni las fachadas CLI/MCP vigentes ([ADR-0006](DECISIONES/ADR-0006-convergencia-v1-v2.md), [ADR-0007](DECISIONES/ADR-0007-motor-flujos-y-detalle.md)).

---

## 1. Contratos y fronteras de diseño

| Componente | Responsabilidad exclusiva | Qué NO debe hacer |
|---|---|---|
| `NORMA/norma/core/locks.py` *(nuevo)* | Exclusión mutua cooperativa entre procesos basada en fichero `.lock` (`O_CREAT \| O_EXCL`) con expiración de stale-lock por `mtime` (>60 s) y timeout que lanza `TimeoutError` (nunca entra sin lock). | No gestiona lógica de `jobs` ni de `runs`; no introduce daemons ni dependencias externas. |
| `NORMA/norma/core/walker.py` | Inventario único de archivos y caché de sesión `CacheSesionArchivos` compartible entre hilos mediante `contextvars.ContextVar` + `threading.RLock`. Aplica solo exclusiones de infraestructura (`exclude_paths`, `rutas_excluidas`). | No aplica `seguridad.excluir` al resto de analizadores (`arquitectura`, `codigo`, `documentacion`). |
| `NORMA/norma/core/flujos.py` | Ejecución DAG determinista. Crea una sesión de caché, propaga `contextvars.copy_context().run` a `ThreadPoolExecutor` y aísla excepciones por paso sin abortar la recogida. | No importa paquetes v2 desconectados ni evalúa código dinámico. |
| `NORMA/norma/core/comandos.py` | Ejecución sin shell (`shell=False`) con `with subprocess.Popen(...)` y cierre garantizado de `stdout`/`stderr` en `finally` + captura acotada. | No deja handles abiertos (`ResourceWarning` = 0). |
| `NORMA/norma/core/jobs.py` | Ciclo de vida de jobs asíncronos. Reutiliza `core/locks.py` para `inbox.jsonl` y `_ejecutar_acotado()` (tope 2 MiB) en `ejecutar_worker_job()`. | No usa `subprocess.run(..., capture_output=True)` sin límite de RAM ni bloqueos propios duplicados. |
| `NORMA/norma/core/runs.py` | Registro append-only y consulta bajo demanda (`norma resultados`). Protege rotación de `.norma/runs.jsonl` con `core/locks.py` y cierra `ProjectDatabase` en `finally`. | No filtra conexiones SQLite abiertas. |
| `NORMA/norma/core/actualizador_normativo.py` | Seguimiento de fuentes oficiales por SHA-256. Valida esquema (`https` por defecto; `http` solo explícito), rechaza loopback/red privada por defecto y acota la lectura (`MAX_BYTES = 10 MiB`). | Nunca abre `file://` ni `resp.read()` sin cota. |
| `NORMA/norma/persistence/connection.py` | Ciclo de vida SQLite. Usa `resolve().as_uri()` tanto en lectura como escritura, omite `PRAGMA journal_mode = WAL` cuando `readonly=True`, elimina `_thread_local` muerto. | No intenta escrituras ni cambios de journal en conexiones `readonly`. |
| `NORMA/norma/core/roadmap_fuente.py` | Sincronización determinista JSON → SQLite desde `.norma/roadmap.json` cubriendo tanto `fases` (`roadmap_phases`) como `tareas` (`roadmap_tasks`, incluyendo `release_version` y `completada_en`). | No depende de estado no versionado para reconstruir `ROADMAP.md` ni `CHANGELOG.md`. |
| `NORMA/norma/cli.py` y `NORMA/norma/mcp/server.py` | Interfaces públicas de transporte. `cli.py` sustituye globales mutables por `ContextoSalida` inmutable; `mcp/server.py` valida argumentos contra `inputSchema` (devolviendo JSON-RPC `-32602`) y ejecuta en orden `registrar_run(completo) → compactar → aplicar_detalle`. | No mutan estado global entre invocaciones ni devuelven errores de validación como `MCP-002`. |

---

## 2. Fases de ejecución (plan paso a paso)

### Fase A — Seguridad y recursos inmediatos (`AUD-001`, `AUD-002`, `AUD-004`)
1. **`AUD-004` (Cierre de pipes y cota en workers):**
   - `NORMA/norma/core/comandos.py`: envolver `Popen` con `with` y cerrar `proc.stdout`/`proc.stderr` en `finally`.
   - `NORMA/norma/core/jobs.py`: sustituir `subprocess.run(..., capture_output=True)` en `ejecutar_worker_job()` por `_ejecutar_acotado(..., max_bytes=2 * 1024 * 1024)`.
   - **Criterio de aceptación:** prueba en `NORMA/tests/test_auditoria_fixes_4.py` con `warnings.simplefilter("error", ResourceWarning)` y verificación de salida truncada en worker.
2. **`AUD-002` (Validación URL y lectura acotada en `normativa`):**
   - `NORMA/norma/core/actualizador_normativo.py`: crear `_validar_url_normativa(url)` (solo `https`/`http`, rechazo de `file://`, `ftp://`, `localhost`/`127.0.0.1`/`::1`/IP privada salvo `permitir_locales=True` en tests) y lectura acotada `resp.read(MAX_BYTES_NORMATIVA + 1)` (10 MiB).
   - **Criterio de aceptación:** `agregar_fuente(..., "file:///etc/passwd")` devuelve error `REG-003`; payload > límite lanza error controlado.
3. **`AUD-001` (Eliminar punto ciego de `security.py` y `UNIVERSALES/**`):**
   - `NORMA/norma/core/walker.py`: `_patrones_config()` lee solo `exclude_paths` y `rutas_excluidas`; `seguridad.excluir` se aplica únicamente en `analyzers/security.py` (y `duplicacion.py` solo si se solicita explícitamente).
   - `.norma/config.json`: eliminar `"NORMA/norma/analyzers/security.py"` y `"UNIVERSALES/**"`; marcar con `# norma: ignore-secret` / `# norma: ignore-ai-pattern` únicamente las líneas regex literales necesarias.
   - **Criterio de aceptación:** `norma auditar seguridad --repo .`, `norma auditar documentacion --repo .` y `norma auditar codigo --repo .` pasan en verde escaneando realmente `security.py` y `UNIVERSALES/**`.

### Fase B — Concurrencia e integridad SQLite (`AUD-003`, `AUD-005`, `AUD-006`)
4. **`AUD-003` (Caché compartida real entre hilos en `flujos.py`):**
   - `NORMA/norma/core/walker.py`: introducir `CacheSesionArchivos` con `threading.RLock` y `ContextVar`; `sesion_cache_archivos()` activa/anida la sesión.
   - `NORMA/norma/core/flujos.py`: propagar `contextvars.copy_context().run` a cada tarea enviada a `ThreadPoolExecutor` y capturar excepciones individuales por paso en un resultado `estado="error"` trazable.
   - **Criterio de aceptación:** prueba unitaria verificando que 3 pasos paralelos en `ejecutar_flujo()` llaman a `_archivos_git()` **1 sola vez** (en vez de 3).
5. **`AUD-005` (`core/locks.py` con stale-lock y cierre de BD en `runs.py`):**
   - Crear `NORMA/norma/core/locks.py` con `bloqueo_archivo(ruta, timeout_s=5.0, stale_s=60.0)` que elimina `.lock` huérfanos antiguos y lanza `TimeoutError` si expira (nunca ejecuta el bloque sin lock).
   - Reemplazar `_inbox_lock()` en `jobs.py` y proteger la escritura/rotación de `.norma/runs.jsonl` en `runs.py`; añadir `finally: db.close()` tras usar `ProjectDatabase` en `runs.py`.
   - **Criterio de aceptación:** prueba de stale-lock recuperado automáticamente, prueba de timeout que rechaza sin corromper, y verificación de cierre de conexión SQLite en `runs.py`.
6. **`AUD-006` (`DatabaseConnection` segura en escritura y `readonly`):**
   - `NORMA/norma/persistence/connection.py`: usar `f"{self.db_path.resolve().as_uri()}?mode=rwc"`, ejecutar `PRAGMA journal_mode = WAL` solo si `self.wal and not self.readonly`, y retirar `_thread_local`.
   - **Criterio de aceptación:** prueba abriendo BD en carpeta con `#` en el nombre y prueba con `DatabaseConnection(path, readonly=True)` sin fallo `OperationalError`.

### Fase C — Gobernanza, contratos CLI/MCP y CI bloqueante (`AUD-008`, `AUD-009`, `AUD-010`)
7. **`AUD-008` (`.norma/roadmap.json` completo: fases + tareas + releases):**
   - `NORMA/norma/core/roadmap_fuente.py`: añadir `sincronizar_tareas_desde_json()` que sincronice `roadmap_tasks` (altas, cambios de estado y bajas) preservando fechas estables de `completada_en` / `release_version`.
   - `.norma/roadmap.json`: incluir la fase `F4.2` y las tareas activas/completadas del proyecto NORMA.
   - **Criterio de aceptación:** en un directorio temporal limpio sin `.norma/project.db`, `norma roadmap sync --check-only` reconstruye BD, fases y tareas desde `.norma/roadmap.json`.
8. **`AUD-009` (Sin estado global en `cli.py` + validación y orden `--detalle` en MCP):**
   - `NORMA/norma/cli.py`: encapsular estado de salida en `ContextoSalida` inmutable, eliminando `_CMD_START_NS` y `_DETALLE_ACTUAL`.
   - `NORMA/norma/mcp/server.py`: añadir validador ligero contra `inputSchema` (tipo, `enum`, `required`) devolviendo `-32602`; aplicar `aplicar_detalle()` **después** de `compactar()` y guardar siempre el resultado íntegro en `registrar_run()`.
   - **Criterio de aceptación:** `tools/call` con `limit="abc"` devuelve JSON-RPC `-32602`; `norma_ejecutar(..., detalle="minimo")` nunca devuelve `evidencia.resumen_compacto`.
9. **`AUD-010` (CI bloqueante de arquitectura e integraciones al día):**
   - `NORMA/norma/analyzers/arquitectura/auditor.py`: añadir sección opcional `"funciones"` (solo encogible) en `.norma/baseline_arquitectura.json` para congelar los 65 `ARQ-004` legacy e impedir nuevas funciones >60 L.
   - `.github/workflows/verificar.yml`: retirar `continue-on-error: true` de `Auditar arquitectura`.
   - `NORMA/norma/plantillas/integraciones/`: actualizar las plantillas para recomendar `norma preflight` → `norma --detalle minimo ejecutar --flujo cambios` → `norma resultados` y las 6 capacidades MCP, y sincronizar con `norma integrar`.

### Fase D — Consolidación v1/v2 y modularización opcional (`AUD-007`, `AUD-011`)
10. **`AUD-007` (Limpieza `datetime.utcnow()` y frontera v2):**
    - Sustituir las 28 llamadas a `datetime.utcnow()` por `datetime.now(timezone.utc)` (permitiendo activar regla Ruff `DTZ003`).
    - Documentar en [ADR-0006](DECISIONES/ADR-0006-convergencia-v1-v2.md) el estado explícito de los 5 paquetes sin llamadores (`msda`, `updater`, `retrieval`, `catalog`, `storage`) y la hoja de decisión (integrar utilidades útiles vs. archivar).
11. **`AUD-011` — DESESTIMADO (2026-12-27):**
    - Desestimado formalmente conforme a [ADR-0005](DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md): no se dividirán `persistence/repositories.py`, `persistence/connection.py` ni `domain/*` únicamente por conteo de líneas sin un cambio funcional que lo motive. Las únicas extracciones realizadas (`calidad_ast.py`, `security_excepciones.py`, `normativa_http.py`) respondieron a nuevas responsabilidades reales.

---

## 3. Verificación global de cierre por fase

Al finalizar cada fase se ejecutará:
1. Pruebas unitarias nuevas y de regresión (`pytest` + `unittest discover`).
2. `ruff check NORMA/norma NORMA/tests scripts`.
3. `norma auditar seguridad --repo .`, `norma auditar documentacion --repo .`, `norma auditar codigo --repo .` y `norma roadmap sync --check-only --repo .`.
4. Publicación y resincronización en un paso mediante `python scripts/publicar_norma.py -m "..."`.
