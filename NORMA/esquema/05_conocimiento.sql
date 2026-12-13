-- 05_conocimiento.sql
-- Base de datos: norma_conocimiento.sqlite
-- Versión esquema: 1
-- Descripción: Índices FTS5, grafo de dependencias, índices léxicos, embeddings opcionales - RECONSTRUIBLE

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
-- ÍNDICE FTS5 (Búsqueda textual completa)
-- ============================================================================

CREATE VIRTUAL TABLE indice_fts USING fts5(
    contenido,              -- Texto indexado
    tipo,                   -- 'norma' | 'obligacion' | 'control' | 'documento' | 'proyecto' | 'articulo' | 'apartado'
    referencia,             -- UUIDv7 textual de la entidad referenciada
    dominio,                -- Dominio normativo A..P
    criticidad,             -- C0..C5
    tokenize = 'porter unicode61'
);

-- Triggers para mantener FTS5 sincronizado (se invocan desde MSDA/generador)
-- Nota: Los triggers FTS5 requieren tabla shadow; aquí definimos la tabla virtual

-- ============================================================================
-- GRAFO DE DEPENDENCIAS Y RELACIONES SEMÁNTICAS
-- ============================================================================

CREATE TABLE grafo_dependencias (
    origen_id BLOB NOT NULL,          -- UUIDv7 origen
    destino_id BLOB NOT NULL,         -- UUIDv7 destino
    tipo_relacion TEXT NOT NULL,      -- 'depende_de' | 'equivalente_a' | 'deriva_de' | 'sustituye_a' | 'conflicta_con' | 'refina' | 'implementa' | 'verifica'
    peso REAL DEFAULT 1.0,            -- Peso de la relación (0.0 - 1.0)
    confianza REAL DEFAULT 1.0,       -- Confianza en la relación (0.0 - 1.0)
    fuente TEXT,                      -- 'manual' | 'inferida_ast' | 'inferida_semantica' | 'declarada'
    metadatos_json TEXT,              -- Metadatos adicionales
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (origen_id, destino_id, tipo_relacion)
);

CREATE INDEX idx_grafo_origen ON grafo_dependencias(origen_id);
CREATE INDEX idx_grafo_destino ON grafo_dependencias(destino_id);
CREATE INDEX idx_grafo_tipo ON grafo_dependencias(tipo_relacion);
CREATE INDEX idx_grafo_fuente ON grafo_dependencias(fuente);

-- ============================================================================
-- ÍNDICE DE SÍMBOLOS AST (Para análisis de código)
-- ============================================================================

CREATE TABLE indice_simbolos (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    proyecto_id BLOB,                             -- UUIDv7 proyecto (opcional, si es código de proyecto)
    archivo TEXT NOT NULL,                        -- Ruta relativa del archivo
    simbolo TEXT NOT NULL,                        -- Nombre del símbolo
    tipo_simbolo TEXT NOT NULL,                   -- 'function' | 'class' | 'constant' | 'variable' | 'method' | 'interface' | 'type' | 'macro' | 'parameter'
    alcance TEXT,                                 -- 'public' | 'private' | 'protected' | 'internal'
    firma TEXT,                                   -- Firma completa (para funciones/métodos)
    linea_inicio INTEGER NOT NULL,
    linea_fin INTEGER NOT NULL,
    hash_contenido TEXT NOT NULL,                 -- SHA-256 del contenido del símbolo
    complejidad_ciclomatica INTEGER,              -- Complejidad ciclomática (si aplica)
    lineas_codigo INTEGER,                        -- Líneas de código del símbolo
    dependencias_json TEXT,                       -- JSON array símbolos de los que depende
    complejidad_json TEXT,                        -- Métricas adicionales JSON
    fecha_indexacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    version_indexacion INTEGER DEFAULT 1
);

CREATE INDEX idx_simbolos_proyecto ON indice_simbolos(proyecto_id);
CREATE INDEX idx_simbolos_archivo ON indice_simbolos(archivo);
CREATE INDEX idx_simbolos_simbolo ON indice_simbolos(simbolo);
CREATE INDEX idx_simbolos_tipo ON indice_simbolos(tipo_simbolo);
CREATE INDEX idx_simbolos_hash ON indice_simbolos(hash_contenido);
CREATE INDEX idx_simbolos_archivo_simbolo ON indice_simbolos(archivo, simbolo);

-- ============================================================================
-- EMBEDDINGS VECTORIALES (Opcional, reconstruible)
-- ============================================================================

CREATE TABLE embeddings (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    entidad_id BLOB NOT NULL,                     -- UUIDv7 entidad referenciada
    tipo_entidad TEXT NOT NULL,                   -- 'obligacion' | 'control' | 'documento' | 'proyecto' | 'articulo' | 'apartado'
    modelo TEXT NOT NULL,                         -- 'sentence-transformers/all-MiniLM-L6-v2' | 'text-embedding-ada-002' | etc.
    vector BLOB NOT NULL,                         -- BLOB serializado (float32 array, little-endian)
    dimension INTEGER NOT NULL,                   -- Dimensión del vector (384, 768, 1536, etc.)
    modelo_version TEXT,                          -- Versión del modelo
    metadatos_json TEXT,                          -- Metadatos adicionales (JSON)
    fecha_generacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    version_embedding INTEGER DEFAULT 1
);

CREATE INDEX idx_embeddings_entidad ON embeddings(entidad_id, tipo_entidad);
CREATE INDEX idx_embeddings_modelo ON embeddings(modelo);

-- Tabla para índice vectorial ANN (si se usa extensión sqlite-vss o similar)
-- CREATE VIRTUAL TABLE embeddings_ann USING vss0(vector, 384); -- Requiere extensión vss

-- ============================================================================
-- METADATOS DE INDEXACIÓN Y VERSIONADO
-- ============================================================================

CREATE TABLE metadatos_indexacion (
    clave TEXT PRIMARY KEY,
    valor TEXT NOT NULL,
    fecha_actualizacion DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Claves estándar:
-- 'version_esquema' -> '1'
-- 'ultima_indexacion' -> ISO datetime
-- 'modelo_embeddings' -> 'sentence-transformers/all-MiniLM-L6-v2'
-- 'version_catalogo_indexado' -> '1.5.0'
-- 'ultima_sincronizacion_fts' -> ISO datetime
-- 'total_documentos_indexados' -> integer
-- 'total_simbolos_indexados' -> integer
-- 'total_embeddings_generados' -> integer

-- ============================================================================
-- GRÁFOS SEMÁNTICOS ESPECÍFICOS (Vistas materializadas opcionales)
-- ============================================================================

-- Grafo obligación -> control (para navegación)
CREATE VIEW v_grafo_obligacion_control AS
SELECT o.id as origen_id, 'obligacion' as origen_tipo,
       c.id as destino_id, 'control' as destino_tipo,
       'cubre' as tipo_relacion, 1.0 as peso
FROM obligacion o
JOIN obligacion_control oc ON o.id = oc.obligacion_id
JOIN control c ON oc.control_id = c.id
WHERE o.estado = 'vigente';

-- Grafo legislación -> obligación
CREATE VIEW v_grafo_legislacion_obligacion AS
SELECT l.id as origen_id, 'legislacion' as origen_tipo,
       o.id as destino_id, 'obligacion' as destino_tipo,
       'contiene' as tipo_relacion, 1.0 as peso
FROM legislacion l
JOIN obligacion o ON l.id = o.legislacion_id
WHERE l.estado = 'vigente' AND o.estado = 'vigente';

-- Grafo obligación -> obligación (dependencias)
CREATE VIEW v_grafo_obligacion_dependencias AS
SELECT origen_id, destino_id, tipo_relacion, peso
FROM obligacion_relacion
WHERE tipo_relacion IN ('depende_de', 'equivalente_a', 'deriva_de', 'sustituye_a');

-- Grafo obligación -> control (para verificación)
CREATE VIEW v_grafo_verificacion AS
SELECT oc.obligacion_id as origen_id, oc.control_id as destino_id,
       'verifica' as tipo_relacion, 1.0 as peso
FROM obligacion_control oc
JOIN obligacion o ON oc.obligacion_id = o.id
JOIN control c ON oc.control_id = c.id
WHERE o.estado = 'vigente';

-- ============================================================================
-- BÚSQUEDA SEMÁNTICA (Vistas para búsqueda híbrida)
-- ============================================================================

-- Búsqueda híbrida: FTS5 + embeddings (requiere aplicación externa para combinar)
-- Esta vista prepara datos para búsqueda híbrida externa
CREATE VIEW v_busqueda_hibrida AS
SELECT 
    'obligacion' as tipo,
    o.id as entidad_id,
    o.articulo || ' ' || o.titulo || ' ' || o.descripcion as texto_completo,
    o.dominio,
    o.criticidad,
    o.estado
FROM obligacion o
WHERE o.estado = 'vigente'
UNION ALL
SELECT 
    'control' as tipo,
    c.id as entidad_id,
    c.nombre || ' ' || c.descripcion as texto_completo,
    '' as dominio,
    c.criticidad,
    'activo' as estado
FROM control c
WHERE c.estado = 'activo'
UNION ALL
SELECT 
    'documento' as tipo,
    d.id as entidad_id,
    d.titulo || ' ' || d.contenido as texto_completo,
    d.dominio,
    d.criticidad,
    d.estado
FROM documento d
WHERE d.estado = 'publicado';

-- ============================================================================
-- ESTADÍSTICAS DE INDEXACIÓN (Para monitoreo)
-- ============================================================================

CREATE VIEW v_estadisticas_indexacion AS
SELECT 
    'obligaciones' as entidad, COUNT(*) as total,
    SUM(CASE WHEN estado = 'vigente' THEN 1 ELSE 0 END) as vigentes
FROM obligacion
UNION ALL
SELECT 'controles', COUNT(*), SUM(CASE WHEN estado = 'activo' THEN 1 ELSE 0 END) FROM control
UNION ALL
SELECT 'documentos', COUNT(*), SUM(CASE WHEN estado = 'publicado' THEN 1 ELSE 0 END) FROM documento
UNION ALL
SELECT 'proyectos', COUNT(*), SUM(CASE WHEN estado = 'activo' THEN 1 ELSE 0 END) FROM proyecto
UNION ALL
SELECT 'simbolos_indexados', COUNT(*), 0 FROM indice_simbolos
UNION ALL
SELECT 'embeddings_generados', COUNT(*), 0 FROM embeddings
UNION ALL
SELECT 'documentos_fts5', COUNT(*), 0 FROM indice_fts;

-- ============================================================================
-- TRIGGERS PARA MANTENIMIENTO AUTOMÁTICO (Opcional - mejor vía MSDA)
-- ============================================================================

-- Trigger para actualizar FTS5 al insertar obligación (si se usa triggers en BD)
-- Nota: Mejor gestionar desde MSDA/generador para control total
/*
CREATE TRIGGER trg_obligacion_fts_insert
AFTER INSERT ON obligacion
BEGIN
    INSERT INTO indice_fts (contenido, tipo, referencia, dominio, criticidad)
    VALUES (NEW.articulo || ' ' || NEW.titulo || ' ' || NEW.descripcion,
            'obligacion', NEW.id, NEW.dominio, NEW.criticidad);
END;

CREATE TRIGGER trg_obligacion_fts_update
AFTER UPDATE ON obligacion
BEGIN
    UPDATE indice_fts SET contenido = NEW.articulo || ' ' || NEW.titulo || ' ' || NEW.descripcion,
           dominio = NEW.dominio, criticidad = NEW.criticidad
    WHERE referencia = NEW.id AND tipo = 'obligacion';
END;

CREATE TRIGGER trg_obligacion_fts_delete
AFTER DELETE ON obligacion
BEGIN
    DELETE FROM indice_fts WHERE referencia = OLD.id AND tipo = 'obligacion';
END;
*/

-- ============================================================================
-- METADATOS DE RECONSTRUCCIÓN
-- ============================================================================

-- Tabla para registrar cómo y cuándo se reconstruyó la base de conocimiento
CREATE TABLE log_reconstruccion (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    tipo_reconstruccion TEXT NOT NULL,            -- 'completa' | 'incremental' | 'fts_only' | 'embeddings_only' | 'grafo_only'
    entidades_procesadas INTEGER,                 -- Número de entidades procesadas
    duracion_ms INTEGER,                          -- Duración en milisegundos
    version_catalogo TEXT,                        -- Versión catálogo usada
    modelo_embeddings TEXT,                       -- Modelo usado para embeddings
    version_generador TEXT,                       -- Versión del generador
    estado TEXT DEFAULT 'completada',             -- 'en_progreso' | 'completada' | 'fallida' | 'parcial'
    error_mensaje TEXT,
    fecha_inicio DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_fin DATETIME
);

-- ============================================================================
-- FIN 05_conocimiento.sql
-- ============================================================================