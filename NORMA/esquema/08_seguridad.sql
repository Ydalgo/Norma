-- 08_seguridad.sql
-- Base de datos: norma_seguridad.sqlite
-- Versión esquema: 1
-- Descripción: Políticas, roles, permisos, claves referenciadas y configuración global de seguridad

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
-- POLÍTICAS DE AUTORIZACIÓN
-- ============================================================================

CREATE TABLE politica_autorizacion (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    nombre TEXT NOT NULL UNIQUE,                  -- 'politica_default', 'politica_ens_alto', 'politica_pci_dss'
    descripcion TEXT,
    reglas_json TEXT NOT NULL,                    -- Reglas RBAC/ABAC en JSON
    version INTEGER DEFAULT 1,
    estado TEXT DEFAULT 'activa',                 -- 'activa' | 'inactiva' | 'borrador' | 'obsoleta'
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TRIGGER trg_politica_modificacion
AFTER UPDATE ON politica_autorizacion
BEGIN
    UPDATE politica_autorizacion SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- ============================================================================
-- ROLES
-- ============================================================================

CREATE TABLE rol (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    nombre TEXT NOT NULL UNIQUE,                  -- 'admin' | 'auditor' | 'desarrollador' | 'aprobador' | 'visualizador' | 'gestor_riesgos' | 'dpo' | 'ciso' | 'gestor_proyecto'
    descripcion TEXT,
    capacidades_json TEXT NOT NULL,               -- JSON array capacidades
    politica_id BLOB REFERENCES politica_autorizacion(id),
    jerarquia INTEGER DEFAULT 0,                  -- Para herencia de roles (0 = base, >0 hereda de menor)
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    activo BOOLEAN DEFAULT 1
);

CREATE TRIGGER trg_rol_modificacion
AFTER UPDATE ON rol
BEGIN
    UPDATE rol SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- ============================================================================
-- PERMISOS
-- ============================================================================

CREATE TABLE permiso (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    recurso TEXT NOT NULL,                        -- 'proyecto' | 'catalogo' | 'evidencia' | 'auditoria' | 'configuracion' | 'verificacion' | 'generacion' | 'automatizacion' | 'seguridad'
    accion TEXT NOT NULL,                         -- 'crear' | 'leer' | 'actualizar' | 'eliminar' | 'aprobar' | 'ejecutar' | 'auditar' | 'firmar' | 'ver' | 'gestionar'
    condiciones_json TEXT,                        -- Condiciones ABAC (JSONLogic)
    rol_id BLOB REFERENCES rol(id) ON DELETE CASCADE,
    proyecto_id BLOB,                             -- NULL = global, UUIDv7 = específico proyecto
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (rol_id) REFERENCES rol(id) ON DELETE CASCADE
);

CREATE INDEX idx_permiso_recurso_accion ON permiso(recurso, accion);
CREATE INDEX idx_permiso_rol ON permiso(rol_id);
CREATE INDEX idx_permiso_proyecto ON permiso(proyecto_id);

-- ============================================================================
-- REFERENCIAS A CLAVES (Nunca claves privadas - solo referencias a almacén seguro)
-- ============================================================================

CREATE TABLE referencia_clave (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    nombre TEXT NOT NULL,
    tipo TEXT NOT NULL,                           -- 'ed25519_pub' | 'p256_pub' | 'rsa_pub' | 'simetrica_ref' | 'certificado_x509' | 'ssh_pub'
    proposito TEXT,                               -- 'firma_paquetes' | 'firma_auditoria' | 'cifrado_evidencias' | 'autenticacion_mcp' | 'firma_paquetes_normativos' | 'timestamp_authority'
    almacenamiento TEXT,                          -- 'os_keyring' | 'hsm' | 'archivo_cifrado' | 'vault_externo' | 'tpm' | 'yubikey'
    referencia_externa TEXT,                      -- Identificador en almacén externo (key ID, label, path, etc.)
    algoritmo TEXT,                               -- 'Ed25519' | 'ES256' | 'RSA-OAEP' | 'AES-256-GCM' | 'ChaCha20-Poly1305'
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_rotacion DATE,                          -- Próxima rotación programada
    estado TEXT DEFAULT 'activa',                 -- 'activa' | 'rotada' | 'revocada' | 'expirada' | 'comprometida'
    fecha_revocacion DATETIME,
    motivo_revocacion TEXT,
    metadata_json TEXT                            -- Metadatos adicionales (issuer, subject, SANs, etc.)
);

CREATE INDEX idx_refclave_tipo ON referencia_clave(tipo);
CREATE INDEX idx_refclave_proposito ON referencia_clave(proposito);
CREATE INDEX idx_refclave_estado ON referencia_clave(estado);
CREATE INDEX idx_refclave_rotacion ON referencia_clave(fecha_rotacion);

-- ============================================================================
-- CONFIGURACIÓN DE MÓDULOS AUTORIZADOS
-- ============================================================================

CREATE TABLE configuracion_modulo (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    modulo TEXT NOT NULL UNIQUE,                  -- 'norma.analyzers.security' | 'norma.generadores.documento' | 'norma.mcp.server' | 'norma.mcp.tools'
    version_minima TEXT,                          -- Versión mínima compatible
    version_maxima TEXT,                          -- Versión máxima (exclusiva)
    capacidades_requeridas_json TEXT,             -- Capacidades que necesita el módulo
    estado TEXT DEFAULT 'autorizado',             -- 'autorizado' | 'suspendido' | 'revocado' | 'cuarentena'
    fecha_autorizacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_revision DATE,                          -- Próxima revisión obligatoria
    autorizador_id BLOB,                          -- UUIDv7 quien autorizó
    observaciones TEXT
);

CREATE INDEX idx_config_modulo_estado ON configuracion_modulo(estado);

-- ============================================================================
-- POLÍTICAS DE SEGURIDAD POR PROYECTO
-- ============================================================================

CREATE TABLE politica_proyecto (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    proyecto_id BLOB NOT NULL UNIQUE REFERENCES proyecto(id) ON DELETE CASCADE,
    politica_id BLOB REFERENCES politica_autorizacion(id), -- Política base aplicada
    sobrescrituras_json TEXT,                     -- Sobrescrituras específicas del proyecto
    nivel_ens TEXT,                               -- 'basica' | 'media' | 'alta' | 'no_aplicable'
    requisitos_adicionales_json TEXT,             -- Requisitos adicionales específicos del proyecto
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (proyecto_id) REFERENCES proyecto(id) ON DELETE CASCADE
);

CREATE TRIGGER trg_politica_proyecto_modificacion
AFTER UPDATE ON politica_proyecto
BEGIN
    UPDATE politica_proyecto SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- ============================================================================
-- EXCEPCIONES DE SEGURIDAD (Ya definidas en norma_proyectos.sqlite, replicadas aquí para auditoría)
-- ============================================================================

CREATE TABLE excepcion_seguridad_auditoria (
    id BLOB PRIMARY KEY,                          -- UUIDv7 (mismo ID que en norma_proyectos.sqlite)
    proyecto_id BLOB NOT NULL,
    obligacion_id BLOB,
    control_id BLOB,
    justificacion TEXT,
    riesgo_residual_json TEXT,
    controles_compensatorios_json TEXT,
    responsable_id BLOB,
    aprobador_id BLOB,
    fecha_inicio DATE,
    fecha_fin DATE,
    estado TEXT,
    fecha_aprobacion DATETIME,
    evidencia_json TEXT,
    condiciones_json TEXT,
    fecha_creacion DATETIME,
    fecha_modificacion DATETIME,
    sincronizado BOOLEAN DEFAULT 1,               -- Si está sincronizado con proyecto
    ultima_sincronizacion DATETIME,
    
    -- Solo auditoría, no FK para permitir histórico aunque se borre en proyecto
    origen TEXT DEFAULT 'proyecto'                -- 'proyecto' | 'manual' | 'migracion'
);

-- ============================================================================
-- CLAVES CRIPTOGRÁFICAS DE NORMA (Propias del sistema)
-- ============================================================================

CREATE TABLE clave_norma (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    nombre TEXT NOT NULL UNIQUE,                  -- 'firma_paquetes_v1', 'firma_auditoria_v1', 'cifrado_evidencias_v1', 'timestamp_v1'
    tipo TEXT NOT NULL,                           -- 'ed25519' | 'p256' | 'rsa' | 'aes_gcm' | 'chacha20_poly1305' | 'hmac_sha256'
    proposito TEXT NOT NULL,                      -- 'firma_paquetes' | 'firma_auditoria' | 'cifrado_evidencias' | 'timestamp' | 'autenticacion_mcp'
    algoritmo TEXT NOT NULL,                      -- 'Ed25519' | 'ES256' | 'RSA-OAEP-2048' | 'AES-256-GCM' | 'ChaCha20-Poly1305' | 'HMAC-SHA256'
    proposito_detalle TEXT,                       -- Detalle adicional
    almacenamiento TEXT,                          -- 'os_keyring' | 'hsm' | 'archivo_cifrado' | 'vault_externo' | 'tpm' | 'yubikey' | 'sqlite_cifrado'
    referencia_externa TEXT,                      -- Identificador en almacén externo
    version INTEGER DEFAULT 1,
    estado TEXT DEFAULT 'activa',                 -- 'activa' | 'rotada' | 'revocada' | 'expirada' | 'comprometida' | 'en_rotacion'
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_activacion DATETIME,                    -- Cuándo entró en vigor
    fecha_rotacion DATE,                          -- Próxima rotación programada
    fecha_revocacion DATETIME,
    fecha_expiracion DATE,
    clave_publica_ref TEXT,                       -- Referencia a clave pública en referencia_clave (si aplica)
    rotacion_automatica BOOLEAN DEFAULT 0,        -- Si rotación automática habilitada
    periodo_rotacion_dias INTEGER,                -- Días entre rotaciones (si automática)
    backup_habilitado BOOLEAN DEFAULT 1,          -- Si se hace backup de clave
    ubicacion_backup TEXT,                        -- Dónde se guarda backup
    observaciones TEXT,
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_clave_norma_tipo ON clave_norma(tipo);
CREATE INDEX idx_clave_norma_estado ON clave_norma(estado);
CREATE INDEX idx_clave_norma_rotacion ON clave_norma(fecha_rotacion);

-- ============================================================================
-- ROTACIÓN DE CLAVES (Historial y planificación)
-- ============================================================================

CREATE TABLE rotacion_clave (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    clave_norma_id BLOB NOT NULL REFERENCES clave_norma(id) ON DELETE CASCADE,
    tipo_evento TEXT NOT NULL,                    -- 'rotacion_programada' | 'rotacion_emergencia' | 'rotacion_compromiso' | 'revocacion' | 'creacion' | 'activacion' | 'desactivacion'
    version_anterior INTEGER,                     -- Versión clave anterior
    version_nueva INTEGER,                        -- Versión clave nueva
    clave_anterior_ref TEXT,                      -- Ref clave anterior (si aplica)
    clave_nueva_ref TEXT,                         -- Ref clave nueva (si aplica)
    motivo TEXT,                                  -- Motivo de la rotación
    solicitado_por BLOB,                          -- UUIDv7 solicitante
    aprobado_por BLOB,                            -- UUIDv7 aprobador
    fecha_programada DATETIME,                    -- Cuándo se programó
    fecha_ejecucion DATETIME,                     -- Cuándo se ejecutó
    estado TEXT DEFAULT 'programada',             -- 'programada' | 'en_progreso' | 'completada' | 'fallida' | 'cancelada' | 'requiere_aprobacion'
    error_mensaje TEXT,
    evidencia_json TEXT,                          -- Evidencias de la rotación (hashes, logs, etc.)
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_rotacion_clave ON rotacion_clave(clave_norma_id);
CREATE INDEX idx_rotacion_estado ON rotacion_clave(estado);
CREATE INDEX idx_rotacion_fecha ON rotacion_clave(fecha_programada);

-- ============================================================================
-- CERTIFICADOS X.509 (Para TLS, firma, timestamp authority)
-- ============================================================================

CREATE TABLE certificado_x509 (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    nombre TEXT NOT NULL,
    proposito TEXT NOT NULL,                      -- 'tls_server' | 'tls_client' | 'firma_codigo' | 'firma_documento' | 'timestamp_authority' | 'ca_raiz' | 'ca_intermedia'
    sujeto_dn TEXT NOT NULL,                      -- Distinguished Name
    emisor_dn TEXT,                               -- Issuer DN
    numero_serie TEXT,                            -- Número de serie hex
    algoritmo_firma TEXT,                         -- 'sha256WithRSAEncryption' | 'ecdsa-with-SHA256' | 'ed25519'
    clave_publica_algoritmo TEXT,                 -- 'rsa' | 'ec' | 'ed25519'
    clave_publica_tamano INTEGER,                 -- 2048, 3072, 4096, 256, 384
    fecha_inicio DATETIME NOT NULL,               -- Not before
    fecha_fin DATETIME NOT NULL,                  -- Not after
    clave_publica_pem TEXT,                       -- Clave pública en PEM
    clave_privada_ref TEXT,                       -- Referencia a clave privada en almacén seguro
    cadena_certificados_json TEXT,                -- JSON array cadena completa (PEM)
    huella_sha256 TEXT,                           -- SHA-256 fingerprint (hex)
    huella_sha1 TEXT,                             -- SHA-1 fingerprint (hex, legacy)
    estado TEXT DEFAULT 'vigente',                -- 'vigente' | 'expirado' | 'revocado' | 'pendiente' | 'suspendido'
    motivo_revocacion TEXT,
    fecha_revocacion DATETIME,
    revocado_por BLOB,                            -- UUIDv7 quien revocó
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_cert_estado ON certificado_x509(estado);
CREATE INDEX idx_cert_fecha_fin ON certificado_x509(fecha_fin);
CREATE INDEX idx_cert_proposito ON certificado_x509(proposito);

-- ============================================================================
-- POLÍTICAS CRIPTOGRÁFICAS (Perfiles de cifrado/firma permitidos)
-- ============================================================================

CREATE TABLE politica_criptografica (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    nombre TEXT NOT NULL UNIQUE,                  -- 'politica_default', 'politica_pci_dss', 'politica_ens_alto', 'politica_gdpr'
    descripcion TEXT,
    version INTEGER DEFAULT 1,
    estado TEXT DEFAULT 'activa',                 -- 'activa' | 'inactiva' | 'borrador' | 'obsoleta'
    algoritmos_permitidos_json TEXT NOT NULL,     -- JSON: {firma: [...], cifrado: [...], hash: [...], kdf: [...], mac: [...]}
    algoritmos_prohibidos_json TEXT,              -- JSON array algoritmos prohibidos
    tamaños_clave_minimos_json TEXT,              -- JSON: {rsa: 3072, ec: 256, simetrica: 256}
    protocolos_permitidos_json TEXT,              -- TLS versions, cipher suites
    protocolos_prohibidos_json TEXT,              -- SSLv3, TLS 1.0, TLS 1.1, etc.
    requisitos_pki_json TEXT,                     -- Requisitos CA, validación cadena, OCSP, CRL
    requisitos_hsm TEXT,                          -- Requisitos HSM/TPM
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    autor_id BLOB                                 -- UUIDv7 creador
);

-- ============================================================================
-- REGISTRO DE OPERACIONES CRIPTOGRÁFICAS (Auditoría de uso de claves)
-- ============================================================================

CREATE TABLE operacion_criptografica (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    clave_norma_id BLOB REFERENCES clave_norma(id),
    tipo_operacion TEXT NOT NULL,                 -- 'firma' | 'verificacion' | 'cifrado' | 'descifrado' | 'hash' | 'derivacion' | 'generacion_clave' | 'rotacion' | 'backup' | 'restauracion'
    algoritmo TEXT,                               -- Algoritmo usado
    tamano_entrada_bytes INTEGER,                 -- Tamaño datos procesados
    exito BOOLEAN NOT NULL,
    duracion_ms INTEGER,
    actor_tipo TEXT,                              -- 'usuario' | 'sistema' | 'automatizacion' | 'paquete_actualizacion'
    actor_id BLOB,                                -- UUIDv7 actor
    proyecto_id BLOB,                             -- Proyecto contexto (si aplica)
    error_mensaje TEXT,                           -- Si fallo
    metadatos_json TEXT,                          -- Contexto adicional (nonce, IV, tag, etc. - sin secretos)
    fecha DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_opcripto_clave ON operacion_criptografica(clave_norma_id);
CREATE INDEX idx_opcripto_fecha ON operacion_criptografica(fecha);
CREATE INDEX idx_opcripto_tipo ON operacion_criptografica(tipo_operacion);
CREATE INDEX idx_opcripto_exito ON operacion_criptografica(exito);

-- ============================================================================
-- POLÍTICAS DE RETENCIÓN Y DISPOSICIÓN DE CLAVES
-- ============================================================================

CREATE TABLE politica_retencion_clave (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    nombre TEXT NOT NULL UNIQUE,
    descripcion TEXT,
    tipo_clave TEXT,                              -- 'firma' | 'cifrado' | 'hmac' | '*' (todas)
    duracion_maxima_dias INTEGER,                 -- Vida máxima de una versión de clave
    rotacion_obligatoria BOOLEAN DEFAULT 1,       -- Si rotación es obligatoria
    periodo_rotacion_dias INTEGER,                -- Días entre rotaciones
    notificar_antes_dias INTEGER DEFAULT 30,      -- Aviso antes de rotación
    accion_vencimiento TEXT DEFAULT 'rotar',      -- 'rotar' | 'revocar' | 'archivar' | 'alertar'
    archivar_despues_dias INTEGER,                -- Días tras revocación para archivar
    eliminacion_segura BOOLEAN DEFAULT 1,         -- Sobrescritura segura al eliminar
    aplicable_a_tipos_json TEXT,                  -- JSON array tipos clave aplicables
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- ESCANEO DE VULNERABILIDADES (Registro de escaneos)
-- ============================================================================

CREATE TABLE escaneo_vulnerabilidades (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    proyecto_id BLOB,                             -- NULL = escaneo global/sistema
    tipo_escaneo TEXT,                            -- 'dependencias' | 'codigo_estatico' | 'contenedores' | 'infraestructura' | 'completo'
    herramienta TEXT,                             -- 'trivy' | 'grype' | 'snyk' | 'owasp_dependency_check' | 'sonarqube' | 'semgrep' | 'bandit'
    version_herramienta TEXT,
    configuracion_json TEXT,                      -- Config usada
    estado TEXT,                                  -- 'pendiente' | 'en_proceso' | 'completado' | 'fallido' | 'cancelado'
    hallazgos_json TEXT,                          -- JSON array hallazgos (CVE, severidad, componente, fix)
    resumen_json TEXT,                            -- {criticos, altos, medios, bajos, informativos}
    duracion_ms INTEGER,
    iniciado_por BLOB,                            -- UUIDv7
    fecha_inicio DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_fin DATETIME,
    reporte_json TEXT,                            -- Reporte completo (JSON o ruta)
    evidencia_id BLOB,                            -- Ref evidencia generada
    observaciones TEXT
);

CREATE INDEX idx_escaneo_proyecto ON escaneo_vulnerabilidades(proyecto_id);
CREATE INDEX idx_escaneo_fecha ON escaneo_vulnerabilidades(fecha_inicio);
CREATE INDEX idx_escaneo_estado ON escaneo_vulnerabilidades(estado);

-- ============================================================================
-- INCIDENTES DE SEGURIDAD
-- ============================================================================

CREATE TABLE incidente_seguridad (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    proyecto_id BLOB,                             -- NULL = incidente a nivel sistema/NORMA
    titulo TEXT NOT NULL,
    descripcion TEXT,
    severidad TEXT NOT NULL,                      -- 'critica' | 'alta' | 'media' | 'baja' | 'informativa'
    estado TEXT DEFAULT 'abierto',                -- 'abierto' | 'en_investigacion' | 'contenido' | 'resuelto' | 'cerrado' | 'falso_positivo'
    categoria TEXT,                               -- 'fuga_datos' | 'acceso_no_autorizado' | 'malware' | 'phishing' | 'vulnerabilidad' | 'configuracion_insegura' | 'falla_criptografica' | 'abuso_ia' | 'otro'
    vector_ataque TEXT,                           -- 'phishing' | 'explotacion_vulnerabilidad' | 'credenciales_comprometidas' | 'inyeccion' | 'fuerza_bruta' | 'ingenieria_social' | 'cadena_suministro' | 'interno' | 'desconocido'
    activos_afectados_json TEXT,                  -- JSON array activos/sistemas afectados
    datos_comprometidos_json TEXT,                -- Qué datos se vieron comprometidos
    causa_raiz TEXT,
    accion_inmediata TEXT,
    plan_remediacion_json TEXT,                   -- Plan de remediación estructurado
    lecciones_aprendidas TEXT,
    reporter_id BLOB,                             -- Quién reportó
    asignado_a BLOB,                              -- Responsable actual
    fecha_deteccion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_contencion DATETIME,
    fecha_resolucion DATETIME,
    fecha_cierre DATETIME,
    evidencia_ids_json TEXT,                      -- JSON array IDs evidencias relacionadas
    observaciones TEXT,
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_incidente_proyecto ON incidente_seguridad(proyecto_id);
CREATE INDEX idx_incidente_estado ON incidente_seguridad(estado);
CREATE INDEX idx_incidente_severidad ON incidente_seguridad(severidad);
CREATE INDEX idx_incidente_fecha ON incidente_seguridad(fecha_deteccion);

-- ============================================================================
-- TRIGGERS
-- ============================================================================

CREATE TRIGGER trg_clave_norma_modificacion
AFTER UPDATE ON clave_norma
BEGIN
    UPDATE clave_norma SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

CREATE TRIGGER trg_politica_proyecto_modificacion
AFTER UPDATE ON politica_proyecto
BEGIN
    UPDATE politica_proyecto SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- ============================================================================
-- VISTAS ÚTILES
-- ============================================================================

-- Claves próximas a rotar (30 días)
CREATE VIEW v_claves_proximas_rotar AS
SELECT cn.id, cn.nombre, cn.tipo, cn.proposito, cn.fecha_rotacion,
       julianday(cn.fecha_rotacion) - julianday('now') as dias_restantes,
       cn.rotacion_automatica
FROM clave_norma cn
WHERE cn.estado = 'activa'
  AND cn.fecha_rotacion IS NOT NULL
  AND cn.fecha_rotacion <= date('now', '+30 day')
  AND cn.fecha_rotacion >= date('now')
ORDER BY cn.fecha_rotacion;

-- Claves expiradas
CREATE VIEW v_claves_expiradas AS
SELECT cn.id, cn.nombre, cn.tipo, cn.proposito, cn.fecha_expiracion,
       julianday('now') - julianday(cn.fecha_expiracion) as dias_expirada
FROM clave_norma cn
WHERE cn.estado = 'activa'
  AND cn.fecha_expiracion IS NOT NULL
  AND cn.fecha_expiracion < date('now')
ORDER BY cn.fecha_expiracion;

-- Claves revocadas sin rotar
CREATE VIEW v_claves_revocadas_sin_rotar AS
SELECT cn.id, cn.nombre, cn.tipo, cn.fecha_revocacion, cn.motivo_revocacion
FROM clave_norma cn
WHERE cn.estado = 'revocada'
  AND NOT EXISTS (
    SELECT 1 FROM rotacion_clave rc 
    WHERE rc.clave_norma_id = cn.id 
    AND rc.tipo_evento IN ('rotacion_programada', 'rotacion_emergencia')
    AND rc.fecha_ejecucion > cn.fecha_revocacion
  );

-- Claves por tipo
CREATE VIEW v_claves_por_tipo AS
SELECT tipo, COUNT(*) as total,
       SUM(CASE WHEN estado = 'activa' THEN 1 ELSE 0 END) as activas,
       SUM(CASE WHEN estado = 'rotada' THEN 1 ELSE 0 END) as rotadas,
       SUM(CASE WHEN estado = 'revocada' THEN 1 ELSE 0 END) as revocadas,
       SUM(CASE WHEN estado = 'expirada' THEN 1 ELSE 0 END) as expiradas
FROM clave_norma
GROUP BY tipo;

-- Certificados próximos a expirar (30 días)
CREATE VIEW v_certificados_proximos_expirar AS
SELECT c.id, c.nombre, c.proposito, c.fecha_fin,
       julianday(c.fecha_fin) - julianday('now') as dias_restantes
FROM certificado_x509 c
WHERE c.estado = 'vigente'
  AND c.fecha_fin <= date('now', '+30 day')
  AND c.fecha_fin >= date('now')
ORDER BY c.fecha_fin;

-- Certificados expirados
CREATE VIEW v_certificados_expirados AS
SELECT c.id, c.nombre, c.proposito, c.fecha_fin,
       julianday('now') - julianday(c.fecha_fin) as dias_expirado
FROM certificado_x509 c
WHERE c.estado = 'vigente'
  AND c.fecha_fin < date('now')
ORDER BY c.fecha_fin;

-- Operaciones criptográficas recientes (últimas 24h)
CREATE VIEW v_operaciones_cripto_recientes AS
SELECT oc.*, cn.nombre as clave_nombre, cn.tipo as clave_tipo
FROM operacion_criptografica oc
JOIN clave_norma cn ON oc.clave_norma_id = cn.id
WHERE oc.fecha >= datetime('now', '-1 day')
ORDER BY oc.fecha DESC;

-- Fallos de operaciones criptográficas (últimas 24h)
CREATE VIEW v_fallos_cripto_recientes AS
SELECT oc.*, cn.nombre as clave_nombre
FROM operacion_criptografica oc
JOIN clave_norma cn ON oc.clave_norma_id = cn.id
WHERE oc.exito = 0
  AND oc.fecha >= datetime('now', '-1 day')
ORDER BY oc.fecha DESC;

-- ============================================================================
-- TRIGGERS
-- ============================================================================

CREATE TRIGGER trg_clave_norma_modificacion
AFTER UPDATE ON clave_norma
BEGIN
    UPDATE clave_norma SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

CREATE TRIGGER trg_politica_criptografica_modificacion
AFTER UPDATE ON politica_criptografica
BEGIN
    UPDATE politica_criptografica SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- ============================================================================
-- FIN 08_seguridad.sql
-- ============================================================================