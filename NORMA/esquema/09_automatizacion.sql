-- 09_automatizacion.sql
-- Base de datos: norma_automatizacion.sqlite
-- Versión esquema: 1
-- Descripción: Motor de automatización (MSDA) - eventos, reglas, acciones, ejecuciones, tareas, aprobaciones

PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;
PRAGMA trusted_schema = OFF;

-- ============================================================================
-- METADATOS DE ESQUEMA
-- ============================================================================

CREATE TABLE meta (
    clave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);

INSERT INTO meta (clave, valor) VALUES ('version_esquema', '1');
INSERT INTO meta (clave, valor) VALUES ('fecha_creacion', datetime('now'));

-- ============================================================================
-- EVENTOS (Transactional Outbox - fuente de verdad para automatizaciones)
-- ============================================================================

CREATE TABLE evento (
    id BLOB PRIMARY KEY,                          -- UUIDv7 binario
    tipo_evento TEXT NOT NULL,                    -- 'creacion' | 'actualizacion' | 'eliminacion' | 'cambio_estado' | 'evaluacion' | 'aprobacion' | 'paquete_aplicado' | 'configuracion_cambiada' | 'clave_rotada' | 'certificado_expirado' | 'incidencia_seguridad'
    origen_base TEXT NOT NULL,                    -- 'catalogo' | 'proyectos' | 'verificacion' | 'evidencias' | 'conocimiento' | 'generacion' | 'auditoria' | 'seguridad' | 'configuracion' | 'automatizacion'
    entidad_tipo TEXT NOT NULL,                   -- Tipo entidad origen: 'obligacion' | 'proyecto' | 'control' | 'evaluacion' | 'excepcion' | 'evidencia' | 'plantilla' | 'regla_automatizacion' | 'paquete_actualizacion' | 'verificador' | 'bateria' | 'responsable' | 'configuracion' | 'clave_norma' | 'certificado'
    entidad_id BLOB NOT NULL,                     -- UUIDv7 entidad origen
    version_entidad INTEGER,                      -- Versión entidad tras cambio
    accion TEXT NOT NULL,                         -- 'CREATE' | 'UPDATE' | 'DELETE' | 'STATE_CHANGE' | 'APPROVE' | 'REVOKE' | 'GENERATE' | 'SYNC' | 'ROTATE' | 'REVOKE' | 'EXPIRE'
    actor_tipo TEXT NOT NULL,                     -- 'usuario' | 'sistema' | 'automatizacion' | 'paquete_actualizacion' | 'verificador' | 'generador' | 'usuario_admin'
    actor_id BLOB,                                -- UUIDv7 actor (usuario, sistema, regla, paquete)
    cambios_json TEXT,                            -- Diff: {campo: {antes, despues}}
    metadata_json TEXT,                           -- Contexto adicional (IP, sesión, correlación, etc.)
    hash_evento TEXT NOT NULL,                    -- SHA-256 del evento (para deduplicación y deduplicación)
    fecha DATETIME DEFAULT CURRENT_TIMESTAMP,     -- UTC
    procesado BOOLEAN DEFAULT 0,                  -- Si MSDA ya lo procesó
    fecha_procesado DATETIME,
    intentos INTEGER DEFAULT 0,
    max_intentos INTEGER DEFAULT 5,
    error_mensaje TEXT
);

CREATE INDEX idx_evento_fecha ON evento(fecha);
CREATE INDEX idx_evento_entidad ON evento(entidad_tipo, entidad_id);
CREATE INDEX idx_evento_procesado ON evento(procesado);
CREATE INDEX idx_evento_origen ON evento(origen_base);
CREATE INDEX idx_evento_hash ON evento(hash_evento);
CREATE INDEX idx_evento_fecha_procesado ON evento(fecha_procesado);

-- ============================================================================
-- OUTBOX TRANSACCIONAL (Por base de datos origen)
-- Tabla auxiliar en cada BD origen; aquí definición de referencia
-- ============================================================================

-- Tabla outbox se crea en cada BD origen via EventStore
-- Estructura de referencia:
/*
CREATE TABLE outbox (
    id BLOB PRIMARY KEY,                          -- UUIDv7 (mismo que evento.id)
    evento_json TEXT NOT NULL,                    -- Evento serializado JSON
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    procesado BOOLEAN DEFAULT 0,
    fecha_procesado DATETIME,
    intentos INTEGER DEFAULT 0,
    max_intentos INTEGER DEFAULT 5,
    error_mensaje TEXT
);
CREATE INDEX idx_outbox_procesado ON outbox(procesado);
CREATE INDEX idx_outbox_fecha ON outbox(fecha_creacion);
*/

-- ============================================================================
-- REGLAS DE AUTOMATIZACIÓN (Declarativas, versionadas)
-- ============================================================================

CREATE TABLE regla_automatizacion (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    identificador TEXT NOT NULL UNIQUE,           -- 'RULE_AUT_001', 'RULE_AUT_002'
    version INTEGER DEFAULT 1,
    nombre TEXT,
    descripcion TEXT,
    evento_origen TEXT NOT NULL,                  -- Tipo evento que activa: 'obligacion.actualizada', 'proyecto.creado', etc.
    condiciones_json TEXT,                        -- JSONLogic condiciones de activación
    dependencias_json TEXT,                       -- JSON array IDs reglas precedentes (UUIDv7 textual)
    acciones_json TEXT NOT NULL,                  -- JSON array acciones autorizadas
    prioridad INTEGER DEFAULT 10,                 -- Menor = mayor prioridad
    criticidad TEXT DEFAULT 'C3',                 -- 'C0'..'C5'
    reversible BOOLEAN DEFAULT 1,
    requiere_aprobacion BOOLEAN DEFAULT 0,
    validacion_json TEXT,                         -- Config validación post-ejecución
    estado TEXT DEFAULT 'activa',                 -- 'activa' | 'inactiva' | 'borrador' | 'obsoleta' | 'cuarentena'
    version_regla INTEGER DEFAULT 1,
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_regla_evento ON regla_automatizacion(evento_origen);
CREATE INDEX idx_regla_estado ON regla_automatizacion(estado);
CREATE INDEX idx_regla_prioridad ON regla_automatizacion(prioridad);

CREATE TRIGGER trg_regla_modificacion
AFTER UPDATE ON regla_automatizacion
BEGIN
    UPDATE regla_automatizacion SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- ============================================================================
-- ACCIONES DE REGLA (Declarativas, no código)
-- ============================================================================

CREATE TABLE accion_regla (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    regla_id BLOB NOT NULL REFERENCES regla_automatizacion(id) ON DELETE CASCADE,
    orden INTEGER NOT NULL,                       -- Orden de ejecución dentro de la regla
    tipo_accion TEXT NOT NULL,                    -- 'recalcular_aplicabilidad' | 'invalidar_baterias' | 'regenerar_documento' | 'notificar_proyectos' | 'crear_tarea_revision' | 'marcar_evaluacion_desactualizada' | 'invalidar_indices_conocimiento' | 'solicitar_aprobacion' | 'ejecutar_verificador' | 'generar_artefacto' | 'aplicar_paquete' | 'rotar_clave' | 'revocar_certificado' | 'crear_incidencia' | 'notificar_responsable'
    parametros_json TEXT,                         -- Parámetros declarativos (JSON)
    condicion_json TEXT,                          -- Condición adicional (JSONLogic)
    reversible BOOLEAN DEFAULT 1,
    accion_compensatoria_json TEXT,               -- Acción compensatoria si falla (JSON)
    requiere_aprobacion BOOLEAN DEFAULT 0,
    timeout_segundos INTEGER DEFAULT 300,
    estado TEXT DEFAULT 'pendiente',              -- 'pendiente' | 'ejecutada' | 'fallida' | 'compensada' | 'omitida'
    fecha_ejecucion DATETIME,
    
    FOREIGN KEY (regla_id) REFERENCES regla_automatizacion(id) ON DELETE CASCADE
);

CREATE INDEX idx_accion_regla ON accion_regla(regla_id);
CREATE INDEX idx_accion_orden ON accion_regla(regla_id, orden);

-- ============================================================================
-- EJECUCIÓN DE AUTOMATIZACIONES
-- ============================================================================

CREATE TABLE ejecucion_automatizacion (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    regla_id BLOB NOT NULL REFERENCES regla_automatizacion(id),
    evento_id BLOB NOT NULL REFERENCES evento(id),
    estado TEXT NOT NULL,                         -- 'pendiente' | 'en_proceso' | 'completado' | 'completado_con_advertencias' | 'requiere_aprobacion' | 'fallido' | 'bloqueado'
    accion_actual_id BLOB,                        -- ID acción en ejecución
    acciones_completadas_json TEXT,               -- JSON array IDs acciones completadas
    advertencias_json TEXT,                       -- Advertencias generadas
    error_mensaje TEXT,
    fecha_inicio DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_fin DATETIME,
    duracion_ms INTEGER,
    
    FOREIGN KEY (regla_id) REFERENCES regla_automatizacion(id),
    FOREIGN KEY (evento_id) REFERENCES evento(id)
);

CREATE INDEX idx_ejecucion_regla ON ejecucion_automatizacion(regla_id);
CREATE INDEX idx_ejecucion_evento ON ejecucion_automatizacion(evento_id);
CREATE INDEX idx_ejecucion_estado ON ejecucion_automatizacion(estado);
CREATE INDEX idx_ejecucion_fecha ON ejecucion_automatizacion(fecha_inicio);

-- ============================================================================
-- TAREAS PENDIENTES (Cola de trabajo MSDA)
-- ============================================================================

CREATE TABLE tarea_pendiente (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    tipo TEXT NOT NULL,                           -- 'ejecutar_regla' | 'reintentar' | 'compensar' | 'validar' | 'aprobar' | 'notificar' | 'limpiar' | 'reindexar' | 'generar_artefacto' | 'aplicar_paquete'
    prioridad INTEGER DEFAULT 10,                 -- Menor = mayor prioridad
    payload_json TEXT NOT NULL,                   -- Datos necesarios para ejecutar
    regla_id BLOB,                                -- Regla asociada (opcional)
    evento_id BLOB,                               -- Evento origen (opcional)
    intentos INTEGER DEFAULT 0,
    max_intentos INTEGER DEFAULT 3,
    estado TEXT DEFAULT 'pendiente',              -- 'pendiente' | 'en_proceso' | 'completada' | 'fallida' | 'cancelada' | 'reintento'
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_programada DATETIME,                    -- Para ejecución diferida
    fecha_inicio DATETIME,
    fecha_fin DATETIME,
    error_mensaje TEXT,
    prioridad_override INTEGER,                   -- Override de prioridad (manual)
    
    CHECK (estado IN ('pendiente', 'en_proceso', 'completada', 'fallida', 'cancelada', 'reintento'))
);

CREATE INDEX idx_tarea_estado ON tarea_pendiente(estado);
CREATE INDEX idx_tarea_programada ON tarea_pendiente(fecha_programada);
CREATE INDEX idx_tarea_prioridad ON tarea_pendiente(prioridad);
CREATE INDEX idx_tarea_fecha_creacion ON tarea_pendiente(fecha_creacion);

-- ============================================================================
-- APROBACIONES (Autorizaciones humanas)
-- ============================================================================

CREATE TABLE aprobacion (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    tarea_id BLOB NOT NULL REFERENCES tarea_pendiente(id),
    aprobador_id BLOB NOT NULL,                   -- UUIDv7 aprobador
    decision TEXT NOT NULL,                       -- 'aprobado' | 'rechazado' | 'solicita_cambios' | 'delegado'
    justificacion TEXT,
    condiciones_json TEXT,                        -- Condiciones adjuntas a la aprobación
    fecha_solicitud DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_decision DATETIME,
    fecha_expiracion DATETIME,                    -- Expiración de la solicitud
    delegado_a BLOB,                              -- UUIDv7 si se delegó
    metadata_json TEXT                            -- Contexto adicional
);

CREATE INDEX idx_aprobacion_tarea ON aprobacion(tarea_id);
CREATE INDEX idx_aprobacion_aprobador ON aprobacion(aprobador_id);
CREATE INDEX idx_aprobacion_estado ON aprobacion(decision);

-- ============================================================================
-- REINTENTOS
-- ============================================================================

CREATE TABLE reintento (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    ejecucion_id BLOB NOT NULL REFERENCES ejecucion_automatizacion(id),
    accion_id BLOB,                               -- Acción que se reintenta
    numero_intento INTEGER NOT NULL,
    error_mensaje TEXT,
    fecha_intento DATETIME DEFAULT CURRENT_TIMESTAMP,
    resultado TEXT,                               -- 'exitoso' | 'fallido' | 'parcial' | 'timeout'
    duracion_ms INTEGER
);

CREATE INDEX idx_reintento_ejecucion ON reintento(ejecucion_id);
CREATE INDEX idx_reintento_fecha ON reintento(fecha_intento);

-- ============================================================================
-- VALIDACIONES POST-EJECUCIÓN
-- ============================================================================

CREATE TABLE validacion (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    ejecucion_id BLOB NOT NULL REFERENCES ejecucion_automatizacion(id),
    tipo_validacion TEXT NOT NULL,                -- 'consistencia_cross_bd' | 'integridad_referencial' | 'esquema' | 'regla_personalizada' | 'integridad_hash' | 'completitud_evidencias'
    parametros_json TEXT,
    estado TEXT,                                  -- 'pendiente' | 'exitosa' | 'fallida' | 'advertencia'
    resultado_json TEXT,
    fecha DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_validacion_ejecucion ON validacion(ejecucion_id);
CREATE INDEX idx_validacion_estado ON validacion(estado);

-- ============================================================================
-- INCIDENCIAS DE AUTOMATIZACIÓN
-- ============================================================================

CREATE TABLE incidencia_automatizacion (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    ejecucion_id BLOB REFERENCES ejecucion_automatizacion(id),
    tipo TEXT NOT NULL,                           -- 'ciclo_dependencias' | 'conflicto_concurrencia' | 'timeout' | 'validacion_fallida' | 'aprobacion_requerida' | 'accion_fallida' | 'compensacion_fallida' | 'dead_letter' | 'version_conflicto'
    severidad TEXT,                               -- 'baja' | 'media' | 'alta' | 'critica'
    descripcion TEXT,
    datos_json TEXT,                              -- Datos para diagnóstico
    estado TEXT DEFAULT 'abierta',                -- 'abierta' | 'en_proceso' | 'resuelta' | 'cerrada' | 'ignorada'
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_resolucion DATETIME,
    resuelto_por BLOB,                            -- UUIDv7 quien resolvió
    resolucion_json TEXT                          -- Cómo se resolvió
);

CREATE INDEX idx_incidencia_ejecucion ON incidencia_automatizacion(ejecucion_id);
CREATE INDEX idx_incidencia_estado ON incidencia_automatizacion(estado);
CREATE INDEX idx_incidencia_severidad ON incidencia_automatizacion(severidad);

-- ============================================================================
-- VERSIONES DE REGLAS (Historial)
-- ============================================================================

CREATE TABLE version_regla (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    regla_id BLOB NOT NULL REFERENCES regla_automatizacion(id),
    version INTEGER NOT NULL,
    cambios_json TEXT,                            -- Qué cambió (diff semántico)
    autor_id BLOB,                                -- Quién modificó
    fecha DATETIME DEFAULT CURRENT_TIMESTAMP,
    hash_contenido TEXT                           -- Hash de la definición completa (para detectar cambios no autorizados)
);

CREATE INDEX idx_version_regla ON version_regla(regla_id);
CREATE INDEX idx_version_fecha ON version_regla(fecha);

-- ============================================================================
-- DEAD LETTER QUEUE (Eventos fallidos definitivamente)
-- ============================================================================

CREATE TABLE dead_letter (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    evento_id BLOB NOT NULL,                      -- ID evento original (ref evento.id)
    evento_json TEXT NOT NULL,                    -- Evento completo serializado
    regla_id BLOB,                                -- Regla que falló (si aplica)
    accion_id BLOB,                               -- Acción que falló (si aplica)
    error_mensaje TEXT,
    traceback TEXT,                               -- Stack trace si aplica
    intentos INTEGER,                             -- Intentos totales
    fecha_fallo DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_ultimo_intento DATETIME,
    estado TEXT DEFAULT 'pendiente',              -- 'pendiente' | 'en_revision' | 'resuelto' | 'descartado' | 'reinyectado'
    resolucion_json TEXT,                         -- Cómo se resolvió (si aplica)
    fecha_resolucion DATETIME,
    resuelto_por BLOB                             -- UUIDv7 quien resolvió
);

CREATE INDEX idx_dead_letter_fecha ON dead_letter(fecha_fallo);
CREATE INDEX idx_dead_letter_estado ON dead_letter(estado);

-- ============================================================================
-- TAREAS PROGRAMADAS (Cron-like dentro de MSDA)
-- ============================================================================

CREATE TABLE tarea_programada (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    nombre TEXT NOT NULL,
    descripcion TEXT,
    tipo_tarea TEXT NOT NULL,                     -- 'reindexar_fts' | 'regenerar_embeddings' | 'limpiar_outbox' | 'limpiar_dead_letter' | 'verificar_integridad' | 'verificar_cadena_auditoria' | 'rotar_claves_programadas' | 'verificar_certificados' | 'generar_informe_diario' | 'limpiar_evidencias_expiradas' | 'actualizar_indices_conocimiento' | 'verificar_consistencia_cross_bd'
    cron_expresion TEXT,                          -- Expresión cron (ej. '0 2 * * *' = 2 AM diario)
    zona_horaria TEXT DEFAULT 'UTC',
    payload_json TEXT,                            -- Parámetros fijos para la tarea
    habilitado BOOLEAN DEFAULT 1,
    ultima_ejecucion DATETIME,
    proxima_ejecucion DATETIME,
    max_duracion_seg INTEGER DEFAULT 3600,        -- Timeout máximo
    estado TEXT DEFAULT 'activa',                 -- 'activa' | 'pausada' | 'deshabilitada' | 'fallida_permanente'
    ultima_ejecucion_exitosa DATETIME,
    ultima_ejecucion_fallida DATETIME,
    consecutivos_fallos INTEGER DEFAULT 0,
    max_fallos_consecutivos INTEGER DEFAULT 3,
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_tarea_prog_proxima ON tarea_programada(proxima_ejecucion);
CREATE INDEX idx_tarea_habilitado ON tarea_programada(habilitado);

-- ============================================================================
-- HISTORIAL DE TAREAS PROGRAMADAS
-- ============================================================================

CREATE TABLE tarea_programada_historial (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    tarea_id BLOB NOT NULL REFERENCES tarea_programada(id),
    estado TEXT NOT NULL,                         -- 'exitosa' | 'fallida' | 'timeout' | 'cancelada' | 'parcial'
    duracion_ms INTEGER,
    resultado_json TEXT,                          -- Resultado o resumen
    error_mensaje TEXT,
    fecha_inicio DATETIME,
    fecha_fin DATETIME,
    version_motor TEXT                            -- Versión MSDA que ejecutó
);

CREATE INDEX idx_tarea_hist_tarea ON tarea_programada_historial(tarea_id);
CREATE INDEX idx_tarea_hist_fecha ON tarea_programada_historial(fecha_inicio);

-- ============================================================================
-- CONFIGURACIÓN MSDA (Parámetros globales)
-- ============================================================================

CREATE TABLE msda_config (
    clave TEXT PRIMARY KEY,
    valor TEXT NOT NULL,
    descripcion TEXT,
    tipo TEXT,                                    -- 'string' | 'int' | 'bool' | 'json' | 'duration'
    editable BOOLEAN DEFAULT 1,                   -- Si se puede modificar en runtime
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Configuración por defecto
INSERT INTO msda_config (clave, valor, descripcion, tipo, editable) VALUES
('outbox_poll_interval_ms', '5000', 'Intervalo polling outbox (ms)', 'int', 1),
('max_eventos_por_lote', '100', 'Máx eventos por ciclo procesamiento', 'int', 1),
('max_tareas_por_ciclo', '20', 'Máx tareas pendientes por ciclo', 'int', 1),
('reintento_max_intentos', '3', 'Máx reintentos por defecto', 'int', 1),
('reintento_backoff_base_ms', '1000', 'Backoff base reintentos (ms)', 'int', 1),
('reintento_backoff_max_ms', '60000', 'Backoff máximo reintentos (ms)', 'int', 1),
('timeout_accion_defecto_seg', '300', 'Timeout por defecto acciones (seg)', 'int', 1),
('validacion_post_ejecucion', '1', 'Ejecutar validaciones post-ejecución', 'bool', 1),
('verificar_consistencia_cada_ciclo', '1', 'Validar consistencia cross-BD cada ciclo', 'bool', 1),
('max_eventos_pendientes_alerta', '1000', 'Alerta si eventos pendientes > umbral', 'int', 1),
('max_tareas_pendientes_alerta', '500', 'Alerta si tareas pendientes > umbral', 'int', 1),
('dead_letter_retencion_dias', '90', 'Días retención dead letter', 'int', 1),
('outbox_retencion_dias_procesados', '30', 'Días retención outbox procesados', 'int', 1),
('evento_ttl_dias', '365', 'TTL eventos en BD origen (días)', 'int', 1),
('max_profundidad_dag', '10', 'Profundidad máxima DAG dependencias', 'int', 1);

-- ============================================================================
-- TRIGGERS
-- ============================================================================

CREATE TRIGGER trg_regla_modificacion
AFTER UPDATE ON regla_automatizacion
BEGIN
    UPDATE regla_automatizacion SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

CREATE TRIGGER trg_tarea_programada_modificacion
AFTER UPDATE ON tarea_programada
BEGIN
    UPDATE tarea_programada SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- ============================================================================
-- VISTAS ÚTILES
-- ============================================================================

-- Reglas activas con sus acciones
CREATE VIEW v_reglas_activas_completas AS
SELECT r.id, r.identificador, r.nombre, r.evento_origen, r.prioridad, r.criticidad,
       r.requiere_aprobacion, r.reversible, r.estado,
       json_array_length(r.acciones_json) as num_acciones,
       json_array_length(r.dependencias_json) as num_dependencias
FROM regla_automatizacion r
WHERE r.estado = 'activa'
ORDER BY r.prioridad, r.identificador;

-- Ejecuciones en curso
CREATE VIEW v_ejecuciones_en_proceso AS
SELECT ea.id, ea.regla_id, r.identificador as regla_identificador,
       ea.evento_id, ea.estado, ea.fecha_inicio,
       ea.accion_actual_id, ea.advertencias_json
FROM ejecucion_automatizacion ea
JOIN regla_automatizacion r ON ea.regla_id = r.id
WHERE ea.estado = 'en_proceso'
ORDER BY ea.fecha_inicio;

-- Tareas pendientes por prioridad
CREATE VIEW v_tareas_pendientes_prioridad AS
SELECT tp.id, tp.tipo, tp.prioridad, tp.estado, tp.fecha_creacion,
       tp.fecha_programada, tp.intentos, tp.max_intentos,
       tp.regla_id, tp.evento_id
FROM tarea_pendiente tp
WHERE tp.estado IN ('pendiente', 'reintento')
ORDER BY tp.prioridad, tp.fecha_creacion;

-- Tareas vencidas (programadas y no ejecutadas)
CREATE VIEW v_tareas_vencidas AS
SELECT tp.id, tp.tipo, tp.fecha_programada,
       julianday('now') - julianday(tp.fecha_programada) as dias_retraso,
       tp.intentos, tp.max_intentos
FROM tarea_pendiente tp
WHERE tp.estado IN ('pendiente', 'reintento')
  AND tp.fecha_programada IS NOT NULL
  AND tp.fecha_programada < datetime('now')
ORDER BY tp.fecha_programada;

-- Dead letter pendientes
CREATE VIEW v_dead_letter_pendientes AS
SELECT dl.id, dl.fecha_fallo, dl.evento_id, dl.regla_id, dl.accion_id,
       dl.intentos, dl.estado, dl.error_mensaje
FROM dead_letter dl
WHERE dl.estado IN ('pendiente', 'en_revision')
ORDER BY dl.fecha_fallo DESC;

-- Reglas con dependencias no resueltas
CREATE VIEW v_reglas_dependencias_no_resueltas AS
SELECT r.id, r.identificador, r.dependencias_json
FROM regla_automatizacion r
WHERE r.estado = 'activa'
  AND r.dependencias_json IS NOT NULL
  AND r.dependencias_json != '[]'
  AND EXISTS (
    SELECT 1 FROM json_each(r.dependencias_json) dep
    WHERE dep.value NOT IN (SELECT id FROM regla_automatizacion WHERE estado = 'activa')
  );

-- Estadísticas de automatización
CREATE VIEW v_estadisticas_automatizacion AS
SELECT 
    (SELECT COUNT(*) FROM regla_automatizacion WHERE estado = 'activa') as reglas_activas,
    (SELECT COUNT(*) FROM regla_automatizacion WHERE estado = 'inactiva') as reglas_inactivas,
    (SELECT COUNT(*) FROM ejecucion_automatizacion WHERE estado = 'en_proceso') as ejecuciones_en_proceso,
    (SELECT COUNT(*) FROM ejecucion_automatizacion WHERE estado = 'fallido' AND fecha_inicio >= datetime('now', '-24 hour')) as fallos_24h,
    (SELECT COUNT(*) FROM tarea_pendiente WHERE estado IN ('pendiente', 'reintento')) as tareas_pendientes,
    (SELECT COUNT(*) FROM dead_letter WHERE estado = 'pendiente') as dead_letter_pendientes,
    (SELECT COUNT(*) FROM incidencia_automatizacion WHERE estado = 'abierta') as incidencias_abiertas;

-- ============================================================================
-- TRIGGERS
-- ============================================================================

CREATE TRIGGER trg_regla_modificacion
AFTER UPDATE ON regla_automatizacion
BEGIN
    UPDATE regla_automatizacion SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

CREATE TRIGGER trg_tarea_programada_modificacion
AFTER UPDATE ON tarea_programada
BEGIN
    UPDATE tarea_programada SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- Trigger para generar evento cuando se inserta en outbox (referencia - implementado en EventStore)
/*
CREATE TRIGGER trg_outbox_evento_insert
AFTER INSERT ON outbox
BEGIN
    -- Notificar a MSDA (si usa notificaciones) o actualizar flag
    UPDATE msda_config SET valor = datetime('now') WHERE clave = 'ultimo_evento_outbox';
END;
*/

-- ============================================================================
-- FIN 09_automatizacion.sql
-- ============================================================================