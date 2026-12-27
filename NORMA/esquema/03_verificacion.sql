-- 03_verificacion.sql
-- Base de datos: norma_verificacion.sqlite
-- Versión esquema: 1
-- Descripción: Definición de baterías, verificadores, ejecuciones y resultados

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
-- BATERÍAS DE VERIFICACIÓN
-- ============================================================================

CREATE TABLE bateria (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    nombre TEXT NOT NULL UNIQUE,                  -- 'COMPLETAS', 'SEGURIDAD', 'DOCUMENTACION', 'DATOS', 'INTEGRACION', 'RENDIMIENTO', 'DESPLIEGUE', 'CUMPLIMIENTO', 'PUBLICACION'
    descripcion TEXT,
    checks_json TEXT NOT NULL,                    -- JSON array IDs verificadores (strings)
    perfiles_json TEXT,                           -- JSON array perfiles compatibles: ['basica', 'completa', 'seguridad']
    timeout_segundos INTEGER DEFAULT 300,
    version INTEGER DEFAULT 1,
    estado TEXT DEFAULT 'activa',                 -- 'activa' | 'inactiva' | 'obsoleta' | 'borrador'
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TRIGGER trg_bateria_modificacion
AFTER UPDATE ON bateria
BEGIN
    UPDATE bateria SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- ============================================================================
-- VERIFICADORES (Registro autorizado - metadatos, NO código)
-- ============================================================================

CREATE TABLE verificador (
    id TEXT PRIMARY KEY,                          -- 'CTRL_IA_001', 'CTRL_SEC_001', 'CTRL_DOC_001', etc.
    nombre TEXT NOT NULL,
    descripcion TEXT,
    modulo TEXT NOT NULL,                         -- 'norma.analyzers.security'
    funcion TEXT NOT NULL,                        -- 'auditar_ia_security'
    version_requerida TEXT,                       -- Versión mínima motor compatible
    parametros_schema_json TEXT,                  -- JSON Schema validación parámetros
    categorias_proyecto_json TEXT,                -- Proyectos compatibles (JSON array)
    requisitos_previos_json TEXT,                 -- Prerequisitos
    nivel_riesgo TEXT DEFAULT 'bajo',             -- 'bajo' | 'medio' | 'alto' | 'critico'
    capacidades_json TEXT,                        -- Capacidades requeridas (FS, red, red_admin, etc.)
    timeout_maximo_seg INTEGER DEFAULT 300,
    version_minima_motor TEXT,                    -- Versión mínima motor NORMA
    estado TEXT DEFAULT 'activo',                 -- 'activo' | 'obsoleto' | 'experimental' | 'deprecated'
    fecha_registro DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_actualizacion DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TRIGGER trg_verificador_modificacion
AFTER UPDATE ON verificador
BEGIN
    UPDATE verificador SET fecha_actualizacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- ============================================================================
-- EJECUCIÓN INDIVIDUAL DE VERIFICADOR
-- ============================================================================

CREATE TABLE ejecucion_verificacion (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    bateria_id BLOB REFERENCES bateria(id),
    proyecto_id BLOB NOT NULL,                    -- UUIDv7 proyecto (ref norma_proyectos.sqlite)
    verificador_id TEXT NOT NULL,                 -- ID verificador (ref verificador.id)
    parametros_json TEXT,                         -- Parámetros usados en esta ejecución
    estado TEXT NOT NULL,                         -- 'pendiente' | 'en_proceso' | 'completado' | 'fallido' | 'cancelado' | 'timeout'
    resultado_json TEXT,                          -- Resultado estructurado del verificador
    evidencias_json TEXT,                         -- JSON array IDs evidencias generadas
    duracion_ms INTEGER,
    error_mensaje TEXT,
    version_motor TEXT,                           -- Versión motor NORMA usado
    version_verificador TEXT,                     -- Versión verificador ejecutado
    fecha_inicio DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_fin DATETIME,
    
    FOREIGN KEY (bateria_id) REFERENCES bateria(id)
);

CREATE INDEX idx_ejecucion_proyecto ON ejecucion_verificacion(proyecto_id);
CREATE INDEX idx_ejecucion_bateria ON ejecucion_verificacion(bateria_id);
CREATE INDEX idx_ejecucion_verificador ON ejecucion_verificacion(verificador_id);
CREATE INDEX idx_ejecucion_fecha ON ejecucion_verificacion(fecha_inicio);
CREATE INDEX idx_ejecucion_estado ON ejecucion_verificacion(estado);

-- ============================================================================
-- EJECUCIÓN COMPLETA DE BATERÍA
-- ============================================================================

CREATE TABLE bateria_ejecucion (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    bateria_id BLOB REFERENCES bateria(id),
    proyecto_id BLOB NOT NULL,                    -- UUIDv7 proyecto
    estado TEXT NOT NULL,                         -- 'pendiente' | 'en_proceso' | 'completado' | 'fallido' | 'cancelado' | 'parcial'
    resumen_json TEXT,                            -- Resumen agregado: {verificados, superados, fallidos, advertencias, por_check}
    evidencias_json TEXT,                         -- Evidencias agregadas (JSON array IDs)
    fecha_inicio DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_fin DATETIME,
    version_motor TEXT,                           -- Versión motor NORMA
    version_catalogo TEXT,                        -- Versión catálogo usada
    configuracion_json TEXT,                      -- Config usada (perfil, timeouts, exclusiones)
    duracion_total_ms INTEGER,
    
    FOREIGN KEY (bateria_id) REFERENCES bateria(id)
);

CREATE INDEX idx_bateria_ejecucion_proyecto ON bateria_ejecucion(proyecto_id);
CREATE INDEX idx_bateria_ejecucion_bateria ON bateria_ejecucion(bateria_id);
CREATE INDEX idx_bateria_ejecucion_fecha ON bateria_ejecucion(fecha_inicio);

-- ============================================================================
-- RESULTADOS AGREGADOS POR CHECK (Para dashboards)
-- ============================================================================

CREATE TABLE check_resultado_agregado (
    id BLOB PRIMARY KEY,
    bateria_ejecucion_id BLOB NOT NULL REFERENCES bateria_ejecucion(id) ON DELETE CASCADE,
    check_id TEXT NOT NULL,                       -- ID del check (ej. 'secretos', 'cripto_debil', 'ia_security')
    nombre_check TEXT,
    tipo_check TEXT,                              -- 'secretos' | 'cripto' | 'http' | 'pqc' | 'suministro' | 'workflow' | 'ia_security' | 'ia_security_doc'
    estado TEXT NOT NULL,                         -- 'superado' | 'fallido' | 'advertencia' | 'no_aplicable' | 'error'
    verificados INTEGER DEFAULT 0,
    superados INTEGER DEFAULT 0,
    fallidos INTEGER DEFAULT 0,
    advertencias INTEGER DEFAULT 0,
    detalles_json TEXT,                           -- Detalles específicos del check
    fecha DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_check_resultado_ejecucion ON check_resultado_agregado(bateria_ejecucion_id);
CREATE INDEX idx_check_resultado_check ON check_resultado_agregado(check_id);

-- ============================================================================
-- BATERÍAS PREDEFINIDAS (Datos semilla)
-- ============================================================================

INSERT INTO bateria (id, nombre, descripcion, checks_json, perfiles_json, timeout_segundos, version, estado) VALUES
(uuid7(), 'COMPLETAS', 'Ejecuta todas las verificaciones: verificar + documentacion + seguridad',
 '["CTRL_DOC_001", "CTRL_SEC_001", "CTRL_COD_001", "CTRL_IA_001", "CTRL_DOC_AFI_001", "CTRL_SBOM_001"]',
 '["completa", "certificacion"]', 600, 1, 'activa'),

(uuid7(), 'SEGURIDAD', 'Auditoría completa de seguridad',
 '["CTRL_SEC_001", "CTRL_IA_001", "CTRL_SBOM_001"]',
 '["basica", "completa", "seguridad"]', 300, 1, 'activa'),

(uuid7(), 'DOCUMENTACION', 'Auditoría documental completa',
 '["CTRL_DOC_001", "CTRL_DOC_AFI_001"]',
 '["basica", "completa", "documentacion"]', 180, 1, 'activa'),

(uuid7(), 'CODIGO', 'Auditoría de código - Duplicación',
 '["CTRL_COD_001"]',
 '["completa", "codigo"]', 180, 1, 'activa'),

(uuid7(), 'IA_SECURITY', 'Seguridad específica de IA',
 '["CTRL_IA_001"]',
 '["completa", "ia"]', 180, 1, 'activa'),

(uuid7(), 'SBOM', 'Verificación cadena de suministro - SBOM',
 '["CTRL_SBOM_001"]',
 '["completa", "suministro"]', 180, 1, 'activa'),

(uuid7(), 'DATOS', 'Verificación integridad de datos (pendiente implementación)',
 '[]',
 '["completa"]', 120, 1, 'inactiva'),

(uuid7(), 'INTEGRACION', 'Verificación integración (pendiente implementación)',
 '[]',
 '["completa"]', 300, 1, 'inactiva'),

(uuid7(), 'RENDIMIENTO', 'Verificación rendimiento (pendiente implementación)',
 '[]',
 '["completa"]', 300, 1, 'inactiva'),

(uuid7(), 'DESPLIEGUE', 'Verificación despliegue (pendiente implementación)',
 '[]',
 '["completa"]', 300, 1, 'inactiva'),

(uuid7(), 'CUMPLIMIENTO', 'Verificación cumplimiento normativo (pendiente implementación)',
 '[]',
 '["completa"]', 300, 1, 'inactiva'),

(uuid7(), 'PUBLICACION', 'Validación previa a publicación',
 '["CTRL_DOC_001", "CTRL_SEC_001", "CTRL_COD_001", "CTRL_IA_001"]',
 '["completa", "publicacion"]', 300, 1, 'activa'),

(uuid7(), 'COMPLETAS', 'Verificación completa fusionada',
 '["CTRL_DOC_001", "CTRL_SEC_001", "CTRL_COD_001", "CTRL_IA_001", "CTRL_DOC_AFI_001", "CTRL_SBOM_001"]',
 '["completa", "certificacion"]', 600, 1, 'activa');

-- ============================================================================
-- VERIFICADORES AUTORIZADOS (Datos semilla - sincronizados con código)
-- ============================================================================

INSERT INTO verificador (id, nombre, descripcion, modulo, funcion, version_requerida, parametros_schema_json, categorias_proyecto_json, requisitos_previos_json, nivel_riesgo, capacidades_json, timeout_maximo_seg, version_minima_motor, estado) VALUES
('CTRL_IA_001', 'Seguridad IA - Prompt Injection/Extraction/Poisoning/Tool Abuse', -- norma: ignore-ai-pattern
 'Detecta patrones de prompt injection, model extraction, data poisoning, tool abuse en código con entrada usuario', -- norma: ignore-ai-pattern
 'norma.analyzers.security', 'auditar_ia_security', '2.0.0', '{}', '[]', '{}', 'alto', '["fs_read"]', 120, '2.0.0', 'activo'),

('CTRL_SEC_001', 'Auditoría Seguridad General',
 'Auditoría completa: secretos, cripto débil, HTTP plano, PQC, SBOM/suministro, workflows, IA',
 'norma.analyzers.security', 'auditar_seguridad', '2.0.0', '{}', '[]', '{}', 'medio', '["fs_read"]', 300, '1.0.0', 'activo'),

('CTRL_DOC_001', 'Auditoría Documental Completa',
 'Verifica documentos obligatorios, enlaces, afirmaciones PQC/certificación/equidad contra evidencia',
 'norma.analyzers.documentation', 'auditar_documentacion', '2.0.0', '{}', '[]', '{}', 'bajo', '["fs_read"]', 120, '1.0.0', 'activo'),

('CTRL_COD_001', 'Auditoría Código - Duplicación',
 'Detecta duplicación de constantes entre ficheros sin fuente única de verdad',
 'norma.analyzers.duplicacion', 'auditar_codigo', '1.0.0', '{}', '[]', '{}', 'medio', '["fs_read"]', 120, '1.0.0', 'activo'),

('CTRL_DOC_AFI_001', 'Auditoría Afirmaciones Documentales',
 'Verifica certificaciones y declaraciones PQC contra evidencia real en repositorio',
 'norma.analyzers.documentation', '_afirmaciones', '1.0.0', '{}', '[]', '{}', 'medio', '["fs_read"]', 60, '1.0.0', 'activo'),

('CTRL_SBOM_001', 'Auditoría Supply Chain - SBOM',
 'Verifica SBOM SPDX 2.3, estados declarada/resuelta/verificada, detección deriva',
 'norma.core.sbom', 'evaluar_suministro', '1.0.0', '{}', '[]', '{}', 'medio', '["fs_read"]', 180, '1.0.0', 'activo');

-- ============================================================================
-- TRIGGERS
-- ============================================================================

CREATE TRIGGER trg_bateria_modificacion
AFTER UPDATE ON bateria
BEGIN
    UPDATE bateria SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

CREATE TRIGGER trg_verificador_modificacion
AFTER UPDATE ON verificador
BEGIN
    UPDATE verificador SET fecha_actualizacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- ============================================================================
-- VISTAS ÚTILES
-- ============================================================================

-- Baterías activas con sus verificadores
CREATE VIEW v_baterias_activas AS
SELECT b.id, b.nombre, b.descripcion, b.timeout_segundos, b.estado,
       json_array_length(b.checks_json) as num_checks,
       json_array_length(b.perfiles_json) as num_perfiles
FROM bateria b
WHERE b.estado = 'activa';

-- Verificadores activos por categoría
CREATE VIEW v_verificadores_activos AS
SELECT v.id, v.nombre, v.nivel_riesgo, v.timeout_maximo_seg, v.estado
FROM verificador v
WHERE v.estado = 'activo'
ORDER BY v.nivel_riesgo DESC, v.nombre;

-- Ejecuciones recientes
CREATE VIEW v_ejecuciones_recientes AS
SELECT e.id, e.bateria_id, b.nombre as bateria_nombre, e.proyecto_id,
       e.verificador_id, e.estado, e.fecha_inicio, e.fecha_fin,
       e.duracion_ms, e.version_motor
FROM ejecucion_verificacion e
JOIN bateria b ON e.bateria_id = b.id
WHERE e.fecha_inicio >= datetime('now', '-7 day')
ORDER BY e.fecha_inicio DESC;

-- Estadísticas por verificador
CREATE VIEW v_estadisticas_verificador AS
SELECT v.id, v.nombre,
       COUNT(e.id) as total_ejecuciones,
       SUM(CASE WHEN e.estado = 'completado' THEN 1 ELSE 0 END) as completadas,
       SUM(CASE WHEN e.estado = 'fallido' THEN 1 ELSE 0 END) as fallidas,
       AVG(e.duracion_ms) as duracion_media_ms
FROM verificador v
LEFT JOIN ejecucion_verificacion e ON v.id = e.verificador_id
WHERE v.estado = 'activo'
GROUP BY v.id, v.nombre;

-- ============================================================================
-- FIN 03_verificacion.sql
-- ============================================================================