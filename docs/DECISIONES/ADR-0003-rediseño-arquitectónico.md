# ADR-0003: Rediseño Arquitectónico NORMA — Cuatro Ámbitos, Persistencia Híbrida, Catálogo Regulatorio Independiente

**Fecha:** 2026-12-11  
**Estado:** Aceptado  
**Autores:** Ydalgo (decisión), Nemotron 3 Ultra 550B A55B (redacción técnica)  
**Contexto:** Paquete de diseño de rediseño NORMA (00_LEEME_PAQUETE.md + 01-05)

---

## 1. Contexto y Problema

NORMA v0.1.0 (Fase 2.1) es una herramienta CLI/MCP funcional con:
- Contrato de salida determinista v1
- 17 comandos CLI + 18 herramientas MCP
- Configuración y memoria en `.norma/` (JSON/JSONL)
- Normas universales en markdown (`UNIVERSALES/`)
- 124 tests pasando

El paquete de diseño propone convertir NORMA en una **plataforma local, persistente, verificable y extensible** de conocimiento y cumplimiento para múltiples proyectos, con:

1. **Cuatro ámbitos de conocimiento** físicamente separados
2. **Persistencia híbrida** (SQLite + FTS5 + AST + Grafo + Embeddings opcionales)
3. **Catálogo regulatorio independiente** versionado con procedencia
4. **Motor de aplicabilidad** explícito por perfil de proyecto
5. **Evaluador granular** con estados por control (CONFORME, NO_CONFORME, PENDIENTE, NO_APLICA, NO_VERIFICABLE, EXCEPCION_ACEPTADA)
6. **Roadmaps** en tres vistas (resumen, actuaciones, historial)
7. **Persistencia operativa** con rutas configurables, Git local, doble copia
8. **Aprendizaje global** con procedencia, licencias, privacidad

---

## 2. Decisiones Arquitectónicas

### 2.1 Cuatro Ámbitos de Conocimiento (Separación Física y Lógica)

| Ámbito | Ubicación | Propiedad | Mutabilidad |
|--------|-----------|-----------|-------------|
| **A. NORMA Core Knowledge** | `global_data_dir` (configurable, fuera de proyectos) | NORMA | Solo NORMA (import/export explícito con auditoría) |
| **B. NORMA Learned Knowledge** | `global_data_dir/learned/` | NORMA | Solo tras validación procedencia/licencia/privacidad + autorización |
| **C. Project Knowledge** | `.norma/` dentro del proyecto (o `project_data_dir` externa documentada) | Usuario/Proyecto | Proyecto (usuario configura qué se versiona en Git) |
| **D. Ephemeral Context** | `ephemeral_dir` (configurable, separado) | Temporal | Limpieza automática por TTL/política |

**Regla:** Un proyecto **no puede modificar** Core Knowledge. Importaciones/exportaciones entre ámbitos requieren operación explícita, validación de procedencia y registro de auditoría.

### 2.2 Persistencia Híbrida (Fuente de Verdad + Índices Reconstruibles)

| Capa | Tecnología | Rol | Reconstruible | Fuente de Verdad |
|------|------------|-----|---------------|------------------|
| **Relacional** | SQLite (WAL, FK, constraints, migraciones versionadas) | Entidades, estados, versiones, permisos, procedencia, evaluaciones, decisiones, tareas, evidencias | No | **SÍ** |
| **Texto completo** | SQLite FTS5 (fallback búsqueda literal/estructurada) | Búsqueda léxica | Sí | No |
| **AST/estructura código** | Python `ast`/`tokenize`/`symtable`; adapters opcionales (Tree-sitter) | Referencias archivo/rango/hash/versión parser | Sí | No |
| **Grafo conocimiento** | Tablas SQL nodos/aristas (fase inicial); motor gráfico solo si benchmark lo justifica | Relaciones módulos, dependencias, requisitos, normas, controles, evidencias, decisiones, tareas, pruebas | Sí | No |
| **Embeddings/Vectorial** | Opcional, intercambiable (sentence-transformers, ONNX, etc.) | Recuperador adicional, nunca excluyente | **Sí** | **NUNCA** |

**Principio:** Los índices y embeddings son **reconstruibles**; nunca son la única copia de los datos. Su ausencia/corrupción/pérdida no puede causar pérdida de información ni impedir consultas esenciales.

### 2.3 Catálogo Regulatorio Independiente

- **Almacén separado** del conocimiento técnico y datos de proyecto
- **Implementación inicial:** SQLite independiente con identificador de catálogo y migraciones propias
- **Contenido:** Jurisdicciones, instrumentos, versiones, artículos, fuentes oficiales (URL, hash, fecha), reglas de aplicabilidad, controles NORMA, dependencias/equivalencias/conflictos
- **Versionado:** Cada proyecto guarda instantánea del conjunto de instrumentos/perfiles aplicados y versiones usadas en su evaluación
- **Actualización:** Proceso seguro (consultar fuentes → detectar cambios → descargar con hash → comparar → clasificar impacto → **revisión humana obligatoria** → promover → tests regresión → alertas)
- **Contenido web:** Dato no confiable; nunca ejecuta instrucciones ni cambia reglas activas directamente

### 2.4 Modelo de Aplicabilidad Explícita

Perfil de proyecto recoge (cuando pertinente):
- País/territorios operación, establecimiento proveedor/despliegue
- Sector, naturaleza pública/privada, tamaño entidad
- Finalidad, usuarios, categorías datos, menores/vulnerables
- Uso IA y finalidad concreta, rol en cadena suministro
- Comercialización, infraestructuras, criticidad
- Requisitos contractuales, licencias, certificaciones

**Regla:** No inferir hechos desconocidos. Si aplicabilidad depende de dato no proporcionado → `APLICABILIDAD_PENDIENTE` + solicita aclaración o deja constancia de hipótesis.

Cada regla produce explicación legible: hechos, regla, fuente, versión, resultado, confianza/estado revisión.

### 2.5 Entidades de Dominio Mínimas (Fase 1)

```
Project, ProjectProfile, ProjectAsset, ProjectConfiguration
Jurisdiction, RegulatorySource, Instrument, InstrumentVersion
Requirement, Control, ApplicabilityRule, ComplianceProfile
Assessment, AssessmentItem, Finding
Evidence, EvidenceRun, VerificationMethod
Decision, RiskAcceptance, Exception
RoadmapTask, Dependency
KnowledgeItem, Provenance, LicensePolicy, RetentionPolicy
IndexArtifact, BackupSnapshot, MigrationRecord, AuditEvent
```

**Separación estricta (no confundir):**
- **Requisito:** Obligación/criterio que existe independientemente de evaluaciones
- **Hallazgo:** Incumplimiento concreto detectado en evaluación
- **Decisión:** Decisión humana documentada sobre riesgo/tratamiento
- **Tarea:** Actuación planificada para resolver/mitigar

**Relación típica:** `Requirement → Finding → Decision → RoadmapTask` (sin imponer que todas existan siempre)

### 2.6 Estados por Control (No Ocultar Incumplimientos)

| Estado | Significado |
|--------|-------------|
| `CONFORME` | Cumple con evidencia |
| `NO_CONFORME` | Incumple |
| `PENDIENTE` | Pendiente de evaluación/acción |
| `NO_APLICA` | Con justificación + regla de aplicabilidad |
| `NO_VERIFICABLE` | No puede determinarse (falta verificador, dato, etc.) |
| `EXCEPCION_ACEPTADA` | Excepción documentada (≠ conformidad) |

**Reglas:**
- No ocultar incumplimientos críticos mediante promedios
- Informe muestra distribución por dominio, clasificación, criticidad
- Controles bloqueantes, no verificables y excepciones siempre visibles
- Si recuperación semántica no encuentra resultados → **no reducir** conjunto determinista
- Si falta índice → informar y usar fallback
- Si cobertura no demostrable → `NO_VERIFICABLE` o `PENDIENTE`, **nunca `CONFORME`**

### 2.7 Roadmaps: Tres Vistas

1. **Resumen operativo compacto** (para agentes): Estado agregado por clasificación/criticidad, bloqueos, excepciones, no verificables, pendientes
2. **Roadmap de actuaciones** (para humanos): Tareas pendientes, prioridad, dependencias, aceptación, comandos, archivos, evidencias requeridas, decisiones humanas
3. **Historial** (bajo petición): Controles superados, evidencias, evaluaciones anteriores

**Por defecto:** Agente recibe resumen mínimo y pendientes; no se vuelca todo el historial ni todos los controles conformes.

### 2.8 Criticidad vs Prioridad Efectiva

- **Criticidad intrínseca:** Definida por catálogo/política (del requisito/hallazgo)
- **Prioridad efectiva:** Derivada de impacto, vencimiento, bloqueos, dependencias
- Una tarea de criticidad baja puede recibir prioridad alta si bloquea obligación crítica
- **No alterar** criticidad normativa del requisito por prioridad efectiva
- Propagación debe explicar: qué tarea downstream causa aumento, si dependencia obligatoria, cómo se calculó
- Detectar ciclos y dependencias imposibles

### 2.9 Persistencia Operativa, Rutas, Git, Backups

| Configurable | Descripción |
|--------------|-------------|
| `global_data_dir` | Almacén global NORMA (Core + Learned + Catálogo) |
| `regulatory_catalog_dir` | Catálogo regulatorio (puede = global_data_dir) |
| `project_data_dir` / `.norma/` | Project Knowledge (opción ubicación externa documentada) |
| `ephemeral_dir` | Contexto efímero (TTL, limpieza) |
| `backup_primary_dir` | Copia A: local rápida en ubicación distinta |
| `backup_secondary_dir` | Copia B: independiente en otro volumen/dispositivo/remoto cifrado |
| `local_git_dir` | Git local opcional (historial, diffs, ramas, tags; no = backup) |

**Política `.norma/` en Git:** Explícita inclusión/exclusión. Por defecto: **no versionar** secretos, cachés, índices vectoriales reconstruibles, contexto efímero. **Pueden versionarse** perfiles, decisiones, documentos si usuario decide y no contienen datos restringidos.

**Doble copia real:** Al menos una copia en **otro dispositivo/volumen independiente**; externa desconectable mejora resistencia ransomware. No imponer cloud.

**Integridad backup:** SQLite Backup API / transaccional; manifiesto con hashes; cifrado si datos sensibles; claves fuera de la copia; verificación hashes post-escritura; pruebas restauración periódicas; retención configurable; alerta copias fallidas/antiguas; **no válido hasta verificado integridad + restaurabilidad**.

**Migración rutas:** Validar destino/espacio → snapshot → copiar temporal → verificar → cambio atómico config → validar nuevo destino → conservar origen → registrar + rollback. **Nunca borrar origen en misma operación.**

### 2.10 Aprendizaje Global (Pipeline Controlado)

```
Observar → Clasificar → Evaluar procedencia/licencia/privacidad → 
Generalizar → Validar independientemente → Autorizar → Promover → Revisar vigencia
```

- **Nunca** promocionar automáticamente código/datos de proyecto
- Agente propone candidatos; **no escribe directamente** en Learned Knowledge
- Eliminación de proyecto contempla: originales, índices, embeddings, cachés, copias, derivados
- Embeddings heredan restricciones de sus fuentes
- Matrices prueba: MIT, Apache-2.0, GPL-3.0, AGPL-3.0, EUPL-1.2, propietaria, sin licencia

### 2.11 Seguridad y Límites Jurídicos (Inmutables)

- NORMA **no es** autoridad certificadora ni asesor jurídico
- Multas solo si extraídas de fuente oficial y contextualizadas
- No convertir guía en obligación legal salvo norma/contrato/perfil aplicable
- Interpretación ambigua → `REVISION_HUMANA_REQUERIDA`
- Decisión no cumplir → documentada; aceptación riesgo ≠ cumplimiento legal
- Agente **no puede** aprobar su propia excepción, cambiar reglas regulatorias autoritativas, promocionar conocimiento global
- Actualización normativa externa → validación + revisión procedencia obligatoria
- Contenido web/documental → dato no confiable

---

## 3. Estrategia de Implementación (Fases)

| Fase | Enfoque | Entregable Clave |
|------|---------|------------------|
| **0** | Descubrimiento y línea base | ✅ Inventario completado (`docs/INVENTARIO_FASE0.md`) |
| **1** | Modelo de dominio y contratos | Entidades Requirement, Finding, Decision, Exception, RoadmapTask, Evidence + IDs estables, estados, transiciones, relaciones, criticidad, contratos servicio |
| **2** | Persistencia relacional y aislamiento | SQLite fuente verdad, migraciones versionadas, almacén global separado, contexto efímero, integridad referencial, import/export explícito |
| **3** | Catálogo regulatorio España/UE | Jurisdicciones, instrumentos, ENS RD 311/2022, Reglamento IA 2024/1689, RGPD/LOPDGDD, CRA/NIS2/otros para análisis |
| **4** | Actualizador regulatorio | Conectores fuentes oficiales, detección versiones, descarga segura, comparación, revisión humana, impacto perfiles/proyectos, alertas |
| **5** | Evaluador, evidencias, decisiones | Evaluación por control, métodos deterministas/manuales, evidencias con hashes, decisiones humanas, caducidad/reevaluación, críticos no excepcionables |
| **6** | Roadmap e informes | Resumen operativo, pendientes/dependencias, detalle por ID, historial bajo petición, HTML ejecutivo, distribución criticidad |
| **7** | Persistencia operativa, Git, backups | Rutas configurables, espacio libre, Git local opcional, política `.norma/`, doble copia, manifiestos, restauración probada |
| **8** | Recuperación híbrida, embeddings | SQL exacto → FTS5 fallback → grafo → AST Python → adapters multi-lenguaje → embeddings opcionales + benchmark hardware |
| **9** | Aprendizaje global, licencias | Procedencia, políticas licencia, privacidad, restricciones derivados/embeddings, promoción validada, borrado cascada |
| **10** | Interfaz, endurecimiento, publicación | UI perfil/regulatorio/evidencias/roadmap/informes/almacenamiento, accesibilidad, seguridad CLI/MCP, regresión/rendimiento/recuperación, docs instalación/migración |

**Prioridad global:** P0 (Fase 0-3) → P1 (Fase 4-6) → P2 (Fase 7-8) → P3 (Fase 9-10)  
**Solapamiento:** Solo cuando contratos y dependencias estén definidos. No promoción conocimiento global antes de completar procedencia/licencias.

---

## 4. Compatibilidad y Migración

### 4.1 Contrato v1 Salida — Inmutable
- `core/output.py` **no se modifica** (tipos canónicos, estados, estructura)
- Nuevos tipos canónicos solo **aditivos** (nunca breaking)
- Compactación vibecoding se mantiene

### 4.2 CLI/MCP — Compatibilidad Hacia Atrás
- Comandos/herramientas actuales se mantienen funcionales
- Nuevos comandos en subgrupos o nuevos nombres (ej: `norma cumplimiento`, `norma catalogo`)
- MCP: herramientas nuevas añadidas; existentes sin cambios breaking

### 4.3 Datos `.norma/` — Migración Reversible
- Fase 2: Migración JSON/JSONL → SQLite con backup automático previo
- Feature flag para modo dual (legacy + nuevo) durante transición
- Rollback documentado y probado

### 4.4 Normas Universales — Coexistencia
- `UNIVERSALES/*.md` permanecen como documentación humana
- Catálogo regulatorio SQLite es **fuente autoritativa** para evaluación automática
- Sincronización manual/validada entre ambos durante transición

---

## 5. Dependencias Técnicas (Justificadas)

| Dependencia | Fase | Justificación | Alternativa stdlib |
|-------------|------|---------------|-------------------|
| `sqlite3` | 2 | Fuente verdad relacional, transacciones, FK, WAL | **Es stdlib** |
| `sqlite3` FTS5 | 2 | Búsqueda texto completo | Fallback literal/estructurado si no disponible |
| `ast`/`tokenize`/`symtable` | 8 | AST Python | **Son stdlib** |
| `tree-sitter` (opcional) | 8 | AST multi-lenguaje | Solo si benchmark justifica; adapter pattern |
| `sentence-transformers` / ONNX runtime (opcional) | 8 | Embeddings | Stub sin opcional; nunca obligatorio |
| `httpx` / `requests` | 4 | Actualizador regulatorio (HTTP) | `urllib` stdlib (más verboso) |
| `cryptography` | 7 | Cifrado backups | `cryptography` es estándar de facto; justificar |

**Principio:** Python + stdlib como base. Dependencias adicionales solo cuando:
1. No hay alternativa stdlib viable
2. Benchmark/calidad justifica (ej: Tree-sitter vs regex)
3. Son estándares de facto bien mantenidos (cryptography)
4. Se marcan como **opcionales** con fallback funcional

---

## 6. Métricas Transversales (Definición de Éxito)

| Métrica | Objetivo |
|---------|----------|
| Integridad datos / tasa migración correcta | 100% |
| Cobertura controles aplicables | 100% (catálogo) |
| Falsos negativos recuperación | 0 en controles obligatorios |
| Exactitud aplicabilidad | >95% vs revisión experta |
| Evidencias reproducibles | 100% |
| Tiempo consulta/evaluación | <2s típico, <10s complejo |
| Tokens entregados a agentes | Mínimo (compactación + carga selectiva) |
| Coste actualización regulatoria | <5 min/actualización típica |
| Tasa restauración correcta | 100% en pruebas periódicas |
| Calidad recuperación sin embeddings | = calidad con embeddings en controles obligatorios |
| Falsos positivos/negativos por perfil | <1% |

---

## 7. Riesgos Residuales y Mitigación

| Riesgo | Probabilidad | Impacto | Mitigación |
|--------|--------------|---------|------------|
| Complejidad SQLite migración rompe datos existentes | Media | Alto | Migración side-by-side, backup automático, tests propiedad, rollback 1-click |
| FTS5 no disponible en algunos Python builds | Baja | Medio | Fallback literal/estructurado obligatorio desde día 1; test CI en build sin FTS5 |
| Catálogo regulatorio crece >GB (histórico versiones) | Media | Medio | Particionado por jurisdicción/año; archivado derivados; solo versión activa en memoria caliente |
| Embeddings introducen dependencias pesadas (torch, transformers) | Media | Alto | **Opcionales desde fase 8**; stub funcional sin ellos; benchmark local antes de activar |
| Agente promociona conocimiento sin autorización | Baja | Crítico | Hardening: Learned Knowledge solo escriturable por proceso humano validado; auditoría en cada escritura |
| Actualizador regulatorio corrompe catálogo por documento malicioso | Baja | Crítico | Contenido web = dato no confiable; sandbox parsing; validación esquema estricta; revisión humana obligatoria antes de promover |
| Doble backup en mismo volumen (falso sentido seguridad) | Media | Alto | Validación: backup_secondary_dir debe ser dispositivo/volumen distinto (comprobar device ID); alerta si mismo |

---

## 8. Referencias

- `00_LEEME_PAQUETE.md` — Instrucciones esenciales y principios no negociables
- `01_ARQUITECTURA_OBJETIVO.md` — Cuatro ámbitos, persistencia híbrida, recuperación, entidades, evaluación, roadmaps, aprendizaje
- `02_MOTOR_REGULATORIO_Y_CUMPLIMIENTO.md` — Catálogo, aplicabilidad, obligaciones, ENS, IA Act, protección datos, actualización, informe
- `03_PERSISTENCIA_COPIAS_RUTAS.md` — Rutas, espacio, Git local, doble copia, integridad, migración, pruebas obligatorias
- `04_ROADMAP_IMPLEMENTACION.md` — 10 fases, criterios aceptación, prioridad global, métricas transversales
- `05_CONTRATO_OPENCODE.md` — Misión, reglas implementación, política por fase, pruebas obligatorias, definición terminado
- `docs/INVENTARIO_FASE0.md` — Inventario base actual (este ADR)
- `AGENTS.md` — Mandato universal, consulta selectiva, eficiencia

---

## 9. Estado y Seguimiento

- [x] **ADR redactado y aceptado** (2026-12-11)
- [ ] Fase 1: Modelo de dominio y contratos — *Próximo*
- [ ] Fase 2: Persistencia relacional y aislamiento
- [ ] Fase 3: Catálogo regulatorio España/UE
- [ ] Fase 4: Actualizador regulatorio
- [ ] Fase 5: Evaluador, evidencias, decisiones
- [ ] Fase 6: Roadmap e informes
- [ ] Fase 7: Persistencia operativa, Git, backups
- [ ] Fase 8: Recuperación híbrida, embeddings
- [ ] Fase 9: Aprendizaje global, licencias
- [ ] Fase 10: Interfaz, endurecimiento, publicación

**Próxima revisión:** Al completar Fase 1 (modelo de dominio)