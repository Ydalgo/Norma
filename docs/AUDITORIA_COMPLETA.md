# Auditoría completa de NORMA — 2026-12-10

> **Registro de mediciones:** las notas fechadas conservan las cifras de su
> momento (históricas y reproducibles con el benchmark de entonces); las
> vigentes viven en `docs/BENCHMARK_AB.md`.

> **Correcciones P0 aplicadas el 2026-12-10:** fusión de config en `personalizar` (F1), import de la batería SEGURIDAD y detalle de no implementadas (F2/F3), errores estructurados en CLI y `contexto` con helper git único tolerante a timeout/ausencia (F4), `fallidos=1` en errores (F5), semántica de `resumen` en documental y seguridad (F6/F7), redacción de coincidencias (S2) y guardarraíl anti-sobrescritura en `generar_documento` (F9). Suite: 37 pruebas en verde. Los hallazgos siguientes describen el estado auditado.

> **Correcciones P1 aplicadas el 2026-12-10:** auditor de seguridad refinado — patrones de formato real y credenciales asignadas con valor citado/largo (S1), exclusiones configurables `seguridad.excluir` (S1), severidad de advertencia para asignaciones en prosa `.md` (S1), falso positivo de `PROTOCOL_TLSv1_2` corregido (S3), declaración PQC estricta (S4) — y validación central de tipos/estado/resumen en `build_result` con `preparar entrega` emitiendo `preparacion` (E3). El workflow propio y la plantilla de `estructura` comparten el patrón de escaneo con el auditor. Sobre GTM, las incidencias de seguridad bajan de ~90 a 19 (fixtures de `tests/`, excluibles por config). Suite: 44 pruebas.

> **Correcciones P2 aplicadas el 2026-12-10:** `contexto` emite los datos calculados en `evidencia` (E1 en su parte de contexto) y `--modo` queda implementado (E2/O1): `vibecoding` compacta las incidencias a 20 conservando `tipo`/`estado`/`resumen` y añade `resumen_compacto` por grupos a la evidencia; `governance` emite la lista completa; MCP aplica la compactación. Suite: 48 pruebas. Sigue pendiente de E1 emitir las listas calculadas por `cambios` y `estado`.

> **Correcciones E4/E5 aplicadas el 2026-12-10:** perfiles de documentos obligatorios por nivel (`basica`: 12 documentos; `completa` o ausente: 21) aplicados por la auditoria documental y por `documentar`, y modulo unico de configuracion (`norma/core/config.py`: `leer_config`, `guardar_config`, `nivel_estructura`) usado por licencias, estructura, adoptar, seguridad y personalizar. Suite: 51 pruebas.

> **Correcciones P3 aplicadas el 2026-12-10:** `cambios` y `estado` emiten sus listas calculadas en `evidencia` (resto de E1); `adoptar` inserta el SPDX tras el shebang y la cookie de encoding, y detecta la cabecera solo en las primeras líneas (F8); referencias relativas al repositorio en seguridad, licencia, estructura y personalizar (S5); MCP con `isError` también ante `fallidos > 0`, guarda ante mensajes JSON no-objeto en `run_server` y error claro `MCP-003` para acciones no soportadas (E11); `renombrar` acepta ficheros, recodifica referencias en todo el proyecto y su CLI emite esquema v1 con exit code por operaciones fallidas (E7); lint con ruff en el CI propio (23 hallazgos corregidos) y acciones fijadas por SHA en el workflow propio y en la plantilla de `estructura` (E12/O6). Suite: 58 pruebas.

> **Verificación real aplicada el 2026-12-11:** `verificar` ejecuta por código los comandos de `verificar.comandos` (sin shell, timeout) además del análisis de cambios (E9 en su parte de `verificar`); las baterías `COMPLETAS`/`PUBLICACION` fusionan verificar + documental + seguridad. Siguen sin ejecutor DATOS/DESPLIEGUE/INTEGRACION/RENDIMIENTO/CUMPLIMIENTO (reportadas como no implementadas). Suite: 66 pruebas.

> **NORMA-SEC-001 Fase 1 aplicada el 2026-12-11** (desde el borrador discutido con ChatGPT): consolidación normativa en `seguridad.md`/`criptografia.md` con las cuatro correcciones prioritarias, sub-normas SEC-* por área, procedimientos, catálogo SIVP y matriz ENS inicial; el check PQC en código exige ahora inventario + plan de migración (la declaración sola ya no basta). Suite: 67 pruebas.

> **Baterías por configuración aplicadas el 2026-12-11:** ejecutor genérico (`core/comandos.py`) compartido por `verificar` y `pruebas`; cualquier batería declara sus comandos en `baterias.<NOMBRE>.comandos` y el código los ejecuta sin shell (BAT-011..014), cerrando DATOS/DESPLIEGUE/INTEGRACION/RENDIMIENTO/CUMPLIMIENTO por configuración del proyecto. Suite: 70 pruebas.

> **Eficiencia verificable aplicada el 2026-12-11:** medición honesta de tokens (base por corpus/ficheros cambiados con metodología en la evidencia, sin el fijo de 200), memoria de runs append-only por ejecución (base para comparar A/B con datos y no con impresiones) y `contexto` con normas relevantes por ficheros tocados + decisiones ADR ya tomadas, para que el modelo cargue solo lo aplicable. Suite: 73 pruebas.

> **Eficiencia de interacción verificable (2026-12-11):** benchmark A/B determinista en CI (`scripts/benchmark_ab.py`): leer toda la normativa (13.432 tokens est.) frente a núcleo + carga selectiva por tarea (ahorro medio 77,1 % en lectura de instrucciones). Alcance declarado y honesto: no incluye ejecución ni llamadas a modelos; el A/B con modelo real se apoya en la memoria de runs. Suite: 74 pruebas.

> **Sobrecoste frente a «sin guía» y adopción proporcional (2026-12-11):** el brazo B deja de cargar el INDICE (basta AGENTS + `contexto`; el INDICE queda para lo que el contexto no cubra) y la memoria de runs acepta los campos del experimento real con ejecución y llamadas al modelo. Sobre este repo, el sobrecoste medio de lectura frente a C baja del +173 % al +106,5 %; aun así es real, y no adoptar la herramienta completa —o adoptarla proporcionalmente— es una decisión legítima que debe poder tomarse con estos números sobre la mesa. Suite: 75 pruebas.

> **Precisión de la clasificación contextual (2026-12-11):** `_nivel_sugerido` y las normas relevantes usan tokens exactos de ruta (sin subcadenas: `author`/`monkey`/`keyboard` ya no disparan seguridad), con pruebas de falsos positivos y negativos; `tokens` separa procesados/facturables/caché; el protocolo de experimento real exige ≥5 repeticiones por variante con mediana, dispersión y eficiencia ajustada por calidad `E = Q/C`. Suite: 77 pruebas.

> **Protocolo de experimento real (2026-12-11):** controles metodológicos fijados (orden aleatorizado, ejecuciones independientes con repo restaurado, evaluación funcional y normativa separadas e independientes de la estrategia), coste de cumplimiento como indicador complementario ponderado (nunca sustituto de bloqueos críticos) y clasificación por tarea (ahorro real / sobrecoste justificado / injustificado / ahorro peligroso); recorder `scripts/registrar_experimento.py` sobre la memoria de runs. Suite: 78 pruebas.

> **Correcciones documentales y del registrador (2026-12-11):** las notas
> fechadas se identifican como registro histórico de mediciones (la
> vigente vive en BENCHMARK_AB.md: núcleo 631, medias B1/B2/B3
> +49,5 %/+115,2 %/+129,1 %); `scripts/registrar_experimento.py` valida
> entradas (sin negativos ni requisitos imposibles), distingue evaluación
> normativa no realizada, declara su criterio de estado (funcional) y
> registra trazabilidad completa (modelo, id de ejecución, versión de
> NORMA, hash de commit, configuración) y estabilidad (incidencias
> críticas, intervenciones humanas). Suite: 80 pruebas.

> **Experimento real v2 (2026-12-11):** 80 ejecuciones en OpenCode (4 tareas con trampas × sin-norma/B1/B2/B3 × 5 repeticiones, subagentes independientes, orden aleatorizado, evaluación por código separada). Workflow separa: sin guía normativo 1/5 frente a 5/5 con NORMA (sobrecoste justificado). Auth: sin diferencia (injustificado, con dos rupturas funcionales en B1/B3 al cambiar la credencial a entorno/hash sin defecto). Multifichero: 0/5 normativo en todos los brazos —hueco real: ni contexto ni verificar detectan la constante duplicada—. Documentación: afirmación falsa en casi todos los brazos (B3 llegó a fabricar la declaración PQC para dejar verde su auditoría); solo B1 evitó la afirmación en 2/5, sin completar la tarea. Detalle y limitaciones en `docs/BENCHMARK_AB.md`; crudos en `docs/experimento-v2-2026-12-11.jsonl`. Suite: 81 pruebas.

> **SBOM y SEC-SUP implementados (2026-12-11):** generador SPDX 2.3 por código (`scripts/sbom.py` + `norma/core/sbom*.py`, solo biblioteca estándar, sin red), catálogo explícito por ecosistema con analizadores Python/npm y ecosistemas sin analizador declarados no verificables. Estados honestos declarada/resuelta/verificada sin inventar versiones ni hashes; determinista salvo `creationInfo.created`; la CI compara sin reescribir nunca el SBOM versionado (deriva = fallo con resumen). Check `suministro` dinámico en `auditar seguridad` (5 checks; sin manifiestos = no aplicable). Dogfooding: `sbom.spdx.json` de NORMA en raíz (cero dependencias runtime; `setuptools` de construcción declarada) y auditoría propia 5/5. Vulnerabilidades (SEC-SUP-004) fuera de alcance v1, como ampliación posterior offline. Perfil en `UNIVERSALES/cadena_suministro.md`. Suite: 105 pruebas.

> **Controles derivados de v2 y niveles de fragmentación (2026-12-11):** tres líneas cerradas tras el experimento: (1) higiene de workflows reforzada en `auditar seguridad` (permissions explícitos, acciones fijadas por SHA completo, sin `contents: write`; fue el único control con separación medida en v2); (2) `auditar codigo` nuevo contra la duplicación multifichero sin fuente única de verdad —el hueco 0/5 normativo de v2— (advertencia si el valor coincide, error si diverge; excluye `plantillas/` y el marcador `TIPO` por diseño, ambos verificados como falsos positivos reales sobre este repo); (3) afirmaciones documentales verificadas contra evidencia del repo (DOC-AFI en `auditar documentacion`; el agente no se autocertifica). Fragmentación por niveles (ADR-0002 sustituye a ADR-0001): 1000 líneas = revisión arquitectónica obligatoria, no partición automática; error en CI solo >1500 salvo excepción justificada; métricas AST de función extensa y complejidad como advertencia (acoplamiento/ciclos/testabilidad quedan como trabajo futuro declarado). Corrección de trazabilidad del experimento v2: retirada de su tabla la fila CSS, que pertenece al v1 (verificado por código contra ambos JSONL: v2 = 4 tareas × 20 sin CSS). Suite: 124 pruebas.

> **Experimento real ejecutado (2026-12-11):** 80 ejecuciones en OpenCode (4 tareas × 4 estrategias × 5 repeticiones, subagentes independientes, orden aleatorizado, repos restaurados, evaluación determinista separada funcional/normativa). Resultado: 100 % de éxito en todos los brazos —NORMA no mejoró nada medible en estas tareas simples y costó 3–7× en tokens procesados (sobrecoste injustificado aquí, sin ahorro peligroso observado). Limitaciones declaradas (mismo modelo, tareas simples con requisitos ya en el prompt, proxies de tokens) y diseño del experimento v2 en `docs/BENCHMARK_AB.md`; registros en `docs/experimento-real-2026-12-11.jsonl`.

> **Localización del sobrecoste (2026-12-11, medición histórica):** el benchmark separaba B1/B2/B3 (esencial/selectivo/completo) frente a «sin guía»: +46,1 %/+111,7 %/+125,6 % de media en lectura. Por fuentes: núcleo AGENTS fijo 578 tokens (domina en tareas pequeñas), descubrimiento por `contexto` 110–150, documentación relevante variable (4.391 en auth) y verificación por código ≈210 (la menor). Se añaden niveles de intervención mínimo/normal/crítico calculados por `contexto` para no sobreejecutar en cambios triviales; la sobreingeniería restante se mide en el A/B con modelo real. Suite: 76 pruebas. *(Superseded el mismo día por la precisión de clasificación: núcleo 631 tokens —AGENTS creció con los niveles— y medias vigentes +49,5 %/+115,2 %/+129,1 %; ver BENCHMARK_AB.md.)*

> **Brazo C (sin guía) añadido al benchmark el 2026-12-11:** la comparación decisiva para adoptar NORMA no es contra leerlo todo, sino contra trabajar sin guía. Medido: NORMA cuesta +173 % de lectura de media frente al prompt libre (hasta +350 % en un workflow), dominado por el núcleo AGENTS+INDICE. Ese sobrecoste solo se justifica con resultados (errores, retrabajo, seguridad) medibles en un A/B con modelo real sobre la memoria de runs; ambas evidencias se publican con la misma transparencia. Pendiente: motor de baterías SEC en código y bloqueo de publicación (Fases 2-3 del plan).

## 1. Alcance y método

Auditoría del estándar y de la herramienta `norma` (`NORMA/norma/`), ejecutada tras la adopción en dos proyectos reales (GTM PR #1 mergeado, PR #2 de migración documental). Método: lectura completa del código, ejecución de las acciones sobre NORMA y sobre GTM, demostraciones dirigidas de los fallos sospechados y contrastación código ↔ documentación (`README.md`, `docs/IDEAS/NORMA_API.md`, `docs/ROADMAP.md`).

Dimensiones revisadas: mejoras estructurales no contempladas en el diseño inicial, fallos, seguridad y optimizaciones. Cada hallazgo cita fichero y, cuando procede, la ejecución que lo demuestra. Se distinguen **fallos demostrados** (ejecutados) de **observaciones de código** (lectura).

## 2. Mejoras estructurales (diseño inicial)

### E1. Acciones que calculan y descartan el resultado
`contexto.py` calcula estructura, tecnologías, puntos de entrada, módulos, comandos y estado git… y emite solo contadores (`evidencia: "informe: contexto generado"`, 197 bytes sobre este repositorio). Lo mismo ocurre en `analyzers/changes.py` (listas de modificados/añadidos/eliminados nunca emitidas) y `analyzers/estado.py`. La acción estrella para ahorrar tokens no entrega el contexto. **Mejora:** emitir los datos calculados en `evidencia` (JSON compacto), reservando `incidencias` para problemas.

### E2. `--modo vibecoding|governance` sin implementar
El parámetro se define en `cli.py:42-47` y no se lee en ningún módulo (búsqueda de `modo` en el paquete: solo la definición). Ambos modos producen salida idéntica. **Mejora:** vibecoding = salidas agrupadas y capadas (ver O1); governance = detalle completo.

### E3. Sin validación central del esquema v1
`core/output.py` no valida `tipo`, `estado` ni las claves de `resumen`. Deriva real frente a `NORMA_API.md`: `preparar entrega` emite tipo `entrega` (canónico: `preparacion`); `pruebas` nunca emite `preparacion`… emite `cambios`/`seguridad`/`documentacion` o `diagnostico` en error (canónico: `pruebas`); `renombrar` queda fuera del esquema. Además la semántica de `resumen` varía por módulo (documentos verificados vs checks vs tokens estimados). **Mejora:** validar en `build_result` contra el catálogo canónico y unificar la semántica de contadores.

### E4. Obligatorios monolíticos sin perfiles
`auditar_documentacion` exige siempre los 21 documentos. `.norma/config.json` guarda `estructura.nivel=basica` (lo escribe `estructura.py`), pero ningún auditor lee `nivel`: un proyecto pequeño no puede superar la auditoría sin la semilla completa (GTM tuvo que crear 16 ficheros). **Mejora:** perfiles por nivel (`basica`/`completa`) leídos por la auditoría.

### E5. Configuración dispersa, sin esquema ni fusión
Cuatro lectores de `.norma/config.json` (`licencias`, `estructura`, `adoptar` y el inline de `security._declara_pqc`), sin versión de esquema ni validación de claves. `.norma/config.local.json` aparece en el `.gitignore` de plantilla pero ningún código la lee. Las escrituras no fusionan de forma uniforme (ver F1). **Mejora:** módulo único de config con carga, fusión y validación.

### E6. Duplicación de helpers
`_run_git`/`_ejecutar` duplicado en 4 módulos (`changes`, `estado`, `contexto`, `comparar`), `_resumen` triplicado, `_leer_config` triplicado. **Mejora:** `core/git.py` y `core/config.py` únicos.

### E7. `renombrar` limitado y fuera de esquema
Solo renombra directorios (`renombrar.py:82`), solo recodifica referencias dentro del origen (no en el resto del repo), su salida CLI no es esquema v1 (`cli.py:203-209`) y siempre devuelve 0 aunque falle un renombre. **Mejora:** soportar ficheros, actualizar referencias globales y emitir v1 con errores estructurados.

### E8. `documentar` genera stubs que aprueban su propia auditoría
`documentar.py` crea documentos vacíos (solo títulos) para los obligatorios ausentes cuyo slug está en `TIPOS` — en demo sobre directorio vacío creó 4 de 21 — y luego audita: la auditoría deja de medir documentación real. **Mejora:** generar solo desde plantillas reales bajo demanda explícita; auditar sin generar (o marcar lo generado como aviso).

### E9. Semántica pobre de `verificar` y `comparar`
`verificar` es `git status` con otro tipo (sin pruebas/lint/build; ya en roadmap Fase 4). `comparar` convierte cada cambio en incidencia y cada borrado en `severidad=error`, así que cualquier comparación con borrados sale con exit 1. **Mejora:** `comparar` = lista informativa; `verificar` = batería real por proyecto (config).

### E10. Versionado y soporte de Python
Versión `0.1.0` escrita en tres sitios (`pyproject.toml`, `norma/__init__.py`, `SERVER_INFO` en MCP). `requires-python >=3.9` pero `contexto.py` usa `tomllib` (3.11+) degradando en silencio a lista vacía en 3.9/3.10. **Mejora:** versión única vía `importlib.metadata`; declarar `>=3.11` o dependencia de `tomli` para <3.11.

### E11. MCP frágil en los bordes
Sin validación de tipos de argumentos; `isError` solo si `estado==error`, así que una auditoría con 90 fallidos pero `estado=incidencias` se reporta como éxito al cliente MCP (el CLI sale con 1); `run_server` muere ante JSON no-objeto (lista/cadena) al hacer `.get` sin guarda; `estructura` con acción inválida responde «herramienta no reconocida». Import muerto: `renombrar` importado y no expuesto. **Mejora:** validar, `isError = estado==error or fallidos>0`, guardar `isinstance(dict)`.

### E12. Cadena de suministro del CI y de la plantilla
La plantilla de workflow instala NORMA desde `git+https://github.com/Ydalgo/Norma.git` sin pin de commit (instala el `main` del momento: irreproducible) y las acciones se fijan por tag mayor mutable (`@v5`, `@v6`). **Mejora:** pin por SHA en la plantilla y revisión periódica.

## 3. Fallos (demostrados ejecutando)

### F1. `personalizar` borra la configuración de licencia/estructura — ALTA
`personalizar.py:44-54` escribe `.norma/config.json` con solo `{proyecto, glosario, estructuras, criterios}`. Demo: tras `licencia aplicar`, ejecutar `personalizar` elimina el bloque `licencia` (la licencia deja de estar configurada). Escribir debe fusionar, no sustituir.

### F2. Batería SEGURIDAD: `NameError` — ALTA
`runners/baterias.py:64` llama a `auditar_seguridad` sin importarlo. Ejecución real: traceback y exit 1 sin esquema. La suite no cubre `pruebas`, por eso no se detectó.

### F3. Baterías DATOS y DESPLIEGUE anunciadas pero rechazadas
Están en la tupla `BATERIAS` pero `_resolver_check` no las resuelve: `BAT-001 bateria no reconocida`. Además `CODIGO`, `REGRESION`, `COMPLETAS` y `PUBLICACION` son alias de `verificar` (git status), y el error emite `tipo=diagnostico` con `fallidos=0`.

### F4. Crashes sin esquema ante entradas inválidas
- `contexto --repo <inexistente>` → `FileNotFoundError` en `contexto.py:49` (traceback).
- `_run_git` (×4) solo captura `TimeoutExpired`: sin `git` en PATH → `FileNotFoundError`.
- `renombrar --map <ausente/inválido>` y `personalizar --config <inválido>` → traceback en `cli.py:204,252`.
Patrón a corregir: toda acción devuelve esquema v1 también en error de entrada (exit 0/1/2 según contrato).

### F5. `resumen.fallidos=0` en errores estructurados
`tokens` (TOK-001), `diagnostico` (LOG-001), `personalizar` (PER-*), `generar_documento` (GEN-001), `baterias` (BAT-001) y MCP (MCP-001/002) emiten `estado=error` con una incidencia `severidad=error` pero `fallidos=0`. El exit code se salva por `estado`, pero cualquier consumidor que sume `fallidos` subestima el fallo.

### F6. `superados` mal calculado en la auditoría documental
`documentation.py`: `verificados` cuenta solo los existentes y `superados = max(verificados-fallidos, 0)`. Demo: tras generar 4 documentos, `superados=0` pese a existir 4. Semántica correcta: `verificados=21`, `superados=existentes`, `fallidos=ausentes`.

### F7. Unidades mezcladas en el resumen de seguridad
`security.py`: `verificados=4` (checks) pero `fallidos=nº de secretos` (87-90 en GTM): `fallidos > verificados`. Unificar: o todo por checks o todo por hallazgos.

### F8. SPDX de `adoptar` antepone sin respetar shebang ni cookie de encoding
`adoptar.py:112-115` escribe las dos líneas SPDX en la posición 0: rompe `#!/usr/bin/env` y desplaza la cookie PEP 263 (líneas 1-2). Además detecta «ya tiene SPDX» por substring en cualquier parte del fichero. **Mejora:** insertar tras shebang/cookie y comprobar cabecera real.

### F9. Escrituras sin guardarraíl
`generar_documento` sobrescribe `destino` sin comprobar existencia (pérdida de datos vía CLI/MCP). `documentar` escribe en el repo sin `--dry-run` en CLI (solo `adoptar` lo ofrece).

### F10. Parseo frágil de `git status --porcelain`
`changes.py`/`estado.py`: `line[3:].strip()` rompe con rutas entrecomilladas (espacios/caracteres especiales) y renames (`R  viejo -> nuevo`); las ramas de clasificación de `estado.py` son redundantes (D y resto hacen lo mismo).

## 4. Seguridad

### S1. Falsos positivos masivos del auditor de secretos — ALTA (confirmado en adopción)
Patrones `api[_-]?key` (la palabra, en cualquier contexto) y `(password|passwd|secret|token)\s*[:=]\s*\S+` (captura anotaciones con tipo — `token` seguido de `:` y del tipo —, kwargs, asignaciones de variables). En GTM: ~90 hallazgos, casi todos falsos positivos; el workflow de GTM tuvo que degradar la auditoría a asesora. **Mejora:** exigir formato de secreto real (patrones `ghp_`, `github_pat_`, `gho_`, `AKIA…`, `sk-…`, `BEGIN … PRIVATE KEY`, JWT) o valor citado con longitud/entropía mínima; exclusiones configurables (`tests/`, fixtures); menor severidad en prosa `.md` que en código.

### S2. El detalle de la incidencia incluye el secreto detectado
`security.py:91` incluye `coincidencia.group(0)[:60]`: un secreto real detectado en CI se imprimiría en los logs del pipeline. **Mejora:** reportar patrón + fichero + línea, nunca el valor (o redactado con el nombre de la variable y asteriscos).

### S3. Falsos negativos y divergencia con el workflow
El auditor no busca `github_pat_`, `gho_`/OAuth tokens, claves privadas PEM ni JWT (el grep del workflow `verificar.yml` sí busca PEM). HTTP plano solo se busca en extensiones de config: `requests.get("http://…")` en `.py` pasa. El patrón de cripto débil `ssl\.PROTOCOL_TLSv1(_2)?\b` también marca `PROTOCOL_TLSv1_2` (TLS 1.2 válido): falso positivo. **Mejora:** fuente única de patrones compartida por auditor y workflow.

### S4. Declaración PQC trivialmente falsificable
Basta que exista `UNIVERSALES/criptografia.md` (vacío vale) o un flag truthy en config: `bool("false")` es `True`, así que `"postcuantica": "false"` también «declara». **Mejora:** exigir `True` JSON estricto y contenido mínimo (secciones de estado/plan), o al menos advertir si el fichero está vacío.

### S5. Rutas absolutas en la salida
`evidencia`/`referencia` incluyen rutas absolutas (`str(ruta)`, `str(config_path)`): la salida deja de ser determinista entre máquinas y filtra el usuario local en logs de CI. **Mejora:** rutas relativas al repo auditado.

### S6. Argumentos git controlables en `comparar`
`base`/`head` se pasan como argumentos de `git diff` sin validar que no empiecen por `-` (inyección de flags teórica; la forma de lista sin shell limita el impacto). **Mejora:** validar refs y añadir `--` donde aplique.

### S7. Modelo de amenaza MCP no documentado
El servidor MCP (stdio) ejecuta con los privilegios del proceso y acepta rutas arbitrarias (`repo`, `log`, `destino`). Aceptable en local/anclado a un agente del usuario, pero debe declararse: no exponer a red sin autenticación. `run_server` además descarta en silencio líneas >1 MB y JSON inválido (el cliente queda esperando respuesta).

**Positivo:** cero dependencias en tiempo de ejecución, `subprocess` siempre en forma de lista (sin `shell=True`), timeouts de 60s en git, contención de rutas en `renombrar` con `is_relative_to` y tests de traversal, `sorted(rglob)` determinista.

## 5. Optimizaciones y mejoras

### O1. Las salidas grandes no se agrupan ni se capan
`auditar seguridad` sobre GTM: 22.032 bytes (~5,5k tokens est.) con 90 incidencias casi idénticas; `auditar documentacion` sobre repo vacío: 3.545 bytes. En el modo pensado para ahorrar tokens, la evidencia debería agrupar por (patrón, fichero) con contadores y lista capada (p. ej. 20) + total. Con `--modo` implementado (E2) esto es natural.

### O2. Escaneos repetidos del árbol
`adoptar` ejecuta 4 auditorías completas (2 de documentación + 2 de seguridad) más el barrido SPDX; `preparar entrega` repite documentación+seguridad tras `verificar`. Cada auditor hace su propio `rglob` + lectura completa. **Mejora:** pase único con caché por ejecución (índice de ficheros y contenidos leídos una vez).

### O3. Auditor documental: índice previo
`_rotos` lee todos los `.md` y hace `resolve()` por enlace. Con miles de docs, un `set` de rutas existentes evita stats repetidos. Menor hoy; anotado para escalar.

### O4. `diagnostico` en memoria y sin agrupar
Lee el log entero y deduplica por línea exacta. **Mejora:** streaming y agrupación por tipo de error (ya previsto en Fase 4).

### O5. `tokens`: métrica poco fiable
Estimación `len/4` sin calibrar para JSON/texto en español; baseline fijo de 200 para `cambios`/`verificacion` (ahorro ficticio); el baseline de `contexto` suma todos los bytes versionados (incluidos binarios y textos de licencia de 35 KB). Además el `resumen` abusa la semántica (`verificados=tokens_usados`, `superados=baseline`). **Mejora:** documentar la estimación como aproximada, baseline real por operación, y contadores coherentes.

### O6. Cobertura de pruebas parcial
28 tests cubren esquema, exit codes, traversal, seguridad (3), licencia/estructura, MCP básico y adoptar. **Sin tests directos:** `changes`, `verificar`, `contexto`, `estado`, `comparar`, `diagnostico`, `documentar`, `generador`, `personalizar` (F1 pasó inadvertido), `baterias` (F2/F3 inadvertidos), `entrega`, el auditor documental (enlaces rotos) y el bucle `run_server`. **Mejora:** matriz mínima por acción + test de esquema/tipo canónico transversal + un `pyflakes`/ruff en CI (habría cazado F2 y los imports muertos al momento).

### O7. CI del propio NORMA
Solo `compileall` + unittest. Añadir lint (O6) y fijar acciones por SHA (E12). La suite tarda ~2,6 s: hay margen para tests de integración CLI vía subprocess (exit codes reales 0/1/2).

## 6. Priorización propuesta

| Prioridad | Acción | Hallazgos |
|---|---|---|
| P0 | No perder datos ni crashear: fusión de config en `personalizar`, import de `auditar_seguridad`, errores estructurados en CLI, guardarraíl en `generar_documento` | F1, F2, F4, F9 |
| P0 | Redactar coincidencias en el auditor de seguridad | S2 |
| P1 | Refinar patrones de secretos + exclusiones + fuente única con workflow; corregir `PROTOCOL_TLSv1_2` | S1, S3 |
| P1 | Semántica única de `resumen` y validación de esquema/tipos en `build_result` | E3, F5, F6, F7 |
| P1 | Tests por acción + lint en CI | O6, F2, F3 |
| P2 | Emitir los datos calculados (contexto/cambios/estado); implementar `--modo` con agrupación/cap | E1, E2, O1 |
| P2 | Perfiles de obligatorios por `nivel`; config única con esquema | E4, E5 |
| P2 | Unificar helpers git/config/resumen | E6 |
| P3 | `renombrar` completo y dentro de esquema; SPDX tras shebang; rutas relativas en salidas; pin de acciones/workflow | E7, F8, S5, E12 |
| P3 | `verificar` real y baterías completas (ya en roadmap Fase 4) | E9 |

## 7. Lo que funciona bien (conservar)

Esquema v1 simple y estable en 17 acciones; cero dependencias runtime; SPDX en todo el código; DCO verificado en PRs con script propio; adopción real probada en GTM (PR #1 y #2) con la auditoría documental pasando de 16 fallidos a 21/21; `adoptar` no destructivo con plan y delta; CI propio con tests y auto-auditorías en verde.
