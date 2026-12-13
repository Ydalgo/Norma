-- 07_auditoria.sql
-- Base de datos: norma_auditoria.sqlite
-- Versión esquema: 1
-- Descripción: Auditoría inmutable, eventos, hash encadenado, anclajes de integridad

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
-- EVENTOS DE AUDITORÍA (Inmutable, append-only, hash encadenado)
-- ============================================================================

CREATE TABLE evento_auditoria (
    id BLOB PRIMARY KEY,                          -- UUIDv7 binario
    tipo_evento TEXT NOT NULL,                    -- 'creacion' | 'modificacion' | 'eliminacion' | 'evaluacion' | 'aprobacion' | 'excepcion' | 'automatizacion' | 'generacion' | 'importacion' | 'exportacion' | 'acceso' | 'configuracion'
    entidad_tipo TEXT NOT NULL,                   -- 'obligacion' | 'proyecto' | 'control' | 'evaluacion' | 'excepcion' | 'evidencia' | 'plantilla' | 'regla_automatizacion' | 'paquete_actualizacion' | 'verificador' | 'bateria' | 'responsable' | 'configuracion'
    entidad_id BLOB NOT NULL,                     -- UUIDv7 entidad afectada
    version_entidad INTEGER,                      -- Versión entidad tras cambio
    accion TEXT NOT NULL,                         -- 'CREATE' | 'UPDATE' | 'DELETE' | 'EVALUATE' | 'APPROVE' | 'REVOKE' | 'GENERATE' | 'SYNC' | 'ACCESS' | 'CONFIG'
    actor_tipo TEXT NOT NULL,                     -- 'usuario' | 'sistema' | 'automatizacion' | 'paquete_actualizacion' | 'verificador' | 'generador'
    actor_id BLOB,                                -- UUIDv7 actor (usuario, sistema, regla, paquete)
    cambios_json TEXT,                            -- Diff: {campo: {antes, despues}}
    estado_anterior_json TEXT,                    -- Snapshot estado anterior (opcional, para cambios críticos)
    estado_nuevo_json TEXT,                       -- Snapshot estado nuevo (opcional)
    hash_anterior TEXT,                           -- Hash encadenado evento anterior (SHA-256 hex)
    hash_actual TEXT NOT NULL,                    -- SHA-256(this_row || hash_anterior)
    fecha DATETIME DEFAULT CURRENT_TIMESTAMP,     -- UTC
    metadata_json TEXT                            -- Contexto adicional (IP, user-agent, sesión, etc.)
);

CREATE INDEX idx_auditoria_entidad ON evento_auditoria(entidad_tipo, entidad_id);
CREATE INDEX idx_auditoria_fecha ON evento_auditoria(fecha);
CREATE INDEX idx_auditoria_hash ON evento_auditoria(hash_actual);
CREATE INDEX idx_auditoria_actor ON evento_auditoria(actor_tipo, actor_id);
CREATE INDEX idx_auditoria_tipo ON evento_auditoria(tipo_evento);

-- ============================================================================
-- ANCLAJES DE INTEGRIDAD EXTERNOS
-- ============================================================================

CREATE TABLE ancla_integridad (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    fecha DATETIME NOT NULL,                      -- UTC
    hash_ultimo_evento TEXT NOT NULL,             -- Hash del último evento en cadena
    ancla_externa TEXT,                           -- Hash en blockchain, log externo, timestamp authority
    tipo_ancla TEXT,                              -- 'timestamp_rfc3161' | 'blockchain' | 'log_externo' | 'manual' | 'rfc3161'
    verificado BOOLEAN DEFAULT 0,
    fecha_verificacion DATETIME,
    verificador_id BLOB,                          -- UUIDv7 verificador
    observaciones TEXT
);

CREATE INDEX idx_ancla_fecha ON ancla_integridad(fecha);
CREATE INDEX idx_ancla_hash ON ancla_integridad(hash_ultimo_evento);

-- ============================================================================
-- EVENTOS DE ALTA SIGNIFICANCIA (Para alertas y dashboards)
-- ============================================================================

CREATE TABLE evento_significativo (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    evento_auditoria_id BLOB NOT NULL REFERENCES evento_auditoria(id),
    tipo_significancia TEXT NOT NULL,             -- 'cambio_critico' | 'excepcion_aprobada' | 'evaluacion_fallida' | 'paquete_aplicado' | 'config_cambiada' | 'clave_rotada' | 'umbral_superado'
    severidad TEXT NOT NULL,                      -- 'info' | 'advertencia' | 'critica'
    descripcion TEXT,
    metadata_json TEXT,                           -- Contexto adicional
    notificado BOOLEAN DEFAULT 0,                 -- Si se notificó a responsables
    fecha DATETIME DEFAULT CURRENT_TIMESTAMP,
    notificado_en DATETIME,
    notificado_a_json TEXT,                       -- JSON array IDs responsables notificados
    
    FOREIGN KEY (evento_auditoria_id) REFERENCES evento_auditoria(id)
);

CREATE INDEX idx_significativo_fecha ON evento_significativo(fecha);
CREATE INDEX idx_significativo_severidad ON evento_significativo(severidad);
CREATE INDEX idx_significativo_tipo ON evento_significativo(tipo_significancia);

-- ============================================================================
-- SESIONES DE AUDITORÍA (Para trazabilidad de sesiones de usuario/sistema)
-- ============================================================================

CREATE TABLE sesion_auditoria (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    actor_tipo TEXT NOT NULL,                     -- 'usuario' | 'sistema' | 'automatizacion' | 'paquete_actualizacion'
    actor_id BLOB,                                -- UUIDv7 actor
    ip_origen TEXT,                               -- IP origen (si aplica)
    user_agent TEXT,                              -- User agent (si aplica)
    sesion_id TEXT,                               -- ID sesión externa (JWT, token, etc.)
    fecha_inicio DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_fin DATETIME,
    eventos_count INTEGER DEFAULT 0,
    estado TEXT DEFAULT 'activa',                 -- 'activa' | 'cerrada' | 'expirada' | 'revocada'
    metadata_json TEXT                            -- Contexto adicional
);

CREATE INDEX idx_sesion_actor ON sesion_auditoria(actor_tipo, actor_id);
CREATE INDEX idx_sesion_fecha ON sesion_auditoria(fecha_inicio);

-- ============================================================================
-- ANCLAJES DE INTEGRIDAD PERIÓDICOS (Para verificación externa)
-- ============================================================================

CREATE TABLE ancla_integridad_periodica (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    fecha DATETIME NOT NULL,                      -- UTC
    hash_ultimo_evento TEXT NOT NULL,             -- Hash último evento en cadena
    tipo_ancla TEXT,                              -- 'timestamp_rfc3161' | 'blockchain' | 'log_externo' | 'manual' | 'rfc3161' | 'github_actions'
    ancla_externa TEXT,                           -- Hash en blockchain, timestamp authority, log externo
    verificado BOOLEAN DEFAULT 0,
    fecha_verificacion DATETIME,
    verificador_id BLOB,                          -- UUIDv7 verificador
    metadata_json TEXT                            -- Detalles del anclaje
);

CREATE INDEX idx_ancla_periodica_fecha ON ancla_integridad_periodica(fecha);

-- ============================================================================
-- TRIGGERS PARA HASH ENCADENADO (Crítico para inmutabilidad)
-- ============================================================================

-- Trigger para calcular hash_actual = SHA256(row_data || hash_anterior)
-- Nota: En SQLite, mejor calcular en aplicación (MSDA) para control total.
-- Este trigger es referencia de la lógica esperada:
/*
CREATE TRIGGER trg_hash_encadenado
BEFORE INSERT ON evento_auditoria
BEGIN
    SELECT CASE
        WHEN NEW.hash_actual IS NULL OR NEW.hash_actual != 
            lower(hex(sha256(
                NEW.tipo_evento || '|' || NEW.entidad_tipo || '|' || 
                hex(NEW.entidad_id) || '|' || NEW.version_entidad || '|' ||
                NEW.accion || '|' || NEW.actor_tipo || '|' || 
                COALESCE(hex(NEW.actor_id), '') || '|' ||
                COALESCE(NEW.cambios_json, '') || '|' || 
                COALESCE(NEW.metadata_json, '') || '|' ||
                COALESCE(NEW.hash_anterior, '') || '|' ||
                NEW.fecha
            ))
        THEN RAISE(ABORT, 'Hash encadenado inválido: el hash_actual no coincide con el cálculo esperado')
    END;
END;
*/

-- Nota: La validación del hash encadenado se realiza en la aplicación (MSDA)
-- al insertar, no en trigger, para tener control total y poder usar librerías criptográficas robustas.

-- ============================================================================
-- VISTAS DE AUDITORÍA
-- ============================================================================

-- Últimos eventos por entidad
CREATE VIEW v_ultimos_eventos_entidad AS
SELECT entidad_tipo, entidad_id, tipo_evento, accion, fecha,
       actor_tipo, actor_id, hash_actual
FROM evento_auditoria
ORDER BY fecha DESC
LIMIT 100;

-- Eventos por actor
CREATE VIEW v_eventos_por_actor AS
SELECT actor_tipo, actor_id, COUNT(*) as total_eventos,
       MIN(fecha) as primera_actividad, MAX(fecha) as ultima_actividad
FROM evento_auditoria
GROUP BY actor_tipo, actor_id
ORDER BY total_eventos DESC;

-- Eventos críticos (C0-C1)
CREATE VIEW v_eventos_criticos AS
SELECT ea.*, ea.hash_actual
FROM evento_auditoria ea
JOIN obligacion o ON ea.entidad_id = o.id AND ea.entidad_tipo = 'obligacion'
WHERE o.criticidad IN ('C0', 'C1')
ORDER BY ea.fecha DESC;

-- Eventos de alta significancia
CREATE VIEW v_eventos_significativos AS
SELECT es.*, ea.entidad_tipo, ea.entidad_id, ea.fecha as fecha_evento
FROM evento_significativo es
JOIN evento_auditoria ea ON es.evento_auditoria_id = ea.id
ORDER BY es.fecha DESC;

-- Eventos por tipo
CREATE VIEW v_eventos_por_tipo AS
SELECT tipo_evento, COUNT(*) as total,
       SUM(CASE WHEN accion = 'CREATE' THEN 1 ELSE 0 END) as creaciones,
       SUM(CASE WHEN accion = 'UPDATE' THEN 1 ELSE 0 END) as actualizaciones,
       SUM(CASE WHEN accion = 'DELETE' THEN 1 ELSE 0 END) as eliminaciones
FROM evento_auditoria
GROUP BY tipo_evento
ORDER BY total DESC;

-- Actividad por día
CREATE VIEW v_actividad_diaria AS
SELECT date(fecha) as dia, COUNT(*) as total_eventos,
       COUNT(DISTINCT actor_id) as actores_unicos,
       COUNT(DISTINCT entidad_id) as entidades_afectadas
FROM evento_auditoria
WHERE fecha >= date('now', '-30 day')
GROUP BY date(fecha)
ORDER BY dia DESC;

-- ============================================================================
-- VERIFICACIÓN DE INTEGRIDAD DE LA CADENA
-- ============================================================================

-- Función para verificar integridad de la cadena (ejecutar en aplicación)
-- Verificar que hash_actual[i] == SHA256(row_i || hash_anterior[i-1])
-- y que hash_anterior[i] == hash_actual[i-1]

CREATE VIEW v_verificacion_cadena AS
SELECT 
    id,
    fecha,
    hash_anterior,
    hash_actual,
    CASE 
        WHEN hash_anterior IS NULL AND rowid = 1 THEN 'GENESIS_OK'
        WHEN hash_anterior IS NULL THEN 'GENESIS_MISSING'
        WHEN hash_anterior = LAG(hash_actual) OVER (ORDER BY rowid) THEN 'LINK_OK'
        ELSE 'LINK_BROKEN'
    END as estado_enlace
FROM evento_auditoria
ORDER BY rowid;

-- Función auxiliar para verificar cadena completa (ejecutar en aplicación)
/*
def verificar_cadena_auditoria(conexion):
    cursor = conexion.cursor()
    cursor.execute("SELECT id, hash_anterior, hash_actual FROM evento_auditoria ORDER BY rowid")
    eventos = cursor.fetchall()
    
    hash_anterior_esperado = None
    for i, (eid, hash_ant, hash_act) in enumerate(eventos):
        if i == 0:
            if hash_ant is not None:
                return False, f"Evento genesis {eid} tiene hash_anterior no nulo"
        else:
            if hash_ant != hash_anterior_esperado:
                return False, f"Roto en evento {eid}: hash_anterior={hash_ant} != esperado={hash_anterior_esperado}"
        
        # Verificar hash_actual = SHA256(datos || hash_anterior)
        # Requiere reconstruir datos del evento
        hash_anterior_esperado = hash_act
    
    return True, "Cadena íntegra"
*/

-- ============================================================================
-- TRIGGERS DE PROTECCIÓN (Append-only enforcement)
-- ============================================================================

-- Prevenir UPDATE en evento_auditoria
CREATE TRIGGER trg_auditoria_no_update
BEFORE UPDATE ON evento_auditoria
BEGIN
    SELECT RAISE(ABORT, 'Tabla auditoria es append-only: no se permiten UPDATE');
END;

-- Prevenir DELETE en evento_auditoria
CREATE TRIGGER trg_auditoria_no_delete
BEFORE DELETE ON evento_auditoria
BEGIN
    SELECT RAISE(ABORT, 'Tabla auditoria es append-only: no se permiten DELETE');
END;

-- Prevenir UPDATE en ancla_integridad
CREATE TRIGGER trg_ancla_no_update
BEFORE UPDATE ON ancla_integridad
BEGIN
    SELECT RAISE(ABORT, 'Anclajes de integridad son inmutables');
END;

CREATE TRIGGER trg_ancla_no_delete
BEFORE DELETE ON ancla_integridad
BEGIN
    SELECT RAISE(ABORT, 'Anclajes de integridad no se pueden eliminar');
END;

-- ============================================================================
-- FUNCIÓN AUXILIAR PARA CALCULAR HASH ENCADENADO (Para uso en aplicación)
-- ============================================================================

-- Función SQL para calcular hash encadenado (requiere extensión o UDF)
-- En aplicación (Python):
/*
import hashlib
import json
from datetime import datetime

def calcular_hash_encadenado(evento: dict, hash_anterior: str = None) -> str:
    """Calcula hash encadenado determinista para evento de auditoría."""
    # Construir datos canónicos
    datos = {
        'tipo_evento': evento['tipo_evento'],
        'entidad_tipo': evento['entidad_tipo'],
        'entidad_id': str(evento['entidad_id']),
        'version_entidad': evento['version_entidad'],
        'accion': evento['accion'],
        'actor_tipo': evento['actor_tipo'],
        'actor_id': str(evento['actor_id']) if evento['actor_id'] else None,
        'cambios': evento['cambios_json'],
        'metadata': evento['metadata_json'],
        'hash_anterior': hash_anterior,
        'fecha': evento['fecha'].isoformat() if isinstance(evento['fecha'], datetime) else evento['fecha']
    }
    
    # Serialización determinista
    canonical = json.dumps(datos, sort_keys=True, separators=(',', ':'), ensure_ascii=False)
    return hashlib.sha256(canonical.encode('utf-8')).hexdigest()
*/

-- ============================================================================
-- FIN 07_auditoria.sql
-- ============================================================================