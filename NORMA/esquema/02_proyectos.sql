-- 02_proyectos.sql
-- Base de datos: norma_proyectos.sqlite
-- Versión esquema: 1
-- Descripción: Información particular de cada proyecto — identidad, perfil, aplicabilidad, excepciones, responsables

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
-- PROYECTO
-- ============================================================================

CREATE TABLE proyecto (
    id BLOB PRIMARY KEY,                          -- UUIDv7 binario
    nombre TEXT NOT NULL,
    descripcion TEXT,
    version TEXT,                                 -- Versión del proyecto (SemVer)
    lenguaje_base TEXT,                           -- 'python', 'javascript', 'rust', 'go', 'java', etc.
    tecnologias_json TEXT,                        -- JSON array: ['python', 'django', 'postgresql']
    jurisdiccion_json TEXT,                       -- JSON array: ['ES', 'EU']
    sector TEXT,                                  -- 'tecnologia', 'finanzas', 'salud', 'publico', 'educacion'
    tamano TEXT,                                  -- 'micro' | 'pequena' | 'mediana' | 'grande' | 'empresa'
    perfil_seguridad_json TEXT,                   -- JSON: datos para ENS/ISO (clasificación datos, impacto, etc.)
    nivel_ens TEXT,                               -- 'basica' | 'media' | 'alta' | 'no_aplicable'
    configuracion_json TEXT,                      -- Config completa .norma/config.json (JSON)
    version_catalogo_aplicable TEXT,              -- Versión catálogo usada para última evaluación
    estado TEXT DEFAULT 'activo',                 -- 'activo' | 'archivado' | 'en_migracion'
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_ultima_evaluacion DATETIME
);

CREATE INDEX idx_proyecto_estado ON proyecto(estado);
CREATE INDEX idx_proyecto_fecha_eval ON proyecto(fecha_ultima_evaluacion);

-- Trigger actualización fecha_modificacion
CREATE TRIGGER trg_proyecto_modificacion
AFTER UPDATE ON proyecto
BEGIN
    UPDATE proyecto SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- ============================================================================
-- APLICABILIDAD (Obligaciones aplicables al proyecto)
-- ============================================================================

CREATE TABLE aplicabilidad (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    proyecto_id BLOB NOT NULL REFERENCES proyecto(id) ON DELETE CASCADE,
    obligacion_id BLOB NOT NULL,                  -- UUIDv7 binario (ref catálogo norma_catalogo.sqlite)
    estado TEXT NOT NULL,                         -- 'APLICABLE' | 'NO_APLICABLE' | 'CONDICIONAL' | 'VOLUNTARIO' | 'PENDIENTE' | 'EXENTO' | 'DESCONOCIDO'
    justificacion TEXT,                           -- Justificación si NO_APLICABLE/EXENTO/CONDICIONAL
    version_catalogo TEXT NOT NULL,               -- Versión catálogo usada para determinación
    fecha_determinacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    responsable_id BLOB,                          -- UUIDv7 responsable (ref responsable.id)
    fecha_revision DATE,                          -- Próxima revisión programada
    observaciones TEXT,
    
    FOREIGN KEY (proyecto_id) REFERENCES proyecto(id) ON DELETE CASCADE,
    UNIQUE(proyecto_id, obligacion_id, version_catalogo)
);

CREATE INDEX idx_aplicabilidad_proyecto ON aplicabilidad(proyecto_id);
CREATE INDEX idx_aplicabilidad_obligacion ON aplicabilidad(obligacion_id);
CREATE INDEX idx_aplicabilidad_estado ON aplicabilidad(estado);
CREATE INDEX idx_aplicabilidad_version ON aplicabilidad(version_catalogo);

-- ============================================================================
-- EXCEPCIONES DE SEGURIDAD / CUMPLIMIENTO
-- ============================================================================

CREATE TABLE excepcion (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    proyecto_id BLOB NOT NULL REFERENCES proyecto(id) ON DELETE CASCADE,
    obligacion_id BLOB NOT NULL,                  -- Obligación exceptuada
    control_id BLOB,                              -- Control relacionado (opcional)
    justificacion TEXT NOT NULL,                  -- Justificación técnica/operativa
    riesgo_residual_json TEXT,                    -- JSON: {nivel: 'alto|medio|bajo', descripcion: '', probabilidad: '', impacto: ''}
    controles_compensatorios_json TEXT,           -- JSON array: controles compensatorios aplicados
    responsable_id BLOB NOT NULL,                 -- Responsable de la excepción (ejecutor)
    aprobador_id BLOB,                            -- Quién aprueba (puede ser distinto)
    fecha_inicio DATE NOT NULL,                   -- Inicio vigencia excepción
    fecha_fin DATE NOT NULL,                      -- Caducidad obligatoria (máx. 1 año recomendado)
    estado TEXT DEFAULT 'pendiente',              -- 'pendiente' | 'aprobada' | 'rechazada' | 'caducada' | 'revocada'
    fecha_aprobacion DATETIME,
    evidencia_json TEXT,                          -- Evidencias de compensación (JSON array IDs evidencias)
    condiciones_json TEXT,                        -- Condiciones de mantenimiento
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (proyecto_id) REFERENCES proyecto(id) ON DELETE CASCADE
);

CREATE INDEX idx_excepcion_proyecto ON excepcion(proyecto_id);
CREATE INDEX idx_excepcion_estado ON excepcion(estado);
CREATE INDEX idx_excepcion_fecha_fin ON excepcion(fecha_fin);

CREATE TRIGGER trg_excepcion_modificacion
AFTER UPDATE ON excepcion
BEGIN
    UPDATE excepcion SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- ============================================================================
-- RESPONSABLES / ACTORES
-- ============================================================================

CREATE TABLE responsable (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    nombre TEXT NOT NULL,
    email TEXT,
    rol TEXT,                                     -- 'propietario' | 'aprobador' | 'ejecutor' | 'auditor' | 'gestor_riesgos' | 'dpo' | 'ciso'
    proyecto_id BLOB REFERENCES proyecto(id),     -- NULL = responsable global/instalación
    capacidades_json TEXT,                        -- JSON array: ['aprobar_excepciones', 'firmar_evidencias', 'gestionar_riesgos']
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    activo BOOLEAN DEFAULT 1
);

CREATE INDEX idx_responsable_proyecto ON responsable(proyecto_id);
CREATE INDEX idx_responsable_email ON responsable(email);

-- ============================================================================
-- CONFIGURACIÓN DEL PROYECTO (Persistencia de .norma/config.json)
-- ============================================================================

CREATE TABLE configuracion_proyecto (
    id BLOB PRIMARY KEY,                          -- UUIDv7 (normalmente = proyecto_id)
    proyecto_id BLOB NOT NULL UNIQUE REFERENCES proyecto(id) ON DELETE CASCADE,
    configuracion_json TEXT NOT NULL,             -- JSON completo .norma/config.json
    version_esquema_config INTEGER DEFAULT 1,     -- Versión esquema config
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (proyecto_id) REFERENCES proyecto(id) ON DELETE CASCADE
);

CREATE TRIGGER trg_config_modificacion
AFTER UPDATE ON configuracion_proyecto
BEGIN
    UPDATE configuracion_proyecto SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- ============================================================================
-- PERFILES DE ESTRUCTURA (nivel basica/completa)
-- ============================================================================

CREATE TABLE perfil_estructura (
    id BLOB PRIMARY KEY,
    proyecto_id BLOB NOT NULL REFERENCES proyecto(id) ON DELETE CASCADE,
    nivel TEXT NOT NULL,                          -- 'basica' | 'completa' | 'personalizado'
    documentos_requeridos_json TEXT,              -- Override documentos obligatorios
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (proyecto_id) REFERENCES proyecto(id) ON DELETE CASCADE
);

-- ============================================================================
-- HISTORIAL DE EVALUACIONES DEL PROYECTO
-- ============================================================================

CREATE TABLE evaluacion_proyecto (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    proyecto_id BLOB NOT NULL REFERENCES proyecto(id) ON DELETE CASCADE,
    version_catalogo TEXT NOT NULL,               -- Versión catálogo usada
    tipo_evaluacion TEXT,                         -- 'completa' | 'incremental' | 'certificacion' | 'revision'
    estado TEXT,                                  -- 'en_curso' | 'completada' | 'fallida' | 'cancelada'
    resumen_json TEXT,                            -- JSON: {verificados, superados, fallidos, advertencias}
    incidencias_json TEXT,                        -- JSON array incidencias
    evidencias_json TEXT,                         -- JSON array IDs evidencias
    fecha_inicio DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_fin DATETIME,
    duracion_ms INTEGER,
    version_motor TEXT,                           -- Versión motor NORMA
    version_catalogo_usada TEXT,                  -- Versión catálogo usada
    observaciones TEXT,
    
    FOREIGN KEY (proyecto_id) REFERENCES proyecto(id) ON DELETE CASCADE
);

CREATE INDEX idx_evaluacion_proyecto ON evaluacion_proyecto(proyecto_id);
CREATE INDEX idx_evaluacion_fecha ON evaluacion_proyecto(fecha_inicio);

-- ============================================================================
-- ESTADO DE CUMPLIMIENTO AGREGADO POR PROYECTO
-- ============================================================================

CREATE TABLE cumplimiento_proyecto (
    id BLOB PRIMARY KEY,
    proyecto_id BLOB NOT NULL UNIQUE REFERENCES proyecto(id) ON DELETE CASCADE,
    version_catalogo TEXT NOT NULL,               -- Versión catálogo evaluada
    total_obligaciones INTEGER DEFAULT 0,
    obligaciones_aplicables INTEGER DEFAULT 0,
    obligaciones_superadas INTEGER DEFAULT 0,
    obligaciones_no_superadas INTEGER DEFAULT 0,
    obligaciones_pendientes INTEGER DEFAULT 0,
    obligaciones_no_aplicables INTEGER DEFAULT 0,
    obligaciones_exentas INTEGER DEFAULT 0,
    controles_verificados INTEGER DEFAULT 0,
    controles_no_superados INTEGER DEFAULT 0,
    excepciones_activas INTEGER DEFAULT 0,
    excepciones_caducadas INTEGER DEFAULT 0,
    puntuacion_global REAL,                       -- 0.0 - 1.0
    nivel_cumplimiento TEXT,                      -- 'excelente' | 'bueno' | 'aceptable' | 'insuficiente' | 'critico'
    fecha_calculo DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_proxima_revision DATE,
    
    FOREIGN KEY (proyecto_id) REFERENCES proyecto(id) ON DELETE CASCADE
);

CREATE TRIGGER trg_cumplimiento_modificacion
AFTER UPDATE ON cumplimiento_proyecto
BEGIN
    UPDATE cumplimiento_proyecto SET fecha_calculo = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- ============================================================================
-- METADATOS DEL PROYECTO (Clave-valor extensible)
-- ============================================================================

CREATE TABLE proyecto_metadato (
    proyecto_id BLOB NOT NULL REFERENCES proyecto(id) ON DELETE CASCADE,
    clave TEXT NOT NULL,
    valor TEXT,
    tipo TEXT,                                    -- 'string' | 'number' | 'boolean' | 'json' | 'date'
    descripcion TEXT,
    fecha_actualizacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (proyecto_id, clave)
);

-- ============================================================================
-- VISTAS ÚTILES
-- ============================================================================

-- Proyectos con evaluación pendiente
CREATE VIEW v_proyectos_sin_evaluacion_reciente AS
SELECT p.id, p.nombre, p.fecha_ultima_evaluacion,
       date('now', '-90 day') as limite_90_dias
FROM proyecto p
WHERE p.estado = 'activo'
  AND (p.fecha_ultima_evaluacion IS NULL OR p.fecha_ultima_evaluacion < date('now', '-90 day'));

-- Excepciones próximas a caducar (30 días)
CREATE VIEW v_excepciones_proximas_caducar AS
SELECT e.id, e.proyecto_id, p.nombre as proyecto, e.fecha_fin,
       julianday(e.fecha_fin) - julianday('now') as dias_restantes
FROM excepcion e
JOIN proyecto p ON e.proyecto_id = p.id
WHERE e.estado = 'aprobada'
  AND e.fecha_fin <= date('now', '+30 day')
  AND e.fecha_fin >= date('now')
ORDER BY e.fecha_fin;

-- Excepciones caducadas
CREATE VIEW v_excepciones_caducadas AS
SELECT e.id, e.proyecto_id, p.nombre as proyecto, e.fecha_fin
FROM excepcion e
JOIN proyecto p ON e.proyecto_id = p.id
WHERE e.estado = 'aprobada'
  AND e.fecha_fin < date('now');

-- Proyectos con excepciones caducadas
CREATE VIEW v_proyectos_con_excepciones_caducadas AS
SELECT DISTINCT p.id, p.nombre
FROM proyecto p
JOIN excepcion e ON p.id = e.proyecto_id
WHERE e.estado = 'aprobada' AND e.fecha_fin < date('now');

-- Proyectos por nivel ENS
CREATE VIEW v_proyectos_por_nivel_ens AS
SELECT nivel_ens, COUNT(*) as total
FROM proyecto
WHERE estado = 'activo'
GROUP BY nivel_ens;

-- ============================================================================
-- TRIGGERS DE MANTENIMIENTO
-- ============================================================================

CREATE TRIGGER trg_proyecto_modificacion
AFTER UPDATE ON proyecto
BEGIN
    UPDATE proyecto SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

CREATE TRIGGER trg_responsable_modificacion
AFTER UPDATE ON responsable
BEGIN
    UPDATE responsable SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- ============================================================================
-- FIN 02_proyectos.sql
-- ============================================================================