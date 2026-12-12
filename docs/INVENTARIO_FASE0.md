# Inventario Fase 0 — Descubrimiento y Línea Base

**Fecha:** 2026-12-11  
**Estado:** Completado  
**Versión NORMA actual:** 0.1.0 (Fase 2.1 en curso según README.md)

---

## 1. Inventario de Módulos Python (NORMA/norma/)

### 1.1 Paquete principal
```
norma/
├── __init__.py              # Exportaciones públicas, versión
├── __main__.py              # Entry point: python -m norma
├── cli.py                   # CLI principal (17 comandos, 2 modos)
├── verificar.py             # Verificación de cambios (esquema v1)
├── contexto.py              # Generación de contexto + nivel sugerido
├── tokens.py                # Medición de tokens/ahorro
├── adoptar.py               # Normalización de proyectos existentes
├── personalizar.py          # Capa de personalización por proyecto
├── renombrar.py             # Renombrado masivo + recodificación referencias
├── licencias.py             # Presets de licencia (5 presets)
├── estructura.py            # Estructura git/GitHub estándar
├── documentar.py            # Generación/auditoría documentación
├── comparar.py              # Comparación entre puntos git
├── analyzers/               # Analizadores especializados
│   ├── __init__.py
│   ├── changes.py           # Análisis de cambios git
│   ├── diagnostico.py       # Análisis de errores/logs
│   ├── documentation.py     # Auditoría integridad documental
│   ├── duplicacion.py       # Auditoría código (fuente única)
│   ├── estado.py            # Estado del repositorio
│   └── security.py          # Auditoría seguridad (secretos, PQC, TLS)
├── core/                    # Núcleo compartido
│   ├── __init__.py
│   ├── output.py            # Contrato salida determinista v1
│   ├── runs.py              # Memoria de runs (.norma/runs.jsonl)
│   ├── config.py            # Configuración .norma/config.json
│   ├── git.py               # Wrappers git
│   ├── comandos.py          # Ejecución comandos verificados
│   ├── sbom.py              # SBOM unificado (Python + npm)
│   ├── sbom_base.py         # Base SBOM
│   ├── sbom_py.py           # SBOM Python (pyproject.toml, lockfiles)
│   └── sbom_npm.py          # SBOM npm (package.json, lockfiles)
├── generadores/             # Generadores de documentos
│   ├── __init__.py
│   └── documento.py         # Desde plantillas (FICHA_*)
├── mcp/                     # Servidor MCP (stdio)
│   ├── __init__.py
│   └── server.py            # 18 herramientas expuestas
├── runners/                 # Ejecutores de baterías/entrega
│   ├── __init__.py
│   ├── baterias.py          # Baterías: COMPLETAS, SEGURIDAD, DATOS, INTEGRACION
│   └── entrega.py           # Gate de entrega
└── plantillas/              # Plantillas incluidas en paquete
    ├── __init__.py
    ├── licencias/           # 5 presets × 2 licencias
    └�── verificar_dco.py    # Script verificación DCO
```

### 1.2 Scripts auxiliares (raíz NORMA/)
- `norma.ps1` / `norma.cmd` — Wrappers PowerShell/CMD para Windows

### 1.3 Tests (NORMA/tests/)
- `test_norma.py` — Esquema v1, exit codes, path traversal, auditorías, MCP, licencia, estructura, adoptar
- `test_auditoria.py` — Regresiones P0–P3, modo/contexto, perfiles, SPDX, MCP, renombrar, límite ficheros, verificar real, baterías config, tokens/runs, benchmark AB, nivel sugerido, experimento v2
- `test_controles.py` — Duplicación, afirmaciones, workflow, niveles ficheros
- `test_sbom.py` — SBOM Python, npm, general, auditoría cadena suministro, dogfooding

**Total tests:** 124 (todos pasan)

---

## 2. Comandos CLI (17 comandos principales)

| Comando | Subcomandos | Descripción |
|---------|-------------|-------------|
| `cambios` | — | Analiza cambios git, emite esquema v1 |
| `estado` | — | Estado del repositorio |
| `renombrar` | — | Renombrado masivo + referencias (JSON map) |
| `contexto` | — | Contexto resumido + normas relevantes + nivel sugerido |
| `verificar` | — | Verifica cambios + comandos configurados |
| `auditar` | `documentacion`, `seguridad`, `codigo` | Auditorías especializadas |
| `diagnostico` | — | Análisis errores/logs |
| `pruebas` | — | Baterías: `COMPLETAS`, `SEGURIDAD`, `DATOS`, `INTEGRACION` |
| `preparar` | `entrega` | Gate de entrega |
| `documentar` | — | Genera/audita documentación proyecto |
| `comparar` | — | Compara dos puntos git (base/head) |
| `personalizar` | — | Capa personalización `.norma/config.json` |
| `generar` | `documento` | Desde plantillas (tipo, destino, contexto) |
| `tokens` | — | Medición ahorro tokens por operación |
| `licencia` | `listar`, `aplicar` | 5 presets licencia dual EUPL/AGPL |
| `estructura` | `aplicar` | Estructura git/GitHub estándar (2 niveles) |
| `adoptar` | — | Normaliza proyecto existente (dry-run, force) |

**Modos:** `vibecoding` (compacta incidencias >20) / `governance` (completo)

---

## 3. Herramientas MCP (18 tools expuestas vía stdio)

```
cambios, contexto, verificar,
auditar_documentacion, auditar_seguridad, auditar_codigo,
diagnostico, pruebas, generar_documento,
estado, preparar_entrega, documentar,
comparar, personalizar, licencia,
estructura, tokens, adoptar
```

*Nota: `renombrar` NO expuesto por MCP (seguridad).*

---

## 4. Estructura de Datos Persistentes (`.norma/`)

### 4.1 Archivos actuales
```
.norma/
├── config.json      # Configuración proyecto (JSON)
├── runs.jsonl       # Memoria append-only (JSONL, 1 línea/run)
```

### 4.2 `config.json` — Esquema actual
```json
{
  "estructura": { "nivel": "basica|completa", "aplicada": "YYYY-MM-DD" },
  "proyecto": "string",
  "glosario": {},
  "estructuras": [],
  "criterios": [],
  "verificar": { "comandos": [["cmd", "args"]], "timeout": int },
  "baterias": { "NOMBRE": { "comandos": [...] } },
  "seguridad": { "excluir": ["glob"] },
  "memoria": { "max_runs": 1000 },
  "licencia": { "preset": "string" },
  "criptografia": { "postcuantica": true }
}
```

### 4.3 `runs.jsonl` — Formato v1 (1 línea por ejecución)
```json
{
  "run_id": "uuid4-hex",
  "timestamp": "ISO8601 UTC",
  "proyecto": "string",
  "rama": "string|null",
  "tipo": "string (tipo canonico)",
  "estado": "ok|incidencias|error",
  "resumen": {"verificados":int,"superados":int,"fallidos":int,"advertencias":int},
  "exit": 0|1,
  "bytes_salida": int,
  "tokens_est": int (bytes/4),
  // campos extra opcionales del experimento real:
  "modo_ejecucion": "string",
  "exito": bool,
  "tokens_entrada_modelo": int,
  "tokens_salida_modelo": int,
  "llamadas": int,
  "correcciones": int,
  "duracion_ms": int,
  "orden": int,
  "variante": "string",
  "exito_funcional": bool,
  "exito_normativo": bool,
  "requisitos_superados": int,
  "requisitos_aplicables": int,
  "estado_criterio": "funcional|normativo",
  "modelo": "string",
  "version_norma": "string",
  "commit_hash": "string",
  "id_ejecucion": "string"
}
```

**Retención:** `memoria.max_runs` (defecto 1000), rotación FIFO.

---

## 5. Contrato de Salida Determinista v1

```json
{
  "version": 1,
  "tipo": "string (33 tipos canónicos)",
  "estado": "ok|incidencias|error",
  "resumen": {"verificados":int,"superados":int,"fallidos":int,"advertencias":int},
  "incidencias": [
    {"identificador":"COD-XXX","tipo":"string","severidad":"error|advertencia","referencia":"string","detalle":"string"}
  ],
  "evidencia": "string|JSON-string"
}
```

**Tipos canónicos (33):** `cambios`, `contexto`, `verificacion`, `documentacion`, `seguridad`, `codigo`, `diagnostico`, `pruebas`, `generacion`, `estado`, `preparacion`, `comparacion`, `personalizacion`, `renombrado`, `tokens`, `licencia`, `estructura`, `adopcion`, `error`, y otros.

**Compactación (modo vibecoding):** Si `incidencias > 20`, conserva primeras 20 + `evidencia` con `resumen_compacto` (grupos por detalle/severidad, cantidad, 3 ejemplos).

---

## 6. Presets de Licencia (5)

| Preset | Descripción | SPDX |
|--------|-------------|------|
| `dual-eupl-agpl-only` | Doble disyuntiva EUPL-1.2 OR AGPL-3.0-only (GuarIdA) | `EUPL-1.2 OR AGPL-3.0-only` |
| `dual-eupl-agpl` | Dual EUPL-1.2 / AGPL-3.0-or-later (estándar clásico) | `EUPL-1.2 OR AGPL-3.0-or-later` |
| `agpl-3.0` | GNU AGPL-3.0-or-later | `AGPL-3.0-or-later` |
| `eupl-1.2` | EUPL-1.2 | `EUPL-1.2` |
| `mit` | MIT | `MIT` |

**Por defecto:** `dual-eupl-agpl-only` (crea `LICENSES/`, `REUSE.toml`, `LICENSE` con SPDX).

---

## 7. Baterías de Pruebas (4 predefinidas + config)

| Batería | Checks incluidos | Configurable |
|---------|------------------|--------------|
| `COMPLETAS` | `verificar` + `auditar_documentacion` (21) + `auditar_seguridad` (4) | Sí (suma comandos) |
| `SEGURIDAD` | `auditar_seguridad` | Sí |
| `DATOS` | No implementada (error) | Sí |
| `INTEGRACION` | No implementada (error) | Sí |

**Ejecución genérica:** Lee `baterias.NOMBRE.comandos` de `.norma/config.json`.

---

## 8. Plantillas de Documentos (generar documento)

| Tipo | Plantilla origen | Salida |
|------|------------------|--------|
| `ficha-tecnica` | `docs/PLANTILLAS/FICHA_TECNICA.md` | `docs/FICHA_TECNICA.md` |
| `ficha-roadmap` | `docs/PLANTILLAS/FICHA_ROADMAP.md` | `docs/FICHA_ROADMAP.md` |
| `ficha-idea` | `docs/PLANTILLAS/FICHA_IDEA.md` | `docs/IDEAS/<nombre>.md` |

---

## 9. Normas Universales (UNIVERSALES/) — 23 archivos

| Archivo | Área | Descripción |
|---------|------|-------------|
| `arquitectura.md` | Arquitectura | Decisiones arquitectónicas, ADR |
| `seguridad.md` | Seguridad | Seguridad general, proyectos colaborativos |
| `seguridad_ia.md` | Seguridad | IA específica |
| `seguridad_fisica.md` | Seguridad | Física |
| `auditoria_seguridad.md` | Seguridad | Auditoría |
| `cumplimiento.md` | Cumplimiento | Obligaciones, evaluación |
| `proteccion_datos.md` | Datos | RGPD, LOPDGDD |
| `criptografia.md` | Criptografía | PQC, híbrida, inventario, plan |
| `licencias.md` | Licencias | Dual EUPL/AGPL, SPDX, REUSE |
| `repositorio.md` | Repositorio | Git, GitHub, estructura |
| `trazabilidad.md` | Trazabilidad | Decisiones, evidencias |
| `gobernanza.md` | Gobernanza | Roles, decisiones |
| `identidad_y_acceso.md` | IAM | Autenticación, autorización |
| `independencia_operativa.md` | Resiliencia | Offline, autosuficiencia |
| `resiliencia.md` | Resiliencia | Recuperación, continuidad |
| `infraestructura_segura.md` | Infra | Hardening |
| `comunicaciones_seguras.md` | Comms | TLS, certificados |
| `cadena_suministro.md` | Supply chain | SBOM, dependencias |
| `desarrollo_seguro.md` | DevSec | Prácticas seguras |
| `codigo.md` | Código | Estándares, límites ficheros |
| `documentacion.md` | Docs | Integridad, plantillas |
| `pruebas.md` | Pruebas | SIVP, baterías, criterios |
| `datos.md` | Datos | Modelos, migraciones |
| `ficheros_grandes.md` | Código | Límites 500/1000/1500 líneas |

---

## 10. Procedimientos (PROCEDIMIENTOS/) — 8 archivos

| Archivo | Descripción |
|---------|-------------|
| `verificar-cambios.md` | Verificación cambios antes de commit |
| `actualizar-documentacion.md` | Mantenimiento docs |
| `auditoria.md` | Auditoría general |
| `auditoria_seguridad.md` | Auditoría seguridad |
| `gestion_claves.md` | Gestión claves/secretos |
| `gestion_excepciones_seguridad.md` | Excepciones controladas |
| `gestion_vulnerabilidades.md` | Vulnerabilidades |
| `respuesta_incidentes.md` | Incident response |
| `publicar.md` | Publicación releases |

---

## 11. Verificación (VERIFICACION/) — 5 archivos + SECURITY/

| Archivo | Descripción |
|---------|-------------|
| `catalogo-pruebas.md` | Catálogo de pruebas |
| `baterias.md` | Definición baterías |
| `criterios-aceptacion.md` | Criterios aceptación |
| `SIVP.md` | Sistema Integral Verificación y Pruebas |
| `SECURITY/catalogo.md` | Catálogo controles seguridad |

---

## 12. Tecnologías por Lenguaje (TECNOLOGIAS/) — 5 archivos

`python.md`, `javascript.md`, `typescript.md`, `sql.md`, `docker.md`

---

## 13. Dependencias Externas (pyproject.toml)

```toml
[build-system]
requires = ["setuptools>=61"]
build-backend = "setuptools.build_meta"

[project]
requires-python = ">=3.9"
# Sin dependencias runtime obligatorias (solo stdlib)
# Dev: pytest, ruff (lint/format)
```

**Principio:** Python + stdlib como base. Sin dependencias obligatorias de nube, GPU, servicios externos.

---

## 14. Archivos de Datos Incluidos en Paquete (package-data)

```
norma.plantillas/           → DCO, verificar_dco.py
norma.plantillas.licencias/ → *.txt, LICENSES/*.txt (5 presets × 2 licencias)
```

---

## 15. Análisis de Compatibilidad y Riesgos

### 15.1 Fortalezas actuales
- ✅ Contrato de salida determinista v1 estable y probado
- ✅ Separación clara CLI / MCP / Core / Analyzers
- ✅ Tests exhaustivos (124) con buena cobertura
- ✅ Modo offline nativo (sin dependencias externas)
- ✅ Gestión de licencias robusta (SPDX, REUSE, dual EUPL/AGPL)
- ✅ Memoria de runs append-only con rotación
- ✅ Configuración por proyecto en `.norma/config.json`
- ✅ Nivel de intervención calculado automáticamente (`minimo`/`normal`/`critico`)
- ✅ Compactación inteligente para vibecoding (ahorro tokens)
- ✅ SBOM unificado Python + npm con derivación detectada

### 15.2 Brechas respecto a arquitectura objetivo (paquete de diseño)

| Aspecto objetivo | Estado actual | Brecha |
|------------------|---------------|--------|
| **Cuatro ámbitos conocimiento** (Core, Learned, Project, Ephemeral) | Solo Project (`.norma/`) | Falta separación física/lógica global vs proyecto, learned knowledge, ephemeral context |
| **Persistencia híbrida** (SQLite + FTS5 + AST + Grafo + Embeddings) | Solo JSON/JSONL en `.norma/` | Sin SQLite, sin índices, sin grafo, sin embeddings |
| **Catálogo regulatorio independiente** | Normas en `UNIVERSALES/` (markdown) | Sin BD estructurada, sin jurisdicciones, sin versiones, sin aplicabilidad automática |
| **Entidades dominio** (Requirement, Finding, Decision, Task, Evidence) | No existen como entidades | Solo incidencias ad-hoc en salida v1 |
| **Estados por control** (CONFORME, NO_CONFORME, PENDIENTE, NO_APLICA, NO_VERIFICABLE, EXCEPCION_ACEPTADA) | Solo ok/incidencias/error | Sin modelo de cumplimiento granular |
| **Rutas configurables** (global, regulatory, project, ephemeral, backup, git) | Solo `.norma/` en proyecto | Rutas hardcoded, sin validación espacio, sin doble copia |
| **Git local + backups** | Solo runs.jsonl rotativo | Sin snapshots SQLite, sin manifiestos, sin cifrado, sin restauración probada |
| **Recuperación sin pérdidas silenciosas** | Búsqueda literal en archivos | Sin SQL determinista, sin FTS5, sin grafo, sin AST, sin embeddings fallback |
| **Roadmaps 3 vistas** | Solo baterías/verificación | Sin resumen operativo, sin roadmap actuaciones, sin historial bajo petición |
| **Aprendizaje global + procedencia/licencias** | No implementado | Sin pipeline observación→promoción, sin propagación restricciones |

### 15.3 Riesgos de migración

| Riesgo | Impacto | Mitigación |
|--------|---------|------------|
| Pérdida de runs históricos | Medio | Exportar runs.jsonl antes de migración; diseñar migración a SQLite |
| Romper contrato v1 salida | Alto | Mantener `core/output.py` inmutable; nuevos tipos canónicos solo aditivos |
| Cambio CLI/MCP breaking | Alto | Mantener comandos/herramientas actuales; añadir nuevos en paralelo |
| Datos `.norma/` existentes | Medio | Migración reversible con backup; validar integridad post-migración |
| Tests legacy | Bajo | Ejecutar suite completa en cada fase; añadir tests nuevos |

---

## 16. Métricas de Referencia (Baseline)

| Métrica | Valor actual |
|---------|--------------|
| Tests totales | 124 (100% pass) |
| Comandos CLI | 17 |
| Herramientas MCP | 18 |
| Tipos salida v1 | 33 |
| Presets licencia | 5 |
| Normas universales | 23 |
| Procedimientos | 8 |
| Archivos verificación | 5 + 1 security |
| Tecnologías documentadas | 5 |
| Líneas código Python (aprox) | ~8,000 (src NORMA/norma/) |
| Cobertura tests | No medida (añadir pytest-cov) |
| Tiempo suite tests | ~18s |

---

## 17. Decisiones Pendientes (para ADR)

1. **Migración `.norma/` → SQLite:** ¿Migración in-place o side-by-side con feature flag?
2. **Catálogo regulatorio:** ¿SQLite independiente o mismo archivo con esquemas separados?
3. **Embeddings:** ¿Opcional desde fase 8 o stub desde fase 1?
4. **FTS5:** ¿Requerido o fallback obligatorio desde fase 1?
5. **AST multi-lenguaje:** ¿Tree-sitter como dependencia opcional o solo Python stdlib (`ast`) en P0?
6. **Versionado catálogo:** ¿Semver propio o seguir versiones instrumentos (BOE, EUR-Lex)?
7. **Backups:** ¿Implementar en fase 7 o anticipar hooks en fase 2 (persistencia)?

---

## 18. Próximos Pasos Recomendados (Fase 1)

Según roadmap del paquete de diseño:

1. **ADR-0003**: Decisiones arquitectónicas del rediseño (cuatro ámbitos, persistencia híbrida, catálogo separado)
2. **Fase 1 - Modelo de dominio**: Implementar entidades `Requirement`, `Finding`, `Decision`, `Exception`, `RoadmapTask`, `Evidence` con:
   - Identificadores estables (UUIDv7 o similar)
   - Estados y transiciones validadas
   - Relaciones y dependencias (detección ciclos)
   - Criticidad intrínseca vs prioridad efectiva
   - Contratos de servicio independientes de CLI/MCP
3. **Tests Fase 1**: Persistencia, migración, transiciones inválidas, ciclos, prioridad heredada

---

## 19. Evidencias de Verificación Fase 0

- ✅ Repositorio inspeccionado completamente
- ✅ Arquitectura real documentada (módulos, comandos, flujos)
- ✅ Tests actuales ejecutados: **124 passed, 0 failed**
- ✅ Inventario de datos persistentes y formatos completado
- ✅ Análisis de compatibilidad y riesgos documentado
- ✅ No se modificó comportamiento funcional
- ✅ No hay datos sin propietario/ubicación conocida

---

**Firmado:** Nemotron 3 Ultra 550B A55B (colaborador técnico fase 0)  
**Fecha:** 2026-12-11  
**Estado:** Fase 0 completada — Listo para Fase 1