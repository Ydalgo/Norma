-- 04_evidencias.sql
-- Base de datos: norma_evidencias.sqlite
-- Versión esquema: 1
-- Descripción: Metadatos de evidencias, hashes, custodia, integridad y retención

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
-- EVIDENCIAS
-- ============================================================================

CREATE TABLE evidencia (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    proyecto_id BLOB NOT NULL,                    -- UUIDv7 proyecto (ref norma_proyectos.sqlite)
    tipo TEXT NOT NULL,                           -- 'documental' | 'tecnica' | 'testigo' | 'pericial' | 'automatica' | 'configuracion' | 'codigo' | 'log'
    requisito_id BLOB,                            -- Obligación/control relacionado (UUIDv7 binario)
    prueba_id BLOB,                               -- Ejecución de prueba relacionada (UUIDv7 binario)
    descripcion TEXT,
    contenido_hash TEXT NOT NULL,                 -- SHA-256 hex (64 chars)
    algoritmo_hash TEXT DEFAULT 'SHA-256',        -- Algoritmo usado
    contenido_ref TEXT,                           -- Ruta, URI o referencia al archivo
    ejecutado_por TEXT,                           -- Comando, script, herramienta, persona
    parametros_json TEXT,                         -- Parámetros de ejecución (JSON)
    entorno_json TEXT,                            -- Entorno de ejecución (JSON)
    salida_json TEXT,                             -- Salida capturada (JSON o texto)
    estado TEXT DEFAULT 'recopilada',             -- 'recopilada' | 'validada' | 'rechazada' | 'expirada' | 'en_revision'
    validado_por BLOB,                            -- UUIDv7 validador
    fecha_recopilacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_validacion DATETIME,
    fecha_expiracion DATETIME,
    clasificacion_confidencialidad TEXT DEFAULT 'interna', -- 'publica' | 'interna' | 'confidencial' | 'restringida'
    retencion_hasta DATE,                         -- Fecha límite retención legal
    cadena_custodia_json TEXT,                    -- JSON array pasos custodia
    metadatos_adicionales_json TEXT,              -- Metadatos extensibles
    
    -- Índices se crean abajo
);

CREATE INDEX idx_evidencia_proyecto ON evidencia(proyecto_id);
CREATE INDEX idx_evidencia_requisito ON evidencia(requisito_id);
CREATE INDEX idx_evidencia_prueba ON evidencia(prueba_id);
CREATE INDEX idx_evidencia_hash ON evidencia(contenido_hash);
CREATE INDEX idx_evidencia_tipo ON evidencia(tipo);
CREATE INDEX idx_evidencia_estado ON evidencia(estado);
CREATE INDEX idx_evidencia_fecha ON evidencia(fecha_recopilacion);

-- ============================================================================
-- MANIFIESTO DE EVIDENCIA (Integridad y custodia)
-- ============================================================================

CREATE TABLE manifiesto_evidencia (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    evidencia_id BLOB NOT NULL REFERENCES evidencia(id) ON DELETE CASCADE,
    algoritmo_hash TEXT DEFAULT 'SHA-256',
    hash_valor TEXT NOT NULL,                     -- Hash del archivo de evidencia
    tamano_bytes INTEGER,                         -- Tamaño en bytes
    ruta_almacenamiento TEXT,                     -- Ruta relativa en almacenamiento (ej. 'evidencias/2026/12/uuidv7.txt')
    fecha_registro DATETIME DEFAULT CURRENT_TIMESTAMP,
    registrado_por BLOB,                          -- UUIDv7 responsable
    verificado BOOLEAN DEFAULT 0,
    fecha_verificacion DATETIME,
    verificado_por BLOB,                          -- UUIDv7 verificador
    hash_manifiesto_anterior TEXT,                -- Hash manifiesto anterior (cadena custodia)
    hash_manifiesto_actual TEXT NOT NULL,         -- SHA-256(this_row || hash_anterior)
    
    FOREIGN KEY (evidencia_id) REFERENCES evidencia(id) ON DELETE CASCADE
);

CREATE INDEX idx_manifiesto_evidencia ON manifiesto_evidencia(evidencia_id);
CREATE INDEX idx_manifiesto_hash ON manifiesto_evidencia(hash_manifiesto_actual);

-- ============================================================================
-- ALMACENAMIENTO DE ARCHIVOS (Metadatos de almacenamiento físico)
-- ============================================================================

CREATE TABLE almacenamiento_evidencia (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    evidencia_id BLOB NOT NULL REFERENCES evidencia(id) ON DELETE CASCADE,
    ruta_relativa TEXT NOT NULL,                  -- Ruta relativa en almacenamiento
    ruta_absoluta TEXT,                           -- Ruta absoluta (si aplica)
    sistema_almacenamiento TEXT DEFAULT 'local',  -- 'local' | 's3' | 'gcs' | 'azure' | 'nfs'
    bucket TEXT,                                  -- Bucket si cloud
    region TEXT,                                  -- Región si cloud
    cifrado BOOLEAN DEFAULT 0,                    -- Si está cifrado en reposo
    algoritmo_cifrado TEXT,                       -- 'AES-256-GCM', 'ChaCha20-Poly1305'
    clave_cifrado_ref TEXT,                       -- Referencia a clave en norma_seguridad.sqlite
    tamano_bytes INTEGER,
    fecha_subida DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_ultimo_acceso DATETIME,
    contador_accesos INTEGER DEFAULT 0,
    replicado BOOLEAN DEFAULT 0,                  -- Si tiene réplica
    ubicacion_replica TEXT,                       -- Ubicación réplica si aplica
    
    FOREIGN KEY (evidencia_id) REFERENCES evidencia(id) ON DELETE CASCADE
);

CREATE INDEX idx_almacenamiento_evidencia ON almacenamiento_evidencia(evidencia_id);

-- ============================================================================
-- CADENA DE CUSTODIA
-- ============================================================================

CREATE TABLE cadena_custodia (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    evidencia_id BLOB NOT NULL REFERENCES evidencia(id) ON DELETE CASCADE,
    accion TEXT NOT NULL,                         -- 'creacion' | 'acceso' | 'modificacion' | 'copia' | 'traslado' | 'verificacion' | 'eliminacion' | 'archivado'
    actor_tipo TEXT NOT NULL,                     -- 'usuario' | 'sistema' | 'automatizacion' | 'auditor'
    actor_id BLOB,                                -- UUIDv7 actor
    descripcion TEXT,                             -- Detalle de la acción
    ubicacion_origen TEXT,                        -- Ubicación antes
    ubicacion_destino TEXT,                       -- Ubicación después
    hash_antes TEXT,                              -- Hash antes de la acción
    hash_despues TEXT,                            -- Hash después de la acción
    metadatos_json TEXT,                          -- Contexto adicional (JSON)
    fecha DATETIME DEFAULT CURRENT_TIMESTAMP,
    hash_evento TEXT NOT NULL,                    -- SHA-256(evento) para integridad
    
    FOREIGN KEY (evidencia_id) REFERENCES evidencia(id) ON DELETE CASCADE
);

CREATE INDEX idx_custodia_evidencia ON cadena_custodia(evidencia_id);
CREATE INDEX idx_custodia_fecha ON cadena_custodia(fecha);

-- ============================================================================
-- VERIFICACIONES DE INTEGRIDAD
-- ============================================================================

CREATE TABLE verificacion_integridad (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    evidencia_id BLOB NOT NULL REFERENCES evidencia(id) ON DELETE CASCADE,
    tipo_verificacion TEXT NOT NULL,              -- 'hash' | 'firma' | 'cadena_custodia' | 'completa'
    algoritmo_hash TEXT DEFAULT 'SHA-256',
    hash_esperado TEXT,                           -- Hash esperado
    hash_calculado TEXT,                          -- Hash calculado en verificación
    resultado TEXT NOT NULL,                      -- 'valido' | 'invalido' | 'error' | 'parcial'
    detalles_json TEXT,                           -- Detalles adicionales (JSON)
    verificado_por BLOB,                          -- UUIDv7 verificador
    fecha_verificacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    proxima_verificacion DATE,                    -- Próxima verificación programada
    observaciones TEXT,
    
    FOREIGN KEY (evidencia_id) REFERENCES evidencia(id) ON DELETE CASCADE
);

CREATE INDEX idx_verificacion_evidencia ON verificacion_integridad(evidencia_id);
CREATE INDEX idx_verificacion_fecha ON verificacion_integridad(fecha_verificacion);
CREATE INDEX idx_verificacion_resultado ON verificacion_integridad(resultado);

-- ============================================================================
-- POLÍTICAS DE RETENCIÓN Y DISPOSICIÓN
-- ============================================================================

CREATE TABLE politica_retencion (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    nombre TEXT NOT NULL UNIQUE,
    descripcion TEXT,
    tipo_evidencia TEXT,                          -- 'documental' | 'tecnica' | 'automatica' | '*' (todas)
    proyecto_id BLOB,                             -- NULL = global
    duracion_dias INTEGER,                        -- Días de retención (NULL = indefinido)
    accion_vencimiento TEXT DEFAULT 'archivar',   -- 'eliminar' | 'archivar' | 'revisar' | 'notificar'
    accion_post_vencimiento_json TEXT,            -- Acciones adicionales post-vencimiento
    notificar_antes_dias INTEGER DEFAULT 30,      -- Días antes para notificar
    notificar_a_json TEXT,                        -- JSON array IDs responsables
    activo BOOLEAN DEFAULT 1,
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_retencion_proyecto ON politica_retencion(proyecto_id);

-- ============================================================================
-- TRIGGERS
-- ============================================================================

CREATE TRIGGER trg_evidencia_modificacion
AFTER UPDATE ON evidencia
BEGIN
    UPDATE evidencia SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

CREATE TRIGGER trg_custodia_hash_chain
AFTER INSERT ON cadena_custodia
BEGIN
    -- Actualizar hash_actual en manifiesto_evidencia
    UPDATE manifiesto_evidencia 
    SET hash_manifiesto_anterior = hash_manifiesto_actual,
        hash_manifiesto_actual = NEW.hash_evento
    WHERE evidencia_id = NEW.evidencia_id;
END;

-- ============================================================================
-- VISTAS ÚTILES
-- ============================================================================

-- Evidencias por proyecto y tipo
CREATE VIEW v_evidencias_por_proyecto_tipo AS
SELECT proyecto_id, tipo, COUNT(*) as total,
       SUM(CASE WHEN estado = 'validada' THEN 1 ELSE 0 END) as validadas,
       SUM(CASE WHEN estado = 'rechazada' THEN 1 ELSE 0 END) as rechazadas,
       SUM(CASE WHEN estado = 'expirada' THEN 1 ELSE 0 END) as expiradas
FROM evidencia
GROUP BY proyecto_id, tipo;

-- Evidencias próximas a expirar (30 días)
CREATE VIEW v_evidencias_proximas_expirar AS
SELECT e.id, e.proyecto_id, e.tipo, e.fecha_expiracion,
       julianday(e.fecha_expiracion) - julianday('now') as dias_restantes
FROM evidencia e
WHERE e.fecha_expiracion IS NOT NULL
  AND e.fecha_expiracion <= date('now', '+30 day')
  AND e.fecha_expiracion >= date('now')
  AND e.estado != 'expirada'
ORDER BY e.fecha_expiracion;

-- Evidencias expiradas
CREATE VIEW v_evidencias_expiradas AS
SELECT e.id, e.proyecto_id, e.tipo, e.fecha_expiracion,
       julianday('now') - julianday(e.fecha_expiracion) as dias_expirada
FROM evidencia e
WHERE e.fecha_expiracion IS NOT NULL
  AND e.fecha_expiracion < date('now')
  AND e.estado != 'expirada';

-- Evidencias sin verificar (pendientes > 7 días)
CREATE VIEW v_evidencias_sin_verificar AS
SELECT e.id, e.proyecto_id, e.tipo, e.fecha_recopilacion,
       julianday('now') - julianday(e.fecha_recopilacion) as dias_sin_verificar
FROM evidencia e
WHERE e.estado = 'recopilada'
  AND e.fecha_recopilacion <= date('now', '-7 day')
ORDER BY e.fecha_recopilacion;

-- Evidencias por requisito
CREATE VIEW v_evidencias_por_requisito AS
SELECT requisito_id, COUNT(*) as total_evidencias,
       SUM(CASE WHEN estado = 'validada' THEN 1 ELSE 0 END) as validadas
FROM evidencia
WHERE requisito_id IS NOT NULL
GROUP BY requisito_id;

-- Evidencias sin hash verificado
CREATE VIEW v_evidencias_sin_verificar_integridad AS
SELECT e.id, e.proyecto_id, e.tipo, e.fecha_recopilacion
FROM evidencia e
LEFT JOIN manifiesto_evidencia m ON e.id = m.evidencia_id
WHERE m.verificado = 0 OR m.id IS NULL
  AND e.estado IN ('recopilada', 'validada')
ORDER BY e.fecha_recopilacion;

-- ============================================================================
-- TRIGGERS
-- ============================================================================

CREATE TRIGGER trg_evidencia_modificacion
AFTER UPDATE ON evidencia
BEGIN
    UPDATE evidencia SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- Auto-registro en cadena de custodia al crear evidencia
CREATE TRIGGER trg_custodia_creacion
AFTER INSERT ON evidencia
BEGIN
    INSERT INTO cadena_custodia (id, evidencia_id, accion, actor_tipo, actor_id, descripcion, hash_antes, hash_despues, hash_evento)
    VALUES (
        uuid7(), NEW.id, 'creacion', 'sistema', NULL,
        'Evidencia creada automáticamente', '', NEW.contenido_hash,
        (SELECT hash FROM manifiesto_evidencia WHERE evidencia_id = NEW.id ORDER BY fecha_registro DESC LIMIT 1)
    );
END;

-- ============================================================================
-- VISTAS DE AUDITORÍA DE EVIDENCIAS
-- ============================================================================

-- Integridad de evidencias (hash vs manifiesto)
CREATE VIEW v_integridad_evidencias AS
SELECT e.id, e.proyecto_id, e.tipo, e.contenido_hash,
       m.hash_valor as hash_manifiesto,
       CASE WHEN e.contenido_hash = m.hash_valor THEN 'OK' ELSE 'MISMATCH' END as estado_integridad,
       m.verificado,
       m.fecha_verificacion
FROM evidencia e
LEFT JOIN manifiesto_evidencia m ON e.id = m.evidencia_id
ORDER BY m.verificado ASC, e.fecha_recopilacion DESC;

-- Evidencias sin verificar hace más de 30 días
CREATE VIEW v_evidencias_sin_verificar_30d AS
SELECT e.id, e.proyecto_id, e.tipo, e.fecha_recopilacion,
       julianday('now') - julianday(e.fecha_recopilacion) as dias_sin_verificar
FROM evidencia e
LEFT JOIN manifiesto_evidencia m ON e.id = m.evidencia_id
WHERE e.estado IN ('recopilada', 'validada')
  AND (m.verificado = 0 OR m.id IS NULL)
  AND e.fecha_recopilacion <= date('now', '-30 day')
ORDER BY e.fecha_recopilacion;

-- ============================================================================
-- FIN 04_evidencias.sql
-- ============================================================================