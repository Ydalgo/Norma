# ARQUITECTURA.md — Especificación Técnica NORMA v2

**Versión:** 2.0-DRAFT  
**Fecha:** 2026-12-13  
**Estado:** Especificación técnica consolidada — Pendiente de implementación

---

## 1. Visión general

NORMA evoluciona de un conjunto de normas estáticas y analizadores dispersos a un **sistema de gobernanza normativa dinámico** basado en **base de datos como fuente única de verdad**, **motor de aplicabilidad centralizado**, **generación dirigida por plantillas** y **motor de sincronización centralizado (MSDA)**.

### Principios rectores
- **Fuente única de verdad**: Base de datos normativa versionada como única autoridad.
- **Separación de responsabilidades**: Nueve bases especializadas por ciclo de vida, sensibilidad y confianza.
- **Motor de sincronización centralizado (MSDA)**: Propaga cambios, gestiona dependencias, garantiza consistencia.
- **Generación dirigida por datos**: Artefactos (documentos, baterías, configs, informes) generados desde BD + plantillas.
- **Versionado histórico inmutable**: Snapshots reproducibles, firmados, hash canónico.
- **Seguridad por capas**: Cifrado, control de acceso, integridad, auditoría resistente a manipulaciones.
- **Operación offline-first**: Paquetes firmados, verificación offline, sin dependencias cloud obligatorias.

---

## 2. Decisiones arquitectónicas consolidadas

| Área | Decisión |
|---|---|
| **Almacenamiento** | SQLite archivos independientes (`datos/{dominio}/*.sqlite`) |
| **Identificadores** | **UUIDv7** (RFC 9562, binario BLOB 16 bytes en BD, texto canónico en interfaces) |
| **Catálogo normativo** | Versionado por registro (incremental + estado) + **SemVer por publicación** (MAJOR/MINOR/PATCH) + **Snapshots reproducibles firmados** (hash canónico + firma) |
| **MSDA** | Librería embebida (`norma.msda`) con 6 componentes; interfaz lista para daemon futuro |
| **Verificadores** | Registro autorizado (`VERIFICADORES = {id: callable}`), **nunca** rutas de importación arbitrarias |
| **Automatizaciones** | Reglas declarativas versionadas en BD (nunca código ejecutable) |
| **Eventos** | UUIDv7, JSON versionado, entrega *at-least-once*, acciones idempotentes |
| **Dependencias** | Grafo dirigido acíclico (DAG), detección de ciclos obligatoria |
| **Consistencia** | Transactional Outbox por BD + patrón Outbox en MSDA + validación central |
| **Recuperación** | Reintentos + compensaciones + estados `PENDIENTE/EN_PROCESO/COMPLETADO/COMPLETADO_CON_ADVERTENCIAS/REQUIERE_APROBACION/FALLIDO/BLOQUEADO` |
| **Integridad cross-BD** | Validación central en MSDA (no FKs SQLite entre archivos) |
| **Actualizaciones** | Paquetes firmados, versionados, compatibles, verificables offline |
| **Historial** | No destructivo, reproducible, snapshots firmados con hash canónico |
| **Migraciones** | Independientes por BD, versionadas, testeadas |
| **Conflictos** | Control optimista (versión/rowid) |
| **Paquetes normativos** | Firmados, verificables, compatibles, compatibles offline |

---

## 3. Arquitectura de bases de datos

### 3.1 Estructura de directorios

```
NORMA/
├── datos/
│   ├── normativa/        → norma_catalogo.sqlite
│   ├── proyectos/        → norma_proyectos.sqlite
│   ├── verificacion/     → norma_verificacion.sqlite
│   ├── evidencias/       → norma_evidencias.sqlite
│   ├── conocimiento/     → norma_conocimiento.sqlite
│   ├── generacion/       → norma_generacion.sqlite
│   ├── auditoria/        → norma_auditoria.sqlite
│   ├── seguridad/        → norma_seguridad.sqlite
│   └── automatizacion/   → norma_automatizacion.sqlite
```

### 3.2 Responsabilidades por base

| Base | Responsabilidad | Propietario | Escritura |
|---|---|---|---|
| `norma_catalogo.sqlite` | Catálogo normativo maestro: legislación, obligaciones, controles, versiones | NORMA (solo lectura para consumidores) | Solo NORMA (paquetes firmados) |
| `norma_proyectos.sqlite` | Identidad, perfil, aplicabilidad, excepciones, resultados por proyecto | Proyecto / admin autorizado | Proyecto / admin |
| `norma_verificacion.sqlite` | Baterías, verificadores, ejecuciones, resultados | NORMA / Proyecto | Motor verificación / MSDA |
| `norma_evidencias.sqlite` | Metadatos evidencias, hashes, custodia, retención | Proyecto / Motor verificación | Motor verificación / MSDA |
| `norma_conocimiento.sqlite` | Índices FTS5, grafo dependencias, embeddings (reconstruible) | NORMA | Motor conocimiento / MSDA |
| `norma_generacion.sqlite` | Plantillas, versiones, artefactos generados, hashes | NORMA | Motor generación / MSDA |
| `norma_auditoria.sqlite` | Eventos inmutables, hash encadenado, anclajes integridad | NORMA (append-only) | Solo MSDA / Auditor |
| `norma_seguridad.sqlite` | Políticas, roles, permisos, límites, referencias claves | NORMA / Admin | Admin / MSDA |
| `norma_automatizacion.sqlite` | Eventos, reglas, acciones, ejecuciones, pendientes, aprobaciones | MSDA | Solo MSDA |

### 3.3 Reglas de comunicación entre bases

1. **Identificadores globales UUIDv7** (BLOB 16 bytes en BD, texto canónico en interfaces).
2. **Referencias entre bases, no FKs cruzadas**. SQLite no soporta FKs entre archivos. El MSDA valida integridad referencial.
3. **Versiones explícitas**: Cada evaluación conserva versión catálogo, perfil, pruebas, motor.
4. **Contratos de intercambio**: Cada base expone operaciones y estructuras definidas (JSON Schema).
5. **Dependencias dirigidas**: Una base derivada consulta a otra, nunca modifica su fuente de verdad.
6. **Transactional Outbox** en cada base que emita eventos. Evento + modificación en misma transacción.
7. **MSDA** recoge eventos y coordena operaciones en otras bases.
8. **No escrituras directas** desde módulos ajenos al propietario de cada base.
9. **No ATTACH** como mecanismo habitual de integración.
10. **Migraciones independientes** por base.
11. **Validar integridad referencial cross-BD** desde MSDA.
12. **WAL** donde sea conveniente.

---

## 4. Esquema de identificación y versionado

### 4.1 Identificadores globales: UUIDv7 (RFC 9562)

- **Binario**: BLOB 16 bytes en SQLite (columnas `id BLOB PRIMARY KEY`).
- **Texto canónico**: `0192f0c1-23a4-7123-8abc-123456789abc` (36 chars, RFC 9562).
- **Generación**: `uuid.uuid7()` → `bytes` para BD, `str()` para interfaces.
- **Ordenación temporal**: Sí (timestamp 48 bits + random 74 bits).
- **Interoperabilidad**: RFC 9562, amplio ecosistema.

### 4.2 Versionado catálogo normativo (tres capas)

#### A. Versión por registro (cada obligación/control/requisito)
```sql
version INTEGER          -- Incremental auto-increment
fecha_creacion DATETIME  -- Creación inicial
fecha_vigencia_desde DATE -- Entrada en vigor
fecha_vigencia_hasta DATE -- Fin vigencia (NULL = vigente)
estado TEXT              -- 'borrador' | 'vigente' | 'suspendido' | 'derogado' | 'sustituido'
version_anterior_id UUIDv7 -- Referencia a versión anterior (NULL = primera)
```

#### B. Versión del catálogo completo (SemVer)
```
MAJOR.MINOR.PATCH
MAJOR: Cambios incompatibles en estructura o semántica de datos
MINOR: Incorporación de normas/requisitos/funcionalidades compatibles
PATCH: Correcciones que no alteran semántica ni obligaciones publicadas
```
**Ejemplo**: `1.4.2` — No determina vigencia legal; son conceptos distintos.

#### C. Snapshot reproducible (publicación)
Cada publicación del catálogo genera un snapshot verificable:

| Campo | Función |
|---|---|
| `id` | UUIDv7 de la publicación |
| `version_catalogo` | Versión SemVer (ej. `1.4.2`) |
| `fecha_publicacion` | TIMESTAMP UTC |
| `hash_catalogo` | SHA-256 hex de representación canónica determinista |
| `version_esquema` | Versión esquema SQLite (ej. `1.0`) |
| `cambios` | JSON estructurado: `{altas: [...], modificaciones: [...], bajas: [...]}` |
| `firma` | Ed25519 o P-256 de `hash_catalogo || fecha_publicacion || version_catalogo` |
| `origen` | Procedencia: `oficial` | `paquete_firmado` | `local` |

**Hash canónico**: Calculado sobre representación JSON determinística (claves ordenadas, sin espacios, UTF-8), **no** sobre bytes del archivo SQLite (VACUUM, page layout cambian bytes sin cambiar lógica).

---

## 5. MSDA — Motor de Sincronización, Dependencias y Automatización

### 5.1 Arquitectura del MSDA

```
norma/msda/
├── __init__.py
├── modelos.py            # Dataclasses tipadas
├── eventos.py            # EventStore + TransactionalOutbox
├── reglas.py             # RuleEngine + DAG validation
├── planificador.py       # Topological sort + prioridades + detección ciclos
├── ejecutor.py           # ActionExecutor + transacciones + idempotencia + compensaciones
├── recuperacion.py       # Retry policy, dead letter, compensaciones
├── validacion.py         # Validador consistencia cross-BD + snapshot
├── motor.py              # Fachada MSDA: procesar_evento, procesar_pendientes
└── outbox.py             # TransactionalOutbox helper (por BD)
```

### 5.2 Componentes internos (separación de responsabilidades)

| Componente | Responsabilidad |
|---|---|
| **Registro de eventos** | Detecta y conserva cambios (Transactional Outbox por BD) |
| **Motor de reglas** | Evalúa condiciones, determina automatizaciones activadas |
| **Planificador** | Orden topológico + prioridades + detección ciclos (DAG) |
| **Ejecutor** | Ejecuta acciones autorizadas en transacciones, idempotencia, compensaciones |
| **Gestor de recuperación** | Reintentos, dead letter, compensaciones, dead letter queue |
| **Validador** | Consistencia cross-BD + verificación snapshot + integridad referencial |

### 5.3 Ciclo de vida de un evento

```
Modificación en BD origen
       ↓
Transacción local: MODIFICACIÓN + EVENTO_OUTBOX (misma transacción)
       ↓
MSDA recoge evento (polling o notificación)
       ↓
RuleEngine: evalúa reglas → Acciones a ejecutar + dependencias
       ↓
Planificador: Orden topológico + prioridades + detección ciclos
       ↓
Ejecutor: Para cada acción → Transacción en BD destino + OUTBOX local
       ↓
Validador: Consistencia cross-BD + integridad referencial
       ↓
Estado final: COMPLETADO | COMPLETADO_CON_ADVERTENCIAS | REQUIERE_APROBACION | FALLIDO | BLOQUEADO
```

### 5.4 Estados de sincronización

| Estado | Significado |
|---|---|
| `PENDIENTE` | Evento detectado, pendiente de procesar |
| `EN_PROCESO` | Procesando acciones |
| `COMPLETADO` | Todas las acciones obligatorias terminadas OK |
| `COMPLETADO_CON_ADVERTENCIAS` | Terminó OK pero hay advertencias (requieren atención) |
| `REQUIERE_APROBACION` | Acción bloqueada esperando autorización humana |
| `FALLIDO` | Error en acción obligatoria, requiere intervención |
| `BLOQUEADO` | Bloqueado por dependencia no resuelta o conflicto |

**Nota**: `COMPLETADO_CON_ADVERTENCIAS` ≠ cumplimiento satisfactorio; indica que la automatización terminó pero hay issues que requieren atención.

### 5.5 Reglas de automatización (declarativas, versionadas)

**Almacenamiento**: `norma_automatizacion.sqlite` → tablas `reglas`, `condiciones`, `acciones`, `dependencias`, `versiones_regla`.

**Estructura de una regla** (declarativa, **nunca código ejecutable**):

```json
{
  "id": "RULE_AUT_001",
  "version": 3,
  "evento_origen": "normativa.obligacion.modificada",
  "condiciones": [
    {"campo": "dominio", "operador": "IN", "valor": ["B", "C"]},
    {"campo": "criticidad", "operador": "IN", "valor": ["C0", "C1", "C2"]}
  ],
  "dependencias": ["RULE_AUT_005"],
  "acciones": [
    {"tipo": "recalcular_aplicabilidad", "parametros": {"dominios": ["B", "C"]}},
    {"tipo": "invalidar_baterias", "parametros": {"controles_afectados": true}},
    {"tipo": "notificar_proyectos", "parametros": {"severidad_min": "C2"}}
  ],
  "prioridad": 10,
  "criticidad": "C1",
  "reversible": true,
  "requiere_aprobacion": false,
  "validacion": {"tipo": "consistencia_cross_bd", "parametros": {}}
}
```

**Acciones autorizadas** (predefinidas en código, **nunca código arbitrario**):
- `recalcular_aplicabilidad`
- `invalidar_baterias`
- `regenerar_documento`
- `notificar_proyectos`
- `crear_tarea_revision`
- `marcar_evaluacion_desactualizada`
- `invalidar_indices_conocimiento`
- `solicitar_aprobacion`

### 5.6 Estados de sincronización por cambio

| Estado | Transiciones permitidas |
|---|---|
| `PENDIENTE` | → `EN_PROCESO` |
| `EN_PROCESO` | → `COMPLETADO` \| `COMPLETADO_CON_ADVERTENCIAS` \| `REQUIERE_APROBACION` \| `FALLIDO` \| `BLOQUEADO` |
| `REQUIERE_APROBACION` | → `EN_PROCESO` (tras aprobación) \| `BLOQUEADO` (rechazo) |
| `FALLIDO` | → `PENDIENTE` (reintento) \| `BLOQUEADO` (fallo irrecuperable) |
| `BLOQUEADO` | → `PENDIENTE` (resolución manual) |

### 5.7 Recuperación y consistencia

- **Transactional Outbox** en cada BD origen (evento + modificación en misma transacción).
- **Idempotencia obligatoria**: Acciones reejecutables sin duplicar efectos.
- **Compensaciones**: Acciones reversibles definidas por regla (`reversible: true` + acción compensatoria).
- **Dead Letter Queue**: Eventos fallidos tras N reintentos → `dead_letter` table + alerta.
- **Deadlock detection**: DAG validation previo + timeout por acción + detección ciclos en grafo.
- **Control optimista**: `version` / `rowid` en registros críticos; conflicto → reintento o error.
- **Recuperación tras crash**: Al inicio, MSDA escanea `outbox` + `ejecuciones` en estado `EN_PROCESO` → reintenta o compensa.

---

## 6. Catálogo normativo — Modelo de datos

### 6.1 Entidades principales

#### `legislacion`
```sql
CREATE TABLE legislacion (
    id BLOB PRIMARY KEY,              -- UUIDv7 binario
    nombre TEXT NOT NULL,             -- "AI_ACT", "RGPD", "ENS"
    nombre_corto TEXT,                -- "AI Act", "RGPD", "ENS"
    jurisdiccion TEXT NOT NULL,       -- "EU", "ES", "INT"
    url_oficial TEXT,                 -- URI oficial
    version TEXT,                     -- Versión legislación (ej. "2024/1689")
    fecha_publicacion DATE,           -- Publicación oficial
    fecha_vigencia DATE,              -- Entrada en vigor
    estado TEXT DEFAULT 'vigente',    -- 'vigente' | 'derogada' | 'suspendida'
    descripcion TEXT,
    version_esquema INTEGER DEFAULT 1,
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

#### `obligacion`
```sql
CREATE TABLE obligacion (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    legislacion_id BLOB NOT NULL REFERENCES legislacion(id),
    articulo TEXT NOT NULL,                        -- "Artículo 5.1", "Artículo 32.1"
    apartado TEXT,                                -- "1", "2.a", "3.b.ii"
    titulo TEXT,                                  -- Título descriptivo
    descripcion TEXT NOT NULL,                    -- Texto completo o resumen
    tipo TEXT NOT NULL,                           -- 'LEGAL' | 'REGULATORY' | 'STANDARD' | 'RECOMMENDED' | 'INTERNAL'
    criticidad TEXT NOT NULL,                     -- 'C0' | 'C2' | 'C3' | 'C4' | 'C5'
    dominio TEXT NOT NULL,                        -- 'A'..'P' (dominio normativo)
    aplicabilidad_json TEXT,                      -- JSONLogic condiciones aplicabilidad
    evidencias_requeridas_json TEXT,              -- JSON array tipos evidencia
    controles_asociados_json TEXT,                -- JSON array IDs controles
    estado TEXT DEFAULT 'vigente',                -- 'borrador' | 'vigente' | 'suspendido' | 'derogado' | 'sustituido'
    version INTEGER DEFAULT 1,                    -- Incremental
    version_anterior_id BLOB REFERENCES obligacion(id), -- UUIDv7 binario
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_vigencia_desde DATE,
    fecha_vigencia_hasta DATE,
    FOREIGN KEY (legislacion_id) REFERENCES legislacion(id),
    FOREIGN KEY (version_anterior_id) REFERENCES obligacion(id)
);
CREATE INDEX idx_obligacion_legislacion ON obligacion(legislacion_id);
CREATE INDEX idx_obligacion_dominio ON obligacion(dominio);
CREATE INDEX idx_obligacion_criticidad ON obligacion(criticidad);
CREATE INDEX idx_obligacion_estado ON obligacion(estado);
```

#### `control`
```sql
CREATE TABLE control (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    nombre TEXT NOT NULL,
    descripcion TEXT,
    tipo TEXT NOT NULL,                           -- 'TECNICO' | 'ORGANIZATIVO' | 'DOCUMENTAL' | 'FISICO'
    verificador_id TEXT,                          -- ID en registro autorizado (ej. 'CTRL_IA_001')
    parametros_json TEXT,                         -- JSON parámetros para verificador
    obligaciones_ids_json TEXT,                   -- JSON array IDs obligaciones que cubre
    criticidad TEXT DEFAULT 'C3',                 -- Criticidad por defecto del control
    version INTEGER DEFAULT 1,
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_control_verificador ON control(verificador_id);
```

#### `version_catalogo` (Snapshots reproducibles)
```sql
CREATE TABLE version_catalogo (
    id BLOB PRIMARY KEY,                          -- UUIDv7 publicación
    version_semver TEXT NOT NULL,                 -- "1.4.2"
    fecha_publicacion DATETIME NOT NULL,          -- UTC
    hash_catalogo TEXT NOT NULL,                  -- SHA-256 hex (64 chars)
    version_esquema TEXT NOT NULL,                -- "1.0"
    cambios_json TEXT,                            -- JSON: {altas:[], modificaciones:[], bajas:[]}
    firma TEXT,                                   -- Firma Ed25519/P-256
    origen TEXT DEFAULT 'oficial',                -- 'oficial' | 'paquete_firmado' | 'local'
    esquema_version TEXT,                         -- Versión esquema SQLite usado
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_version_catalogo_fecha ON version_catalogo(fecha_publicacion);
```

#### `paquete_actualizacion` (Distribución offline)
```sql
CREATE TABLE paquete_actualizacion (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    version_paquete TEXT NOT NULL,                -- SemVer paquete
    fecha_creacion DATETIME NOT NULL,
    version_catalogo_desde TEXT,                  -- Versión catálogo base
    version_catalogo_hasta TEXT,                  -- Versión catálogo resultante
    cambios_json TEXT NOT NULL,                   -- Detalle altas/modificaciones/bajas
    dependencias_json TEXT,                       -- Paquetes requeridos previos
    hash_paquete TEXT NOT NULL,                   -- SHA-256 del contenido
    firma TEXT NOT NULL,                          -- Firma del paquete
    compatibilidad_json TEXT,                     -- Reglas compatibilidad
    estado TEXT DEFAULT 'pendiente',              -- 'pendiente' | 'verificado' | 'aplicado' | 'rechazado'
    fecha_aplicacion DATETIME,
    observaciones TEXT
);
```

---

## 7. Proyectos — Modelo de datos

### `norma_proyectos.sqlite`

#### `proyecto`
```sql
CREATE TABLE proyecto (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    nombre TEXT NOT NULL,
    descripcion TEXT,
    version TEXT,                                 -- Versión del proyecto
    lenguaje_base TEXT,                           -- 'python', 'javascript', 'rust', etc.
    tecnologias_json TEXT,                        -- JSON array
    jurisdiccion_json TEXT,                       -- JSON array: ['ES', 'EU']
    sector TEXT,                                  -- 'tecnologia', 'finanzas', 'salud', etc.
    tamano TEXT,                                  -- 'micro' | 'pequena' | 'mediana' | 'grande'
    perfil_seguridad_json TEXT,                   -- Datos para ENS/ISO
    nivel_ens TEXT,                               -- 'basica' | 'media' | 'alta'
    configuracion_json TEXT,                      -- Config completa .norma/config.json
    version_catalogo_aplicable TEXT,              -- Versión catálogo usada
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_ultima_evaluacion DATETIME
);
```

#### `aplicabilidad`
```sql
CREATE TABLE aplicabilidad (
    id BLOB PRIMARY KEY,
    proyecto_id BLOB NOT NULL REFERENCES proyecto(id),
    obligacion_id BLOB NOT NULL,                  -- UUIDv7 binario (ref catálogo)
    estado TEXT NOT NULL,                         -- 'APLICABLE' | 'NO_APLICABLE' | 'CONDICIONAL' | 'VOLUNTARIO' | 'PENDIENTE' | 'EXENTO' | 'DESCONOCIDO'
    justificacion TEXT,                           -- Justificación si NO_APLICABLE/EXENTO
    version_catalogo TEXT NOT NULL,               -- Versión catálogo usada
    fecha_determinacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    responsable_id BLOB,                          -- UUIDv7 responsable
    FOREIGN KEY (proyecto_id) REFERENCES proyecto(id)
);
CREATE INDEX idx_aplicabilidad_proyecto ON aplicabilidad(proyecto_id);
CREATE INDEX idx_aplicabilidad_obligacion ON aplicabilidad(obligacion_id);
```

#### `excepcion`
```sql
CREATE TABLE excepcion (
    id BLOB PRIMARY KEY,
    proyecto_id BLOB NOT NULL REFERENCES proyecto(id),
    obligacion_id BLOB NOT NULL,
    control_id BLOB,                              -- Control relacionado
    justificacion TEXT NOT NULL,
    riesgo_residual_json TEXT,                    -- Análisis riesgo residual
    controles_compensatorios_json TEXT,
    responsable_id BLOB NOT NULL,                 -- Aprobador
    aprobador_id BLOB,                            -- Quién aprueba (puede ser distinto)
    fecha_inicio DATE NOT NULL,
    fecha_fin DATE NOT NULL,                      -- Caducidad obligatoria
    estado TEXT DEFAULT 'pendiente',              -- 'pendiente' | 'aprobada' | 'rechazada' | 'caducada' | 'revocada'
    fecha_aprobacion DATETIME,
    evidencia_json TEXT,                          -- Evidencias de compensación
    FOREIGN KEY (proyecto_id) REFERENCES proyecto(id)
);
```

#### `responsable`
```sql
CREATE TABLE responsable (
    id BLOB PRIMARY KEY,
    nombre TEXT NOT NULL,
    email TEXT,
    rol TEXT,                                     -- 'propietario' | 'aprobador' | 'ejecutor' | 'auditor'
    proyecto_id BLOB REFERENCES proyecto(id),     -- NULL = global
    capacidades_json TEXT                         -- JSON array capacidades
);
```

---

## 8. Verificación — Modelo de datos

### `norma_verificacion.sqlite`

#### `bateria`
```sql
CREATE TABLE bateria (
    id BLOB PRIMARY KEY,
    nombre TEXT NOT NULL UNIQUE,                  -- 'COMPLETAS', 'SEGURIDAD', 'DOCUMENTACION', 'DATOS', ...
    descripcion TEXT,
    checks_json TEXT NOT NULL,                    -- JSON array IDs checks (verificadores)
    perfiles_json TEXT,                           -- JSON array perfiles compatibles
    timeout_segundos INTEGER DEFAULT 300,
    version INTEGER DEFAULT 1,
    estado TEXT DEFAULT 'activa',                 -- 'activa' | 'inactiva' | 'obsoleta'
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

#### `verificador` (Registro autorizado — metadatos, no código)
```sql
CREATE TABLE verificador (
    id TEXT PRIMARY KEY,                          -- 'CTRL_IA_001', 'CTRL_SEC_001'
    nombre TEXT NOT NULL,
    descripcion TEXT,
    modulo TEXT NOT NULL,                         -- 'norma.analyzers.security'
    funcion TEXT NOT NULL,                        -- 'auditar_ia_security'
    version_requerida TEXT,                       -- Versión mínima motor
    parametros_schema_json TEXT,                  -- JSON Schema parámetros
    categorias_proyecto_json TEXT,                -- Proyectos compatibles
    requisitos_previos_json TEXT,                 -- Prerequisitos
    nivel_riesgo TEXT DEFAULT 'bajo',             -- 'bajo' | 'medio' | 'alto' | 'critico'
    capacidades_json TEXT,                        -- Capacidades requeridas
    timeout_maximo_seg INTEGER DEFAULT 300,
    version_minima_motor TEXT,                    -- Versión mínima motor compatible
    estado TEXT DEFAULT 'activo',                 -- 'activo' | 'obsoleto' | 'experimental'
    fecha_registro DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

#### `ejecucion_verificacion`
```sql
CREATE TABLE ejecucion_verificacion (
    id BLOB PRIMARY KEY,
    bateria_id BLOB REFERENCES bateria(id),
    proyecto_id BLOB NOT NULL,                    -- UUIDv7 proyecto
    verificador_id TEXT NOT NULL,                 -- ID verificador
    parametros_json TEXT,                         -- Parámetros usados
    estado TEXT NOT NULL,                         -- 'pendiente' | 'en_proceso' | 'completado' | 'fallido' | 'cancelado'
    resultado_json TEXT,                          -- Resultado estructurado
    evidencias_json TEXT,                         -- JSON array IDs evidencias generadas
    duracion_ms INTEGER,
    error_mensaje TEXT,
    version_motor TEXT,                           -- Versión motor verificación
    version_verificador TEXT,                     -- Versión verificador
    fecha_inicio DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_fin DATETIME
);
CREATE INDEX idx_ejecucion_proyecto ON ejecucion_verificacion(proyecto_id);
CREATE INDEX idx_ejecucion_bateria ON ejecucion_verificacion(bateria_id);
CREATE INDEX idx_ejecucion_fecha ON ejecucion_verificacion(fecha_inicio);
```

#### `bateria_ejecucion` (Ejecución completa de batería)
```sql
CREATE TABLE bateria_ejecucion (
    id BLOB PRIMARY KEY,
    bateria_id BLOB REFERENCES bateria(id),
    proyecto_id BLOB NOT NULL,
    estado TEXT NOT NULL,                         -- 'pendiente' | 'en_proceso' | 'completado' | 'fallido' | 'cancelado'
    resumen_json TEXT,                            -- Resumen agregado
    evidencias_json TEXT,                         -- Evidencias agregadas
    fecha_inicio DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_fin DATETIME,
    version_motor TEXT,
    configuracion_json TEXT                       -- Config usada (perfil, timeouts, etc.)
);
```

---

## 9. Evidencias — Modelo de datos

### `norma_evidencias.sqlite`

#### `evidencia`
```sql
CREATE TABLE evidencia (
    id BLOB PRIMARY KEY,
    proyecto_id BLOB NOT NULL,
    tipo TEXT NOT NULL,                           -- 'documental' | 'tecnica' | 'testigo' | 'pericial' | 'automatica'
    requisito_id BLOB,                            -- Obligación/control relacionado
    prueba_id BLOB,                               -- Ejecución de prueba relacionada
    descripcion TEXT,
    contenido_hash TEXT NOT NULL,                 -- SHA-256 hex
    contenido_ref TEXT,                           -- Ruta, URI o referencia
    ejecutado_por TEXT,                           -- Comando, script, herramienta, persona
    parametros_json TEXT,                         -- Parámetros de ejecución
    entorno_json TEXT,                            -- Entorno de ejecución
    salida_json TEXT,                             -- Salida capturada
    estado TEXT DEFAULT 'recopilada',             -- 'recopilada' | 'validada' | 'rechazada' | 'expirada'
    validado_por BLOB,                            -- UUIDv7 validador
    fecha_recopilacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_validacion DATETIME,
    fecha_expiracion DATETIME,
    clasificacion_confidencialidad TEXT DEFAULT 'interna', -- 'publica' | 'interna' | 'confidencial' | 'restringida'
    retencion_hasta DATE,
    cadena_custodia_json TEXT                     -- JSON array pasos custodia
);
CREATE INDEX idx_evidencia_proyecto ON evidencia(proyecto_id);
CREATE INDEX idx_evidencia_requisito ON evidencia(requisito_id);
CREATE INDEX idx_evidencia_prueba ON evidencia(prueba_id);
CREATE INDEX idx_evidencia_hash ON evidencia(contenido_hash);
```

#### `manifiesto_evidencia` (Integridad y custodia)
```sql
CREATE TABLE manifiesto_evidencia (
    id BLOB PRIMARY KEY,
    evidencia_id BLOB NOT NULL REFERENCES evidencia(id),
    algoritmo_hash TEXT DEFAULT 'SHA-256',
    hash_valor TEXT NOT NULL,
    tamano_bytes INTEGER,
    ruta_almacenamiento TEXT,                     -- Ruta relativa en almacenamiento
    fecha_registro DATETIME DEFAULT CURRENT_TIMESTAMP,
    registrado_por BLOB,                          -- UUIDv7 responsable
    verificado BOOLEAN DEFAULT 0,
    fecha_verificacion DATETIME,
    verificado_por BLOB
);
```

> **Nota**: Los ficheros binarios de evidencia se almacenan en sistema de archivos separado (`datos/evidencias/archivos/`), no en SQLite. La BD almacena metadatos, hashes y referencias.

---

## 10. Conocimiento — Modelo de datos

### `norma_conocimiento.sqlite` (Reconstruible)

#### `indice_fts` (FTS5)
```sql
CREATE VIRTUAL TABLE indice_fts USING fts5(
    contenido,
    tipo,           -- 'norma' | 'obligacion' | 'control' | 'documento' | 'proyecto'
    referencia,     -- UUIDv7 textual
    dominio,
    criticidad,
    tokenize = 'porter unicode61'
);
```

#### `grafo_dependencias`
```sql
CREATE TABLE grafo_dependencias (
    origen_id BLOB NOT NULL,          -- UUIDv7 origen
    destino_id BLOB NOT NULL,         -- UUIDv7 destino
    tipo_relacion TEXT NOT NULL,      -- 'depende_de' | 'equivalente_a' | 'deriva_de' | 'sustituye_a' | 'conflicta_con'
    peso REAL DEFAULT 1.0,
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (origen_id, destino_id, tipo_relacion)
);
CREATE INDEX idx_grafo_origen ON grafo_dependencias(origen_id);
CREATE INDEX idx_grafo_destino ON grafo_dependencias(destino_id);
```

#### `indice_simbolos` (AST symbols)
```sql
CREATE TABLE indice_simbolos (
    id BLOB PRIMARY KEY,
    proyecto_id BLOB,
    archivo TEXT,
    simbolo TEXT,
    tipo_simbolo TEXT,        -- 'function' | 'class' | 'constant' | 'variable'
    linea_inicio INTEGER,
    linea_fin INTEGER,
    hash_contenido TEXT,
    fecha_indexacion DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

#### `embeddings` (Opcional, reconstruible)
```sql
CREATE TABLE embeddings (
    id BLOB PRIMARY KEY,
    entidad_id BLOB NOT NULL,       -- UUIDv7 entidad referenciada
    tipo_entidad TEXT,              -- 'obligacion' | 'control' | 'documento'
    modelo TEXT,                    -- 'sentence-transformers/all-MiniLM-L6-v2'
    vector BLOB,                    -- BLOB serializado (float32 array)
    dimension INTEGER,
    fecha_generacion DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

#### `metadatos_indexacion` (Versiones)
```sql
CREATE TABLE metadatos_indexacion (
    clave TEXT PRIMARY KEY,
    valor TEXT,
    fecha_actualizacion DATETIME DEFAULT CURRENT_TIMESTAMP
);
-- Claves: 'version_esquema', 'ultima_indexacion', 'modelo_embeddings', 'version_catalogo_indexado'
```

> **Nota**: `norma_conocimiento.sqlite` es **reconstruible** desde fuentes primarias. Nunca es la única copia de un requisito.

---

## 11. Generación — Modelo de datos

### `norma_generacion.sqlite`

#### `plantilla`
```sql
CREATE TABLE plantilla (
    id BLOB PRIMARY KEY,
    nombre TEXT NOT NULL UNIQUE,              -- 'informe_ejecutivo', 'roadmap_md', 'changelog_md'
    tipo_salida TEXT NOT NULL,                -- 'markdown' | 'html' | 'json' | 'yaml' | 'pdf'
    descripcion TEXT,
    contenido_template TEXT NOT NULL,         -- Jinja2 template
    version INTEGER DEFAULT 1,
    hash_contenido TEXT,                      -- SHA-256 del template
    variables_schema_json TEXT,               -- JSON Schema variables esperadas
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

#### `artefacto_generado`
```sql
CREATE TABLE artefacto_generado (
    id BLOB PRIMARY KEY,
    plantilla_id BLOB NOT NULL REFERENCES plantilla(id),
    proyecto_id BLOB,
    parametros_json TEXT,                     -- Variables usadas
    ruta_salida TEXT,                         -- Ruta relativa generada
    hash_salida TEXT,                         -- SHA-256 del artefacto
    tamano_bytes INTEGER,
    version_plantilla INTEGER,                -- Versión plantilla usada
    hash_plantilla TEXT,                      -- Hash plantilla en momento de generación
    version_motor_generacion TEXT,            -- Versión generador
    fecha_generacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    generado_por BLOB                         -- UUIDv7 usuario/proceso
);
CREATE INDEX idx_artefacto_proyecto ON artefacto_generado(proyecto_id);
CREATE INDEX idx_artefacto_plantilla ON artefacto_generado(plantilla_id);
```

#### `esquema_generacion` (Configuración de generación por tipo)
```sql
CREATE TABLE esquema_generacion (
    id BLOB PRIMARY KEY,
    tipo_artefacto TEXT NOT NULL UNIQUE,      -- 'informe_ejecutivo', 'roadmap_md', 'changelog_md'
    plantilla_id BLOB REFERENCES plantilla(id),
    parametros_por_defecto_json TEXT,
    validacion_salida_json TEXT,              -- JSON Schema validación salida
    hooks_pre_generacion_json TEXT,           -- Acciones previas
    hooks_post_generacion_json TEXT,          -- Acciones posteriores
    version INTEGER DEFAULT 1
);
```

---

## 12. Auditoría — Modelo de datos

### `norma_auditoria.sqlite` (Inmutable, append-only, hash encadenado)

#### `evento_auditoria`
```sql
CREATE TABLE evento_auditoria (
    id BLOB PRIMARY KEY,                      -- UUIDv7
    tipo_evento TEXT NOT NULL,                -- 'creacion' | 'modificacion' | 'eliminacion' | 'evaluacion' | 'aprobacion' | 'excepcion' | 'automatizacion' | 'generacion' | 'importacion' | 'exportacion'
    entidad_tipo TEXT NOT NULL,               -- 'obligacion' | 'proyecto' | 'control' | 'evaluacion' | 'excepcion' | 'evidencia' | 'plantilla' | 'regla_automatizacion' | 'paquete_actualizacion'
    entidad_id BLOB NOT NULL,                 -- UUIDv7 entidad afectada
    version_entidad INTEGER,                  -- Versión entidad tras cambio
    accion TEXT NOT NULL,                     -- 'CREATE' | 'UPDATE' | 'DELETE' | 'EVALUATE' | 'APPROVE' | 'REVOKE' | 'GENERATE' | 'SYNC'
    actor_tipo TEXT NOT NULL,                 -- 'usuario' | 'sistema' | 'automatizacion' | 'paquete_actualizacion'
    actor_id BLOB,                            -- UUIDv7 actor (usuario, sistema, regla)
    cambios_json TEXT,                        -- Diff: {campo: {antes, despues}}
    estado_anterior_json TEXT,                -- Snapshot estado anterior (opcional)
    estado_nuevo_json TEXT,                   -- Snapshot estado nuevo (opcional)
    hash_anterior TEXT,                       -- Hash encadenado evento anterior
    hash_actual TEXT NOT NULL,                -- SHA-256(this_row || hash_anterior)
    fecha DATETIME DEFAULT CURRENT_TIMESTAMP,
    metadata_json TEXT                        -- Contexto adicional
);
CREATE INDEX idx_auditoria_entidad ON evento_auditoria(entidad_tipo, entidad_id);
CREATE INDEX idx_auditoria_fecha ON evento_auditoria(fecha);
CREATE INDEX idx_auditoria_hash ON evento_auditoria(hash_actual);
```

#### `ancla_integridad` (Anclajes externos)
```sql
CREATE TABLE ancla_integridad (
    id BLOB PRIMARY KEY,
    fecha DATETIME NOT NULL,
    hash_ultimo_evento TEXT NOT NULL,         -- Hash del último evento en cadena
    ancla_externa TEXT,                       -- Hash en blockchain, log externo, etc.
    tipo_ancla TEXT,                          -- 'timestamp' | 'blockchain' | 'log_externo' | 'manual'
    verificado BOOLEAN DEFAULT 0,
    fecha_verificacion DATETIME
);
```

> **Importante**: `norma_auditoria.sqlite` es **append-only**. Nunca `UPDATE` ni `DELETE`. `hash_actual = SHA256(row_data || hash_anterior)`. Cualquier rotura en la cadena detecta manipulación.

---

## 13. Configuración y Seguridad

### `norma_seguridad.sqlite`

#### `politica_autorizacion`
```sql
CREATE TABLE politica_autorizacion (
    id BLOB PRIMARY KEY,
    nombre TEXT NOT NULL UNIQUE,
    descripcion TEXT,
    reglas_json TEXT NOT NULL,                -- Reglas RBAC/ABAC en JSON
    version INTEGER DEFAULT 1,
    estado TEXT DEFAULT 'activa',             -- 'activa' | 'inactiva' | 'borrador'
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

#### `rol`
```sql
CREATE TABLE rol (
    id BLOB PRIMARY KEY,
    nombre TEXT NOT NULL UNIQUE,              -- 'admin' | 'auditor' | 'desarrollador' | 'aprobador' | 'visualizador'
    descripcion TEXT,
    capacidades_json TEXT NOT NULL,           -- JSON array capacidades
    politica_id BLOB REFERENCES politica_autorizacion(id),
    jerarquia INTEGER DEFAULT 0,              -- Para herencia de roles
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

#### `permiso`
```sql
CREATE TABLE permiso (
    id BLOB PRIMARY KEY,
    recurso TEXT NOT NULL,                    -- 'proyecto' | 'catalogo' | 'evidencia' | 'auditoria' | 'configuracion'
    accion TEXT NOT NULL,                     -- 'crear' | 'leer' | 'actualizar' | 'eliminar' | 'aprobar' | 'ejecutar' | 'auditar'
    condiciones_json TEXT,                    -- Condiciones ABAC (JSONLogic)
    rol_id BLOB REFERENCES rol(id),
    proyecto_id BLOB,                         -- NULL = global
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

#### `referencia_clave` (Referencias a claves externas — **nunca claves privadas**)
```sql
CREATE TABLE referencia_clave (
    id BLOB PRIMARY KEY,
    nombre TEXT NOT NULL,
    tipo TEXT NOT NULL,                       -- 'ed25519_pub' | 'p256_pub' | 'rsa_pub' | 'simetrica_ref' | 'certificado_x509'
    proposito TEXT,                           -- 'firma_paquetes' | 'firma_auditoria' | 'cifrado_evidencias' | 'autenticacion_mcp'
    almacenamiento TEXT,                      -- 'os_keyring' | 'hsm' | 'archivo_cifrado' | 'vault_externo'
    referencia_externa TEXT,                  -- Identificador en almacén externo
    algoritmo TEXT,                           -- 'Ed25519' | 'ES256' | 'RSA-OAEP' | 'AES-256-GCM'
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_rotacion DATE,                      -- Próxima rotación programada
    estado TEXT DEFAULT 'activa'              -- 'activa' | 'rotada' | 'revocada' | 'expirada'
);
```

#### `configuracion_modulo` (Módulos autorizados)
```sql
CREATE TABLE configuracion_modulo (
    id BLOB PRIMARY KEY,
    modulo TEXT NOT NULL UNIQUE,              -- 'norma.analyzers.security' | 'norma.generadores.documento'
    version_minima TEXT,                      -- Versión mínima compatible
    version_maxima TEXT,                      -- Versión máxima (exclusiva)
    capacidades_requeridas_json TEXT,         -- Capacidades que necesita el módulo
    estado TEXT DEFAULT 'autorizado',         -- 'autorizado' | 'suspendido' | 'revocado'
    fecha_autorizacion DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

> **Regla**: **Nunca** almacenar claves privadas, contraseñas, tokens en esta BD. Referencias al almacén seguro del SO (Windows Credential Manager, Linux keyring, macOS Keychain, HSM).

---

## 14. Automatización — Modelo de datos

### `norma_automatizacion.sqlite`

#### `evento`
```sql
CREATE TABLE evento (
    id BLOB PRIMARY KEY,                      -- UUIDv7
    tipo_evento TEXT NOT NULL,                -- 'creacion' | 'actualizacion' | 'eliminacion' | 'cambio_estado' | 'evaluacion' | 'aprobacion' | 'paquete_aplicado'
    origen_base TEXT NOT NULL,                -- 'catalogo' | 'proyectos' | 'verificacion' | 'evidencias' | 'conocimiento' | 'generacion' | 'auditoria' | 'seguridad' | 'configuracion'
    entidad_tipo TEXT NOT NULL,               -- Tipo entidad origen
    entidad_id BLOB NOT NULL,                 -- UUIDv7 entidad
    version_entidad INTEGER,                  -- Versión tras cambio
    accion TEXT NOT NULL,                     -- 'CREATE' | 'UPDATE' | 'DELETE' | 'STATE_CHANGE' | 'APPROVE' | 'REVOKE' | 'GENERATE' | 'SYNC'
    actor_tipo TEXT NOT NULL,                 -- 'usuario' | 'sistema' | 'automatizacion' | 'paquete_actualizacion'
    actor_id BLOB,                            -- UUIDv7 actor
    cambios_json TEXT,                        -- Diff: {campo: {antes, despues}}
    metadata_json TEXT,                       -- Contexto adicional
    hash_evento TEXT NOT NULL,                -- SHA-256 del evento (para deduplicación)
    fecha DATETIME DEFAULT CURRENT_TIMESTAMP,
    procesado BOOLEAN DEFAULT 0,              -- Si MSDA ya lo procesó
    fecha_procesado DATETIME
);
CREATE INDEX idx_evento_fecha ON evento(fecha);
CREATE INDEX idx_evento_entidad ON evento(entidad_tipo, entidad_id);
CREATE INDEX idx_evento_procesado ON evento(procesado);
```

#### `regla_automatizacion`
```sql
CREATE TABLE regla_automatizacion (
    id BLOB PRIMARY KEY,
    identificador TEXT NOT NULL UNIQUE,       -- 'RULE_AUT_001'
    version INTEGER DEFAULT 1,
    nombre TEXT,
    descripcion TEXT,
    evento_origen TEXT NOT NULL,              -- Tipo evento que activa
    condiciones_json TEXT,                    -- JSONLogic condiciones activación
    dependencias_json TEXT,                   -- JSON array IDs reglas precedentes
    acciones_json TEXT NOT NULL,              -- JSON array acciones autorizadas
    prioridad INTEGER DEFAULT 10,             -- Menor = mayor prioridad
    criticidad TEXT DEFAULT 'C3',             -- 'C0'..'C5'
    reversible BOOLEAN DEFAULT 1,
    requiere_aprobacion BOOLEAN DEFAULT 0,
    validacion_json TEXT,                     -- Config validación post-ejecución
    estado TEXT DEFAULT 'activa',             -- 'activa' | 'inactiva' | 'borrador' | 'obsoleta'
    version_regla INTEGER DEFAULT 1,
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

#### `accion_regla` (Acciones autorizadas — declarativas)
```sql
CREATE TABLE accion_regla (
    id BLOB PRIMARY KEY,
    regla_id BLOB NOT NULL REFERENCES regla_automatizacion(id),
    orden INTEGER NOT NULL,                   -- Orden de ejecución
    tipo_accion TEXT NOT NULL,                -- 'recalcular_aplicabilidad' | 'invalidar_baterias' | 'regenerar_documento' | ...
    parametros_json TEXT,                     -- Parámetros declarativos
    condicion_json TEXT,                      -- Condición adicional (JSONLogic)
    reversible BOOLEAN DEFAULT 1,
    accion_compensatoria_json TEXT,           -- Acción compensatoria si falla
    requiere_aprobacion BOOLEAN DEFAULT 0,
    timeout_segundos INTEGER DEFAULT 300,
    estado TEXT DEFAULT 'pendiente',          -- 'pendiente' | 'ejecutada' | 'fallida' | 'compensada'
    fecha_ejecucion DATETIME
);
```

#### `ejecucion_automatizacion`
```sql
CREATE TABLE ejecucion_automatizacion (
    id BLOB PRIMARY KEY,
    regla_id BLOB NOT NULL REFERENCES regla_automatizacion(id),
    evento_id BLOB NOT NULL REFERENCES evento(id),
    estado TEXT NOT NULL,                     -- 'pendiente' | 'en_proceso' | 'completado' | 'completado_con_advertencias' | 'requiere_aprobacion' | 'fallido' | 'bloqueado'
    accion_actual_id BLOB,                    -- ID acción en ejecución
    acciones_completadas_json TEXT,           -- IDs acciones completadas
    advertencias_json TEXT,                   -- Advertencias generadas
    error_mensaje TEXT,
    fecha_inicio DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_fin DATETIME,
    duracion_ms INTEGER
);
CREATE INDEX idx_ejecucion_regla ON ejecucion_automatizacion(regla_id);
CREATE INDEX idx_ejecucion_evento ON ejecucion_automatizacion(evento_id);
CREATE INDEX idx_ejecucion_estado ON ejecucion_automatizacion(estado);
```

#### `tarea_pendiente` (Cola de trabajo MSDA)
```sql
CREATE TABLE tarea_pendiente (
    id BLOB PRIMARY KEY,
    tipo TEXT NOT NULL,                       -- 'ejecutar_regla' | 'reintentar' | 'compensar' | 'validar' | 'aprobar'
    prioridad INTEGER DEFAULT 10,
    payload_json TEXT NOT NULL,               -- Datos necesarios para ejecutar
    regla_id BLOB,                            -- Regla asociada
    evento_id BLOB,                           -- Evento origen
    intentos INTEGER DEFAULT 0,
    max_intentos INTEGER DEFAULT 3,
    estado TEXT DEFAULT 'pendiente',          -- 'pendiente' | 'en_proceso' | 'completada' | 'fallida' | 'cancelada'
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_programada DATETIME,                -- Para ejecución diferida
    fecha_inicio DATETIME,
    fecha_fin DATETIME,
    error_mensaje TEXT
);
CREATE INDEX idx_tarea_estado ON tarea_pendiente(estado);
CREATE INDEX idx_tarea_programada ON tarea_pendiente(fecha_programada);
```

#### `aprobacion` (Autorizaciones humanas)
```sql
CREATE TABLE aprobacion (
    id BLOB PRIMARY KEY,
    tarea_id BLOB NOT NULL REFERENCES tarea_pendiente(id),
    aprobador_id BLOB NOT NULL,               -- UUIDv7 aprobador
    decision TEXT NOT NULL,                   -- 'aprobado' | 'rechazado' | 'solicita_cambios'
    justificacion TEXT,
    fecha_solicitud DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_decision DATETIME
);
```

#### `reintento` (Gestión de reintentos)
```sql
CREATE TABLE reintento (
    id BLOB PRIMARY KEY,
    ejecucion_id BLOB NOT NULL REFERENCES ejecucion_automatizacion(id),
    accion_id BLOB,                           -- Acción que se reintenta
    numero_intento INTEGER NOT NULL,
    error_mensaje TEXT,
    fecha_intento DATETIME DEFAULT CURRENT_TIMESTAMP,
    resultado TEXT                            -- 'exitoso' | 'fallido' | 'parcial'
);
```

#### `validacion` (Verificaciones post-ejecución)
```sql
CREATE TABLE validacion (
    id BLOB PRIMARY KEY,
    ejecucion_id BLOB NOT NULL REFERENCES ejecucion_automatizacion(id),
    tipo_validacion TEXT NOT NULL,            -- 'consistencia_cross_bd' | 'integridad_referencial' | 'esquema' | 'regla_personalizada'
    parametros_json TEXT,
    estado TEXT,                              -- 'pendiente' | 'exitosa' | 'fallida' | 'advertencia'
    resultado_json TEXT,
    fecha DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

#### `incidencia_automatizacion` (Errores y conflictos)
```sql
CREATE TABLE incidencia_automatizacion (
    id BLOB PRIMARY KEY,
    ejecucion_id BLOB REFERENCES ejecucion_automatizacion(id),
    tipo TEXT NOT NULL,                       -- 'ciclo_dependencias' | 'conflicto_concurrencia' | 'timeout' | 'validacion_fallida' | 'aprobacion_requerida' | 'accion_fallida'
    severidad TEXT,                           -- 'baja' | 'media' | 'alta' | 'critica'
    descripcion TEXT,
    datos_json TEXT,                          -- Datos para diagnóstico
    estado TEXT DEFAULT 'abierta',            -- 'abierta' | 'en_proceso' | 'resuelta' | 'cerrada'
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_resolucion DATETIME
);
```

#### `version_regla` (Historial de reglas)
```sql
CREATE TABLE version_regla (
    id BLOB PRIMARY KEY,
    regla_id BLOB NOT NULL REFERENCES regla_automatizacion(id),
    version INTEGER NOT NULL,
    cambios_json TEXT,                        -- Qué cambió
    autor_id BLOB,                            -- Quién modificó
    fecha DATETIME DEFAULT CURRENT_TIMESTAMP,
    hash_contenido TEXT                       -- Hash de la definición completa
);
```

---

## 15. Motor MSDA — Especificación de implementación

### 15.1 `norma/msda/modelos.py` — Dataclasses tipadas

```python
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID

class TipoEvento(str, Enum):
    CREACION = "creacion"
    ACTUALIZACION = "actualizacion"
    ELIMINACION = "eliminacion"
    CAMBIO_ESTADO = "cambio_estado"
    EVALUACION = "evaluacion"
    APROBACION = "aprobacion"
    PAQUETE_APLICADO = "paquete_aplicado"

class EstadoSincronizacion(str, Enum):
    PENDIENTE = "pendiente"
    EN_PROCESO = "en_proceso"
    COMPLETADO = "completado"
    COMPLETADO_CON_ADVERTENCIAS = "completado_con_advertencias"
    REQUIERE_APROBACION = "requiere_aprobacion"
    FALLIDO = "fallido"
    BLOQUEADO = "bloqueado"

class TipoAccion(str, Enum):
    RECALCULAR_APLICABILIDAD = "recalcular_aplicabilidad"
    INVALIDAR_BATERIAS = "invalidar_baterias"
    REGENERAR_DOCUMENTO = "regenerar_documento"
    NOTIFICAR_PROYECTOS = "notificar_proyectos"
    CREAR_TAREA_REVISION = "crear_tarea_revision"
    MARCAR_EVALUACION_DESACTUALIZADA = "marcar_evaluacion_desactualizada"
    INVALIDAR_INDICES_CONOCIMIENTO = "invalidar_indices_conocimiento"
    SOLICITAR_APROBACION = "solicitar_aprobacion"

@dataclass
class Evento:
    id: UUID
    tipo_evento: str
    origen_base: str
    entidad_tipo: str
    entidad_id: UUID
    version_entidad: int
    accion: str
    actor_tipo: str
    actor_id: Optional[UUID]
    cambios: dict
    metadata: dict
    hash_evento: str
    fecha: datetime
    procesado: bool = False
    fecha_procesado: Optional[datetime] = None

@dataclass
class ReglaAutomatizacion:
    id: UUID
    identificador: str
    version: int
    nombre: str
    descripcion: str
    evento_origen: str
    condiciones: dict  # JSONLogic
    dependencias: list[UUID]
    acciones: list[dict]
    prioridad: int
    criticidad: str
    reversible: bool
    requiere_aprobacion: bool
    validacion: dict
    estado: str
    version_regla: int

@dataclass
class AccionRegla:
    id: UUID
    regla_id: UUID
    orden: int
    tipo_accion: TipoAccion
    parametros: dict
    condicion: dict
    reversible: bool
    accion_compensatoria: Optional[dict]
    requiere_aprobacion: bool
    timeout_segundos: int
    estado: str

@dataclass
class EjecucionAutomatizacion:
    id: UUID
    regla_id: UUID
    evento_id: UUID
    estado: str
    accion_actual_id: Optional[UUID]
    acciones_completadas: list[UUID]
    advertencias: list[str]
    error_mensaje: Optional[str]
    fecha_inicio: datetime
    fecha_fin: Optional[datetime] = None
    duracion_ms: Optional[int] = None

@dataclass
class TareaPendiente:
    id: UUID
    tipo: str
    prioridad: int
    payload: dict
    regla_id: Optional[UUID]
    evento_id: Optional[UUID]
    intentos: int
    max_intentos: int
    estado: str
    fecha_creacion: datetime
    fecha_programada: Optional[datetime] = None
    fecha_inicio: Optional[datetime] = None
    fecha_fin: Optional[datetime] = None
    error_mensaje: Optional[str] = None
```

### 6.2 `eventos.py` — EventStore + TransactionalOutbox

```python
# norma/msda/eventos.py
from __future__ import annotations
import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Optional
from uuid import UUID, uuid7

from .modelos import Evento, TipoEvento, EstadoSincronizacion

class EventStore:
    """Gestión de eventos y Transactional Outbox por base de datos."""
    
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self._lock = threading.RLock()
        self._init_schema()
    
    def _init_schema(self):
        """Crea tabla outbox si no existe."""
        with self._conexion() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS outbox (
                    id BLOB PRIMARY KEY,
                    evento_json TEXT NOT NULL,
                    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
                    procesado BOOLEAN DEFAULT 0,
                    fecha_procesado DATETIME,
                    intentos INTEGER DEFAULT 0,
                    max_intentos INTEGER DEFAULT 5,
                    error_mensaje TEXT
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_outbox_procesado ON outbox(procesado)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_outbox_fecha ON outbox(fecha_creacion)")
            conn.commit()
    
    @contextmanager
    def _conexion(self):
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    
    def emitir(self, evento: Evento) -> None:
        """Inserta evento en outbox dentro de transacción del llamador."""
        # El llamador debe pasarnos su conexión activa
        raise NotImplementedError("Usar emitir_en_transaccion(conexion, evento)")
    
    def emitir_en_transaccion(self, conn: sqlite3.Connection, evento: Evento) -> None:
        """Inserta en outbox dentro de transacción existente."""
        conn.execute("""
            INSERT INTO outbox (id, evento_json, fecha_creacion)
            VALUES (?, ?, ?)
        """, (
            evento.id.bytes_le,
            json.dumps(self._evento_a_dict(evento), ensure_ascii=False),
            evento.fecha.isoformat()
        ))
    
    def _evento_a_dict(self, e: Evento) -> dict:
        return {
            "id": str(e.id),
            "tipo_evento": e.tipo_evento,
            "origen_base": e.origen_base,
            "entidad_tipo": e.entidad_tipo,
            "entidad_id": str(e.entidad_id),
            "version_entidad": e.version_entidad,
            "accion": e.accion,
            "actor_tipo": e.actor_tipo,
            "actor_id": str(e.actor_id) if e.actor_id else None,
            "cambios": e.cambios,
            "metadata": e.metadata,
            "hash_evento": e.hash_evento,
            "fecha": e.fecha.isoformat()
        }
    
    def obtener_pendientes(self, limite: int = 100) -> list[Evento]:
        with self._conexion() as conn:
            rows = conn.execute(
                "SELECT evento_json FROM outbox WHERE procesado = 0 ORDER BY fecha_creacion LIMIT ?",
                (limite,)
            ).fetchall()
            return [json.loads(r["evento_json"]) for r in rows]
    
    def marcar_procesado(self, evento_id: bytes, exito: bool, error: str = "") -> None:
        with self._conexion() as conn:
            if exito:
                conn.execute(
                    "UPDATE outbox SET procesado = 1, fecha_procesado = ? WHERE id = ?",
                    (datetime.utcnow().isoformat(), evento_id)
                )
            else:
                conn.execute(
                    "UPDATE outbox SET intentos = intentos + 1, error_mensaje = ? WHERE id = ?",
                    (str(e), evento_id)
                )
            conn.commit()
    
    def limpiar_procesados(self, dias: int = 30) -> int:
        with self._conexion() as conn:
            cursor = conn.execute(
                "DELETE FROM outbox WHERE procesado = 1 AND fecha_procesado < datetime('now', ?)",
                (f"-{dias} days",)
            )
            return cursor.rowcount
```

### 6.3 `reglas.py` — RuleEngine + DAG Validation

```python
# norma/msda/reglas.py
from __future__ import annotations
import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional
from uuid import UUID
import jsonlogic

from .modelos import ReglaAutomatizacion, AccionRegla, TipoAccion

class RuleEngine:
    """Motor de reglas: evalúa condiciones, resuelve dependencias, detecta ciclos."""
    
    def __init__(self, db_automatizacion: Path):
        self.db_path = Path(db_automatizacion)
        self._init_schema()
    
    def _init_schema(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("PRAGMA foreign_keys = ON")
            # Tablas ya creadas por migración 09_automatizacion.sql
    
    def cargar_reglas_activas(self) -> list[dict]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT r.*, 
                       json_group_array(json_object(
                           'id', a.id, 'orden', a.orden, 'tipo', a.tipo_accion,
                           'parametros', a.parametros_json, 'condicion', a.condicion_json,
                           'reversible', a.reversible, 'compensacion', a.accion_compensatoria_json,
                           'requiere_aprobacion', a.requiere_aprobacion, 'timeout', a.timeout_segundos
                       )) as acciones_json
                FROM regla_automatizacion r
                LEFT JOIN accion_regla a ON a.regla_id = r.id
                WHERE r.estado = 'activa'
                GROUP BY r.id
                ORDER BY r.prioridad, r.id
            """).fetchall()
            return [dict(r) for r in rows]
    
    def evaluar_condiciones(self, regla: dict, evento: dict, contexto: dict) -> bool:
        """Evalúa JSONLogic condiciones contra evento + contexto."""
        condiciones = regla.get("condiciones_json")
        if not condiciones:
            return True
        try:
            ctx = {"evento": evento, "contexto": contexto}
            return jsonlogic.jsonLogic(json.loads(condiciones), ctx)
        except Exception:
            return False
    
    def obtener_acciones(self, regla_id: UUID) -> list[AccionRegla]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT * FROM accion_regla WHERE regla_id = ? ORDER BY orden
            """, (str(regla_id),)).fetchall()
            return [self._row_a_accion(r) for r in rows]
    
    def _row_a_accion(self, row) -> dict:
        return {
            "id": UUID(bytes_le=row["id"]),
            "orden": row["orden"],
            "tipo_accion": row["tipo_accion"],
            "parametros": json.loads(row["parametros_json"] or "{}"),
            "condicion": json.loads(row["condicion_json"] or "{}"),
            "reversible": bool(row["reversible"]),
            "compensacion": json.loads(row["accion_compensatoria_json"] or "{}"),
            "requiere_aprobacion": bool(row["requiere_aprobacion"]),
            "timeout_segundos": row["timeout_segundos"]
        }
    
    def validar_dag(self, reglas: list[dict]) -> tuple[bool, list[str]]:
        """Valida que el grafo de dependencias no tiene ciclos."""
        # Kahn's algorithm
        grafo = {r["id"]: set(json.loads(r["dependencias_json"] or "[]")) for r in reglas}
        indegree = {nid: 0 for nid in grafo}
        for nid, deps in grafo.items():
            for dep in deps:
                if dep in indegree:
                    indegree[dep] += 1
        
        cola = [nid for nid, deg in indegree.items() if deg == 0]
        ordenados = []
        
        while cola:
            nid = cola.pop()
            ordenados.append(nid)
            for otro, deps in grafo.items():
                if nid in deps:
                    indegree[otro] -= 1
                    if indegree[otro] == 0:
                        cola.append(otro)
        
        if len(ordenados) != len(grafo):
            # Hay ciclo
            restantes = set(grafo.keys()) - set(ordenados)
            return False, [f"Ciclo detectado involucrando: {', '.join(restantes)}"]
        return True, []
```

### 6.3 `planificador.py` — Planificador topológico

```python
# norma/msda/planificador.py
from __future__ import annotations
from dataclasses import dataclass
from typing import Any
from uuid import UUID

@dataclass
class PlanEjecucion:
    regla_id: str
    acciones: list[dict]  # Acciones en orden de ejecución
    dependencias_resueltas: list[str]  # IDs reglas precedentes completadas

class Planificador:
    """Calcula orden de ejecución respetando dependencias y prioridades."""
    
    def __init__(self, rule_engine):
        self.rule_engine = rule_engine
    
    def planificar(self, reglas_activadas: list[dict]) -> list[dict]:
        """Devuelve lista de reglas en orden de ejecución."""
        # Ya vienen ordenadas por prioridad del RuleEngine
        # Aquí resolvemos dependencias entre las activadas
        ids_activados = {r["id"] for r in reglas_activadas}
        
        # Filtrar dependencias solo a reglas también activadas
        for r in reglas_activadas:
            deps = json.loads(r.get("dependencias_json", "[]"))
            r["_deps_filtradas"] = [d for d in deps if d in ids_activados]
        
        # Kahn's algorithm
        grafo = {r["id"]: set(r["_deps_filtradas"]) for r in reglas_activadas}
        indegree = {nid: len(deps) for nid, deps in grafo.items()}
        
        cola = [nid for nid, deg in indegree.items() if deg == 0]
        resultado = []
        
        while cola:
            # Prioridad: menor número = mayor prioridad
            cola.sort(key=lambda nid: next(r["prioridad"] for r in reglas_activadas if r["id"] == nid))
            nid = cola.pop(0)
            regla = next(r for r in reglas_activadas if r["id"] == nid)
            resultado.append(regla)
            
            for otro, deps in grafo.items():
                if nid in deps:
                    indegree[otro] -= 1
                    if indegree[otro] == 0:
                        cola.append(otro)
        
        if len(resultado) != len(reglas_activadas):
            # Ciclo (no debería pasar si RuleEngine validó)
            raise RuntimeError("Ciclo detectado en planificación")
        
        return resultado
```

### 6.4 `ejecutor.py` — ActionExecutor

```python
# norma/msda/ejecutor.py
from __future__ import annotations
import sqlite3
import json
import importlib
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Optional
from uuid import UUID

from .modelos import EjecucionAutomatizacion, AccionRegla, TipoAccion, EstadoSincronizacion

VERIFICADORES_AUTORIZADOS = {
    "CTRL_IA_001": "norma.analyzers.security:auditar_ia_security",
    "CTRL_SEC_001": "norma.analyzers.security:auditar_seguridad",
    "CTRL_DOC_001": "norma.analyzers.documentation:auditar_documentacion",
    "CTRL_COD_001": "norma.analyzers.duplicacion:auditar_codigo",
    "CTRL_DOC_AFI_001": "norma.analyzers.documentation:_afirmaciones",
    # ... más verificadores según se registren
}

class ActionExecutor:
    """Ejecuta acciones de automatización con transacciones, idempotencia y compensaciones."""
    
    def __init__(self, bases_datos: dict[str, Path], registro_verificadores: dict[str, str] = None):
        self.bases = {k: Path(v) for k, v in bases_datos.items()}
        self.verificadores = registro_verificadores or VERIFICADORES_AUTORIZADOS
    
    @contextmanager
    def _transaccion(self, base_key: str):
        conn = sqlite3.connect(self.bases[base_key], check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    
    def ejecutar_accion(self, accion: dict, contexto: dict) -> tuple[bool, str, dict]:
        """Ejecuta una acción individual. Retorna (exito, mensaje, resultado)."""
        tipo = accion["tipo_accion"]
        params = accion.get("parametros", {})
        condicion = accion.get("condicion", {})
        
        # Evaluar condición si existe
        if condicion and not self._eval_jsonlogic(condicion, contexto):
            return True, "Condición no cumplida, acción omitida", {"omitida": True}
        
        try:
            if accion["tipo_accion"] == "recalcular_aplicabilidad":
                return self._recalcular_aplicabilidad(params, contexto)
            elif accion["tipo_accion"] == "invalidar_baterias":
                return self._invalidar_baterias(params, contexto)
            elif accion["tipo_accion"] == "regenerar_documento":
                return self._regenerar_documento(params, contexto)
            elif accion["tipo_accion"] == "notificar_proyectos":
                return self._notificar_proyectos(params, contexto)
            elif accion["tipo_accion"] == "crear_tarea_revision":
                return self._crear_tarea_revision(params, contexto)
            elif accion["tipo_accion"] == "marcar_evaluacion_desactualizada":
                return self._marcar_desactualizada(params, contexto)
            elif accion["tipo_accion"] == "invalidar_indices_conocimiento":
                return self._invalidar_indices(params, contexto)
            elif accion["tipo_accion"] == "solicitar_aprobacion":
                return self._solicitar_aprobacion(params, contexto)
            else:
                return False, f"Acción no reconocida: {tipo}", {}
        except Exception as e:
            return False, f"Error ejecutando {tipo}: {e}", {"error": str(e)}
    
    def _eval_jsonlogic(self, condicion: dict, contexto: dict) -> bool:
        import jsonlogic
        try:
            return jsonlogic.jsonLogic(condicion, {"contexto": contexto})
        except Exception:
            return False
    
    def _recalcular_aplicabilidad(self, params: dict, ctx: dict) -> tuple[bool, str, dict]:
        # Implementación: invoca MotorAplicabilidad para proyectos afectados
        return True, "Aplicabilidad recalculada", {"proyectos_actualizados": 0}
    
    def _invalidar_baterias(self, params: dict, ctx: dict) -> tuple[bool, str, dict]:
        # Marca baterías afectadas como 'obsoleta' o 'pendiente_revision'
        return True, "Baterías invalidadas", {"baterias_invalidadas": 0}
    
    def _regenerar_documento(self, params: dict, ctx: dict) -> tuple[bool, str, dict]:
        # Invoca generador documental
        return True, "Documento regenerado", {}
    
    def _notificar_proyectos(self, params: dict, ctx: dict) -> tuple[bool, str, dict]:
        # Crea tareas de revisión en proyectos afectados
        return True, "Notificaciones enviadas", {"proyectos_notificados": 0}
    
    def _crear_tarea_revision(self, params: dict, ctx: dict) -> tuple[bool, str, dict]:
        # Inserta en tarea_pendiente tipo 'revision'
        return True, "Tarea de revisión creada", {"tarea_id": "uuid"}
    
    def _marcar_desactualizada(self, params: dict, ctx: dict) -> tuple[bool, str, dict]:
        # Marca evaluaciones como desactualizadas
        return True, "Evaluaciones marcadas", {"evaluaciones_marcadas": 0}
    
    def _invalidar_indices(self, params: dict, ctx: dict) -> tuple[bool, str, dict]:
        # Marca índices conocimiento como obsoletos
        return True, "Índices invalidados", {"indices_invalidadados": 0}
    
    def _solicitar_aprobacion(self, params: dict, ctx: dict) -> tuple[bool, str, dict]:
        # Crea registro en tabla aprobacion, cambia estado a REQUIERE_APROBACION
        return True, "Aprobación solicitada", {"aprobacion_id": "uuid"}
```

### 6.5 `recuperacion.py` — Retry + Compensaciones

```python
# norma/msda/recuperacion.py
from __future__ import annotations
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

class GestorRecuperacion:
    """Gestiona reintentos, dead letter, compensaciones y dead letter queue."""
    
    def __init__(self, db_automatizacion: Path):
        self.db_path = Path(db_automatizacion)
    
    def reintentar_tarea(self, tarea_id: str, max_intentos: int = 3) -> bool:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            tarea = conn.execute("SELECT * FROM tarea_pendiente WHERE id = ?", (tarea_id,)).fetchone()
            if not tarea or tarea["intentos"] >= tarea["max_intentos"]:
                return False
            
            # Incrementar contador y reencolar
            conn.execute(
                "UPDATE tarea_pendiente SET intentos = intentos + 1, estado = 'pendiente', fecha_programada = ? WHERE id = ?",
                (datetime.utcnow().isoformat(), tarea["id"])
            )
            conn.commit()
            return True
    
    def enviar_dead_letter(self, tarea_id: str, error: str) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE tarea_pendiente SET estado = 'fallida', error_mensaje = ? WHERE id = ?",
                (error, tarea_id)
            )
            # Registrar en dead letter log
            conn.execute("""
                INSERT INTO dead_letter (tarea_id, error, fecha, payload_json)
                SELECT id, ?, ?, payload_json FROM tarea_pendiente WHERE id = ?
            """, (error, datetime.utcnow().isoformat(), tarea_id))
    
    def ejecutar_compensacion(self, accion_compensatoria: dict, contexto: dict) -> bool:
        """Ejecuta acción compensatoria definida en la regla."""
        # Similar a ActionExecutor pero para acción compensatoria
        # Retorna True si compensación exitosa
        return True
    
    def limpiar_dead_letter(self, dias: int = 90) -> int:
        # Limpia entradas antiguas de dead letter
        pass
```

### 6.6 `validacion.py` — Validador consistencia cross-BD

```python
# norma/msda/validacion.py
from __future__ import annotations
import sqlite3
from pathlib import Path
from typing import Any
from uuid import UUID

class ValidadorConsistencia:
    """Valida integridad referencial cross-BD y consistencia de snapshots."""
    
    def __init__(self, bases: dict[str, Path]):
        self.bases = {k: Path(v) for k, v in bases.items()}
    
    def validar_integridad_referencial(self) -> list[str]:
        """Verifica que referencias cross-BD son válidas."""
        errores = []
        # Ejemplos:
        # - obligacion_id en aplicabilidad existe en catalogo.obligacion
        # - proyecto_id en evidencia existe en proyectos.proyecto
        # - regla_id en accion_regla existe en regla_automatizacion
        return errores
    
    def validar_snapshot_catalogo(self, version_catalogo: str) -> bool:
        """Verifica que snapshot catálogo coincide con hash registrado."""
        pass
    
    def validar_estado_sincronizacion(self) -> list[str]:
        """Verifica que no hay eventos pendientes antiguos ni tareas bloqueadas."""
        alertas = []
        # Eventos en outbox > 1 hora sin procesar
        # Tareas pendientes > 24h en EN_PROCESO
        # Ejecuciones en EN_PROCESO > 1 hora
        return alertas
    
    def generar_reporte_consistencia(self) -> dict:
        return {
            "errores_integridad": self.validar_integridad_referencial(),
            "alertas_sincronizacion": self.validar_estado_sincronizacion(),
            "timestamp": datetime.utcnow().isoformat()
        }
```

### 6.7 `motor.py` — Fachada MSDA

```python
# norma/msda/motor.py
from __future__ import annotations
from datetime import datetime
from pathlib import Path
from typing import Any, Optional
from uuid import UUID, uuid7

from .eventos import EventStore
from .reglas import RuleEngine
from .planificador import Planificador
from .ejecutor import ActionExecutor
from .recuperacion import GestorRecuperacion
from .validacion import ValidadorConsistencia
from .modelos import Evento, Evento, EstadoSincronizacion, TipoEvento

class MSDA:
    """Motor de Sincronización, Dependencias y Automatización — Fachada principal."""
    
    def __init__(self, raiz_datos: Path):
        self.raiz = Path(raiz_datos)
        self.bases = {
            "normativa": self.raiz / "datos/normativa/norma_catalogo.sqlite",
            "proyectos": self.raiz / "datos/proyectos/norma_proyectos.sqlite",
            "verificacion": self.raiz / "datos/verificacion/norma_verificacion.sqlite",
            "evidencias": self.raiz / "datos/evidencias/norma_evidencias.sqlite",
            "conocimiento": self.raiz / "datos/conocimiento/norma_conocimiento.sqlite",
            "generacion": self.raiz / "datos/generacion/norma_generacion.sqlite",
            "auditoria": self.raiz / "datos/auditoria/norma_auditoria.sqlite",
            "seguridad": self.raiz / "datos/seguridad/norma_seguridad.sqlite",
            "automatizacion": self.raiz / "datos/automatizacion/norma_automatizacion.sqlite",
        }
        
        # Componentes
        self.event_store = EventStore(self.bases["automatizacion"])
        self.rule_engine = RuleEngine(self.bases["automatizacion"])
        self.planificador = Planificador(self.rule_engine)
        self.ejecutor = ActionExecutor(self.bases)
        self.recuperacion = GestorRecuperacion(self.bases["automatizacion"])
        self.validador = ValidadorConsistencia(self.bases)
        
        # Inicializar schemas
        for store in [self.event_store]:
            # Tablas outbox ya creadas en EventStore.__init__
            pass
    
    def emitir_evento(self, origen_base: str, entidad_tipo: str, entidad_id: str,
                      version: int, accion: str, actor_tipo: str,
                      actor_id: str, cambios: dict, metadata: dict = None) -> str:
        """Crea y emite evento, registra en outbox de BD origen."""
        evento_id = uuid7()
        hash_evento = self._hash_evento(evento_id, accion, datetime.utcnow().isoformat())
        
        evento = Evento(
            id=evento_id,
            tipo_evento="actualizacion",
            origen_base=origen_base,
            entidad_tipo=entidad_tipo,
            entidad_id=entidad_id,
            version_entidad=version,
            accion=accion,
            actor_tipo=actor_tipo,
            actor_id=actor_id,
            cambios=cambios,
            metadata=metadata or {},
            hash_evento=hash_evento,
            fecha=datetime.utcnow()
        )
        
        # Escribir en outbox de la BD origen (misma transacción que modificación)
        # NOTA: El llamador debe pasarnos la conexión de la BD origen
        # Aquí solo construimos el evento; el llamador inserta en outbox
        return str(evento_id)
    
    def _hash_evento(self, evento_id: UUID, accion: str, timestamp: str) -> str:
        import hashlib
        data = f"{evento_id}{accion}{timestamp}".encode()
        return hashlib.sha256(data).hexdigest()
    
    def procesar_eventos_pendientes(self, limite: int = 50) -> dict:
        """Procesa eventos pendientes en outbox de automatización."""
        eventos = self.event_store.obtener_pendientes(limite)
        resultados = {"procesados": 0, "fallidos": 0, "advertencias": 0}
        
        for evento_dict in eventos:
            # Reconstruir evento
            evento = self._dict_a_evento(evento_dict)
            
            # RuleEngine: qué reglas activar
            reglas_activadas = self.rule_engine.evaluar(evento)
            if not reglas_activadas:
                self.event_store.marcar_procesado(evento.id.bytes_le, True)
                resultados["procesados"] += 1
                continue
            
            # Validar DAG
            ok, errores = self.rule_engine.validar_dag(reglas_activadas)
            if not ok:
                # Marcar evento fallido, registrar incidencia
                self._registrar_incidencia("ciclo_dependencias", reglas_activadas, errores)
                self.event_store.marcar_procesado(evento.id.bytes_le, False, "Ciclo en dependencias")
                resultados["fallidos"] += 1
                continue
            
            # Planificar
            plan = self.planificador.planificar(reglas_activadas)
            
            # Ejecutar cada regla en orden
            for regla in plan:
                resultado = self._ejecutar_regla(regla, evento)
                if not resultado["exito"]:
                    # Manejar fallo: compensaciones, dead letter, etc.
                    pass
            
            self.event_store.marcar_procesado(evento.id.bytes_le, True)
            resultados["procesados"] += 1
        
        # Validación final consistencia
        alertas = self.validador.validar_estado_sincronizacion()
        if alertas:
            resultados["advertencias"] = len(alertas)
        
        return resultados
    
    def _ejecutar_regla(self, regla: dict, evento: Evento) -> dict:
        # Crear registro ejecucion
        # Planificar acciones
        # Ejecutar cada acción via ActionExecutor
        # Manejar aprobaciones, compensaciones, reintentos
        return {"exito": True, "acciones_completadas": []}
    
    def procesar_tareas_pendientes(self, limite: int = 20) -> int:
        """Procesa cola de tareas pendientes (reintentos, aprobaciones, compensaciones)."""
        return 0
    
    def validar_consistencia_global(self) -> dict:
        return self.validador.generar_reporte_consistencia()
    
    def _dict_a_evento(self, d: dict) -> Evento:
        from uuid import UUID
        from datetime import datetime
        return Evento(
            id=UUID(d["id"]),
            tipo_evento=d["tipo_evento"],
            origen_base=d["origen_base"],
            entidad_tipo=d["entidad_tipo"],
            entidad_id=UUID(d["entidad_id"]),
            version_entidad=d["version_entidad"],
            accion=d["accion"],
            actor_tipo=d["actor_tipo"],
            actor_id=UUID(d["actor_id"]) if d.get("actor_id") else None,
            cambios=d["cambios"],
            metadata=d["metadata"],
            hash_evento=d["hash_evento"],
            fecha=datetime.fromisoformat(d["fecha"])
        )
```

---

## 16. Paquetes de actualización normativa

### 16.1 Estructura del paquete

```
paquete_norma_v1.5.0.nupkg (ZIP firmado)
├── manifest.json           -- Metadatos paquete
├── cambios/
│   ├── altas.json          -- Nuevos registros
│   ├── modificaciones.json -- Registros modificados
│   ├── bajas.json          -- Registros derogados/suspendidos
├── migraciones/
│   ├── 0001_*.sql          -- Migraciones esquema si aplica
├── hash_manifiesto.sha256  -- Hash del manifest.json
├── firma.ed25519           -- Firma Ed25519 del hash_manifiesto
└── certificado.pem         -- Certificado firmante (opcional)
```

### `manifest.json`
```json
{
  "id_paquete": "uuidv7",
  "version": "1.5.0",
  "fecha": "2026-12-15T10:00:00Z",
  "version_catalogo_desde": "1.4.2",
  "version_catalogo_hasta": "1.5.0",
  "tipo": "incremental",
  "cambios": {
    "altas": 12,
    "modificaciones": 7,
    "bajas": 2
  },
  "dominios_afectados": ["B", "C", "D"],
  "hash_manifiesto": "sha256...",
  "firma": "ed25519...",
  "certificado": "-----BEGIN CERTIFICATE-----...",
  "compatibilidad": {
    "requiere_version_motor": ">=2.1.0",
    "rompe_compatibilidad": false
  }
}
```

### Verificación antes de aplicar
1. Verificar firma del paquete (certificado de confianza).
2. Verificar hash del manifiesto.
3. Verificar compatibilidad versión motor.
3. Validar hashes de cada archivo de cambios.
4. Verificar dependencias (paquetes previos aplicados).
5. Aplicar en transacción: migraciones → datos → validar integridad → registrar versión catálogo.

---

## 17. Versionado y snapshots

### 17.1 Hash canónico del catálogo
```python
def calcular_hash_catalogo(conexion_catalogo) -> str:
    """Calcula SHA-256 determinista del contenido lógico del catálogo."""
    # 1. Consultar todas las tablas en orden determinista
    # 2. Serializar cada fila como JSON con claves ordenadas
    # 3. Concatenar con separador '\x00'
    # 4. SHA-256
    pass
```

### 17.2 Snapshot reproducible
```sql
-- Al publicar versión catálogo:
INSERT INTO version_catalogo (id, version_semver, fecha_publicacion, hash_catalogo, version_esquema, cambios_json, firma, origen)
VALUES (
    uuid7(),
    '1.5.0',
    datetime('now'),
    'a1b2c3d4...',  -- hash_catalogo calculado
    '1.0',
    '{"altas":[...], "modificaciones":[...], "bajas":[...]}',
    'ed25519_signature...',
    'oficial'
);
```

---

## 18. Paquetes normativos y actualización offline

### 18.1 Formato paquete `.normapkg` (ZIP firmado)
```
paquete-1.5.0.normapkg
├── manifest.json
├── cambios/
│   ├── altas.json
│   ├── modificaciones.json
│   ├── bajas.json
├── migraciones/
│   ├── 0010_add_ia_act.sql
├── manifest.sha256
├── manifest.sig (Ed25519)
└── certificate.pem
```

### 18.2 Flujo aplicación offline
1. Descargar paquete en máquina con Internet.
2. Verificar firma + hash + certificado cadena de confianza.
3. Transferir a entorno aislado (USB, red aislada).
4. `norma paquete aplicar --paquete paquete-1.5.0.normapkg --repo .`
5. Motor verifica firma → hash → dependencias → aplica migraciones → datos → valida integridad → registra versión catálogo.

---

## 19. Migraciones

### 19.1 Convenciones
- Un archivo `.sql` por versión por base: `NNNN_descripcion.sql`
- Numeración secuencial global por base: `0001`, `0002`...
- Cada migración: `up()` + `down()` (reversible cuando sea posible).
- `version_esquema` en tabla `meta` por base.
- Migraciones independentes por base de datos.

### 19.2 Ejemplo migración `0001_normativa_inicial.sql`
```sql
-- 0001_normativa_inicial.sql
-- Base: norma_catalogo.sqlite
-- Versión: 1

CREATE TABLE legislacion (...);
CREATE TABLE obligacion (...);
CREATE TABLE control (...);
CREATE TABLE version_catalogo (...);
CREATE TABLE paquete_actualizacion (...);

-- Índices
CREATE INDEX idx_obligacion_legislacion ON obligacion(legislacion_id);
CREATE INDEX idx_obligacion_dominio ON obligacion(dominio);
CREATE INDEX idx_obligacion_criticidad ON obligacion(criticidad);
CREATE INDEX idx_control_verificador ON control(verificador_id);

-- Meta
CREATE TABLE meta (clave TEXT PRIMARY KEY, valor TEXT);
INSERT INTO meta (clave, valor) VALUES ('version_esquema', '1');
INSERT INTO meta (clave, valor) VALUES ('fecha_creacion', datetime('now'));
```

---

## 20. Verificadores — Registro autorizado

```python
# norma/verificadores/__init__.py
from norma.analyzers.security import auditar_ia_security
from norma.analyzers.security import auditar_seguridad
from norma.analyzers.documentation import auditar_documentacion
from norma.analyzers.duplicacion import auditar_codigo
from norma.analyzers.documentation import _afirmaciones

VERIFICADORES_AUTORIZADOS = {
    "CTRL_IA_001": "norma.analyzers.security:auditar_ia_security",
    "CTRL_SEC_001": "norma.analyzers.security:auditar_seguridad",
    "CTRL_DOC_001": "norma.analyzers.documentation:auditar_documentacion",
    "CTRL_COD_001": "norma.analyzers.duplicacion:auditar_codigo",
    "CTRL_DOC_AFI_001": "norma.analyzers.documentation:_afirmaciones",
    "CTRL_SBOM_001": "norma.core.sbom:evaluar_suministro",
    # Registro extendido según se añadan verificadores
}

def obtener_verificador(id_verificador: str):
    """Retorna callable del verificador autorizado."""
    ruta = VERIFICADORES_AUTORIZADOS.get(id_verificador)
    if not ruta:
        raise ValueError(f"Verificador no autorizado: {id_verificador}")
    modulo, funcion = ruta.rsplit(":", 1)
    mod = __import__(modulo, fromlist=[funcion])
    return getattr(mod, funcion)
```

**Reglas de seguridad:**
- BD almacena solo `verificador_id` (string), **nunca** ruta de importación.
- Motor resuelve en `VERIFICADORES_AUTORIZADOS` (allowlist en código).
- Parámetros validados contra `parametros_schema_json` del verificador.
- Límites: memoria, tiempo, tamaño entrada, acceso FS/red según capacidades.
- Firma y verificación de paquetes que añadan verificadores.

---

## 21. Tests de arquitectura

### 21.1 Tests MSDA obligatorios

| Test | Descripción |
|---|---|
| `test_outbox_transaccional` | Evento + modificación en misma transacción; crash no pierde evento |
| `test_idempotencia_accion` | Ejecutar acción 2 veces = mismo resultado |
| `test_recuperacion_crash` | Crash tras modificar BD1, antes de BD2 → reintento completa |
| `test_dag_ciclo` | Regla A→B→C→A detectada y bloqueada |
| `test_orden_topologico` | Reglas ejecutadas en orden de dependencias |
| `test_compensacion_fallo` | Acción falla → compensación ejecutada → estado consistente |
| `test_dead_letter` | Fallo tras N reintentos → dead letter + alerta |
| `test_idempotencia_evento` | Procesar mismo evento 2 veces = una sola ejecución |
| `test_recuperacion_outbox` | Reinicio MSDA procesa outbox pendiente |
| `test_validacion_cross_bd` | Referencia inválida detectada |
| `test_snapshot_catalogo` | Hash canónico reproducible |
| `test_paquete_firma` | Paquete firmado verificado; firma inválida rechazada |
| `test_paquete_offline` | Aplicar paquete sin conexión → OK |
| `test_versionado_registro` | Modificación → nueva versión + ref anterior |
| `test_snapshot_reproducible` | Mismo catálogo → mismo hash canónico |
| `test_control_optimista` | Concurrencia: versión mismatch → error controlado |
| `test_aprobacion_requerida` | Acción con `requiere_aprobacion` → estado REQUIERE_APROBACION |
| `test_rollback_transaccion` | Fallo en BD2 → rollback BD1 (via outbox compensación) |

---

## 22. Migración desde estado actual

### 22.1 Mapeo estado actual → Nueva arquitectura

| Actual | Nuevo | Acción |
|---|---|---|
| `UNIVERSALES/*.md` | `norma_catalogo.sqlite` | ETL: parse Markdown → obligaciones + controles |
| `PROCEDIMIENTOS/*.md` | `norma_catalogo.sqlite` (dominio A) | ETL |
| `TECNOLOGIAS/*.md` | `norma_catalogo.sqlite` (dominio F, G, H, etc.) | ETL |
| `VERIFICACION/*.md` | `norma_catalogo.sqlite` + `norma_verificacion.sqlite` | ETL + registro verificadores |
| `norma/analyzers/*.py` | Verificadores registrados en `verificador` table | Registro + migración `_CHECKS` → BD |
| `norma/runners/baterias.py` | `norma_verificacion.sqlite` (tabla `bateria`) | Migración `_CHECKS` → declarativo |
| `norma/generadores/documento.py` | `norma_generacion.sqlite` (plantillas) | Reescritura con Jinja2 |
| `.norma/config.json` | `norma_seguridad.sqlite` + `norma_proyectos.sqlite` | Migración |
| `.norma/project.db` | `norma_proyectos.sqlite` + `norma_evidencias.sqlite` | Migración |
| `.norma/runs.jsonl` | `norma_auditoria.sqlite` | Migración + hash encadenado |
| `.norma/events.jsonl` | `norma_automatizacion.sqlite` (eventos) | Migración |

### 22.2 Script de migración inicial
```bash
# Ejecutar una vez
python -m norma.migraciones.inicial --origen . --destino datos/
# 1. Crea 9 BD vacías con esquema v1
# 2. ETL UNIVERSALES/TECNOLOGIAS/PROCEDIMIENTOS/VERIFICACION → norma_catalogo.sqlite
# 3. ETL .norma/project.db + config.json → norma_proyectos.sqlite + norma_seguridad.sqlite
# 4. ETL _CHECKS + baterias.py → norma_verificacion.sqlite
# 4. ETL runs.jsonl → norma_auditoria.sqlite (hash encadenado)
# 5. Verifica integridad referencial cross-BD
# 6. Genera primer snapshot catálogo v1.0.0 firmado
```

---

## 23. Resumen de entregables para implementación

| Artefacto | Ubicación | Descripción |
|---|---|---|
| `docs/ARQUITECTURA.md` | Raíz repo | Este documento (especificación completa) |
| `norma/esquema/01_normativa.sql` | `norma/esquema/` | DDL `norma_catalogo.sqlite` |
| `norma/esquema/02_proyectos.sql` | `norma/esquema/` | DDL `norma_proyectos.sqlite` |
| `norma/esquema/03_verificacion.sql` | `norma/esquema/` | DDL `norma_verificacion.sqlite` |
| `norma/esquema/04_evidencias.sql` | `norma/esquema/` | DDL `norma_evidencias.sqlite` |
| `norma/esquema/05_conocimiento.sql` | `norma/esquema/` | DDL `norma_conocimiento.sqlite` |
| `norma/esquema/06_generacion.sql` | `norma/esquema/` | DDL `norma_generacion.sqlite` |
| `norma/esquema/07_auditoria.sql` | `norma/esquema/` | DDL `norma_auditoria.sqlite` |
| `norma/esquema/08_seguridad.sql` | `norma/esquema/` | DDL `norma_seguridad.sqlite` |
| `norma/esquema/09_automatizacion.sql` | `norma/esquema/` | DDL `norma_automatizacion.sqlite` |
| `norma/esquema/migraciones/` | `norma/esquema/migraciones/` | Scripts migración v1→v2... |
| `norma/msda/__init__.py` | `norma/msda/` | Exportaciones públicas |
| `norma/msda/modelos.py` | `norma/msda/` | Dataclasses tipadas |
| `norma/msda/eventos.py` | `norma/msda/` | EventStore + Outbox |
| `norma/msda/reglas.py` | `norma/msda/` | RuleEngine + DAG |
| `norma/msda/planificador.py` | `norma/msda/` | Planificador topológico |
| `norma/msda/ejecutor.py` | `norma/msda/` | ActionExecutor |
| `norma/msda/recuperacion.py` | `norma/msda/` | Recuperación + compensaciones |
| `norma/msda/validacion.py` | `norma/msda/` | Validador cross-BD |
| `norma/msda/motor.py` | `norma/msda/` | Fachada MSDA |
| `norma/msda/outbox.py` | `norma/msda/` | TransactionalOutbox helper |
| `norma/verificadores/__init__.py` | `norma/verificadores/` | Registro autorizado |
| `norma/migraciones/inicial.py` | `norma/migraciones/` | Script migración inicial |
| `tests/test_msda.py` | `tests/` | Tests MSDA (16 tests mínimos) |
| `docs/ARQUITECTURA.md` | `docs/` | Este documento |

---

## 24. Criterios de aceptación finales

La arquitectura se considerará implementada cuando:

1. **9 BDs creadas** con esquema v1, migraciones aplicables, índices y constraints.
2. **Catálogo normativo cargado** con ENS ALTO, RGPD, AI Act (mínimo 200 obligaciones, 50 controles).
3. **MSDA funcional**: EventStore + RuleEngine + Planificador + Ejecutor + Recuperación + Validador.
4. **Transactional Outbox** funcionando en todas las BDs emisoras.
5. **MSDA procesa eventos**: `norma roadmap sync` → eventos → MSDA → ROADMAP.md + CHANGELOG.md actualizados.
6. **Verificadores registrados**: 6+ verificadores en `verificador` table, invocables por ID.
7. **Baterías declarativas**: `COMPLETAS`, `SEGURIDAD`, `DOCUMENTACION`, `DATOS`, `INTEGRACION`, `RENDIMIENTO`, `DESPLIEGUE`, `CUMPLIMIENTO` en BD.
8. **Generador funcional**: `norma roadmap sync` genera ROADMAP.md con secciones Activos/Completados.
8. **Auditoría inmutable**: `norma_auditoria.sqlite` con hash encadenado verificado.
9. **Tests pasando**: 16 tests MSDA + 355 tests suite completa.
10. **Paquete normativo v1.0.0** generado, firmado, aplicable offline.
11. **Documentación**: `docs/ARQUITECTURA.md` actualizado y versionado.

---

**Fin de especificación ARQUITECTURA.md v2.0-DRAFT**