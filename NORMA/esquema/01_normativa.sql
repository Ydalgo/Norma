-- 01_normativa.sql
-- Base de datos: norma_catalogo.sqlite
-- Versión esquema: 1
-- Descripción: Catálogo normativo maestro — legislación, obligaciones, controles, versiones, snapshots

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
-- LEGISLACIÓN
-- ============================================================================

CREATE TABLE legislacion (
    id BLOB PRIMARY KEY,                          -- UUIDv7 binario (16 bytes)
    nombre TEXT NOT NULL,                          -- 'AI_ACT', 'RGPD', 'ENS', 'NIS2', 'DORA', 'CRA'
    nombre_corto TEXT,                             -- 'AI Act', 'RGPD', 'ENS'
    jurisdiccion TEXT NOT NULL,                    -- 'EU', 'ES', 'INT'
    url_oficial TEXT,                              -- URI oficial (EUR-Lex, BOE, etc.)
    version TEXT,                                  -- Versión legislación (ej. '2024/1689', '2016/679', '311/2022')
    fecha_publicacion DATE,                        -- Publicación oficial (DOUE, BOE)
    fecha_vigencia DATE,                           -- Entrada en vigor
    estado TEXT DEFAULT 'vigente',                 -- 'vigente' | 'derogada' | 'suspendida' | 'modificada'
    descripcion TEXT,                              -- Descripción general
    version_esquema INTEGER DEFAULT 1,             -- Versión esquema de esta tabla
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_legislacion_jurisdiccion ON legislacion(jurisdiccion);
CREATE INDEX idx_legislacion_estado ON legislacion(estado);

-- ============================================================================
-- OBLIGACIONES / REQUISITOS NORMATIVOS
-- ============================================================================

CREATE TABLE obligacion (
    id BLOB PRIMARY KEY,                          -- UUIDv7 binario (16 bytes)
    legislacion_id BLOB NOT NULL REFERENCES legislacion(id) ON DELETE RESTRICT,
    articulo TEXT NOT NULL,                        -- 'Artículo 5.1', 'Artículo 32.1', 'Artículo 4.1'
    apartado TEXT,                                -- '1', '2.a', '3.b.ii', 'párrafo 2'
    titulo TEXT,                                   -- Título descriptivo corto
    descripcion TEXT NOT NULL,                     -- Texto completo o resumen normativo
    tipo TEXT NOT NULL,                            -- 'LEGAL' | 'REGULATORY' | 'STANDARD' | 'RECOMMENDED' | 'INTERNAL'
    criticidad TEXT NOT NULL,                     -- 'C0' | 'C1' | 'C2' | 'C3' | 'C4' | 'C5'
    dominio TEXT NOT NULL,                        -- 'A'..'P' (ver dominios normativos)
    aplicabilidad_json TEXT,                      -- JSONLogic: condiciones de aplicabilidad
    evidencias_requeridas_json TEXT,              -- JSON array: tipos de evidencia exigibles
    controles_asociados_json TEXT,                -- JSON array: IDs controles que cubren esta obligación
    estado TEXT DEFAULT 'vigente',                -- 'borrador' | 'vigente' | 'suspendido' | 'derogado' | 'sustituido'
    version INTEGER DEFAULT 1,                    -- Incremental por registro
    version_anterior_id BLOB REFERENCES obligacion(id), -- UUIDv7 binario (NULL = primera versión)
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_vigencia_desde DATE,                    -- Entrada en vigor de esta versión
    fecha_vigencia_hasta DATE,                    -- Fin vigencia (NULL = indefinido)
    
    FOREIGN KEY (legislacion_id) REFERENCES legislacion(id) ON DELETE RESTRICT,
    FOREIGN KEY (version_anterior_id) REFERENCES obligacion(id)
);

CREATE INDEX idx_obligacion_legislacion ON obligacion(legislacion_id);
CREATE INDEX idx_obligacion_dominio ON obligacion(dominio);
CREATE INDEX idx_obligacion_criticidad ON obligacion(criticidad);
CREATE INDEX idx_obligacion_estado ON obligacion(estado);
CREATE INDEX idx_obligacion_vigencia ON obligacion(fecha_vigencia_desde, fecha_vigencia_hasta);

-- ============================================================================
-- CONTROLES / MEDIDAS
-- ============================================================================

CREATE TABLE control (
    id BLOB PRIMARY KEY,                          -- UUIDv7 binario
    nombre TEXT NOT NULL,
    descripcion TEXT,
    tipo TEXT NOT NULL,                           -- 'TECNICO' | 'ORGANIZATIVO' | 'DOCUMENTAL' | 'FISICO' | 'LEGAL'
    verificador_id TEXT,                          -- ID en registro autorizado (ej. 'CTRL_IA_001')
    parametros_json TEXT,                         -- JSON parámetros para el verificador
    obligaciones_ids_json TEXT,                   -- JSON array IDs obligaciones que cubre este control
    criticidad TEXT DEFAULT 'C3',                 -- Criticidad por defecto del control
    version INTEGER DEFAULT 1,
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_control_verificador ON control(verificador_id);

-- ============================================================================
-- RELACIONES ENTRE OBLIGACIONES Y CONTROLES (Muchos a Muchos)
-- ============================================================================

CREATE TABLE obligacion_control (
    obligacion_id BLOB NOT NULL REFERENCES obligacion(id) ON DELETE CASCADE,
    control_id BLOB NOT NULL REFERENCES control(id) ON DELETE CASCADE,
    tipo_relacion TEXT DEFAULT 'cubre',           -- 'cubre' | 'parcial' | 'complementa'
    PRIMARY KEY (obligacion_id, control_id)
);

-- ============================================================================
-- DEPENDENCIAS Y RELACIONES ENTRE OBLIGACIONES
-- ============================================================================

CREATE TABLE obligacion_relacion (
    origen_id BLOB NOT NULL REFERENCES obligacion(id) ON DELETE CASCADE,
    destino_id BLOB NOT NULL REFERENCES obligacion(id) ON DELETE CASCADE,
    tipo_relacion TEXT NOT NULL,                  -- 'depende_de' | 'equivalente_a' | 'deriva_de' | 'sustituye_a' | 'conflicta_con' | 'refina'
    peso REAL DEFAULT 1.0,
    descripcion TEXT,
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (origen_id, destino_id, tipo_relacion)
);

CREATE INDEX idx_obligacion_relacion_origen ON obligacion_relacion(origen_id);
CREATE INDEX idx_obligacion_relacion_destino ON obligacion_relacion(destino_id);

-- ============================================================================
-- CONTROLES ASOCIADOS A LEGISLACIÓN (Para navegación)
-- ============================================================================

CREATE TABLE legislacion_control (
    legislacion_id BLOB NOT NULL REFERENCES legislacion(id) ON DELETE CASCADE,
    control_id BLOB NOT NULL REFERENCES control(id) ON DELETE CASCADE,
    PRIMARY KEY (legislacion_id, control_id)
);

-- ============================================================================
-- VERSIONADO DEL CATÁLOGO (Snapshots reproducibles)
-- ============================================================================

CREATE TABLE version_catalogo (
    id BLOB PRIMARY KEY,                          -- UUIDv7 de la publicación
    version_semver TEXT NOT NULL,                 -- '1.0.0', '1.4.2', '2.0.0'
    fecha_publicacion DATETIME NOT NULL,          -- UTC
    hash_catalogo TEXT NOT NULL,                  -- SHA-256 hex (64 chars) de representación canónica
    version_esquema TEXT NOT NULL,                -- Versión esquema SQLite (ej. '1.0')
    cambios_json TEXT,                            -- JSON: {altas:[...], modificaciones:[...], bajas:[...]}
    firma TEXT,                                   -- Firma Ed25519/P-256 del hash_catalogo
    origen TEXT DEFAULT 'oficial',                -- 'oficial' | 'paquete_firmado' | 'local'
    esquema_version TEXT,                         -- Versión esquema SQLite usado
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_version_catalogo_fecha ON version_catalogo(fecha_publicacion);
CREATE INDEX idx_version_catalogo_semver ON version_catalogo(version_semver);

-- ============================================================================
-- PAQUETES DE ACTUALIZACIÓN NORMATIVA (Distribución offline)
-- ============================================================================

CREATE TABLE paquete_actualizacion (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    version_paquete TEXT NOT NULL,                -- SemVer del paquete
    fecha_creacion DATETIME NOT NULL,
    version_catalogo_desde TEXT,                  -- Versión catálogo base (SemVer)
    version_catalogo_hasta TEXT,                  -- Versión catálogo resultante (SemVer)
    cambios_json TEXT NOT NULL,                   -- Detalle: {altas:[...], modificaciones:[...], bajas:[...]}
    dependencias_json TEXT,                       -- Paquetes requeridos previos (JSON array IDs)
    hash_paquete TEXT NOT NULL,                   -- SHA-256 del contenido del paquete
    firma TEXT NOT NULL,                          -- Firma Ed25519/P-256 del hash_paquete
    compatibilidad_json TEXT,                     -- Reglas compatibilidad (motor min version, etc.)
    estado TEXT DEFAULT 'pendiente',              -- 'pendiente' | 'verificado' | 'aplicado' | 'rechazado'
    fecha_aplicacion DATETIME,
    observaciones TEXT
);

CREATE INDEX idx_paquete_estado ON paquete_actualizacion(estado);
CREATE INDEX idx_paquete_fecha ON paquete_actualizacion(fecha_creacion);

-- ============================================================================
-- JURISDICCIONES Y ÓRGANOS
-- ============================================================================

CREATE TABLE jurisdiccion (
    codigo TEXT PRIMARY KEY,                      -- 'EU', 'ES', 'US', 'INT', 'DE', 'FR', etc.
    nombre TEXT NOT NULL,
    tipo TEXT,                                    -- 'nacional' | 'supranacional' | 'regional' | 'internacional'
    organismo_emisor TEXT,                        -- 'UE', 'BOE', 'AEPD', 'CCN', 'NIST', 'ISO'
    url_oficial TEXT,
    activo BOOLEAN DEFAULT 1
);

-- ============================================================================
-- DOMINIOS NORMATIVOS (Clasificación A..P)
-- ============================================================================

CREATE TABLE dominio_normativo (
    codigo TEXT PRIMARY KEY,                      -- 'A'..'P'
    nombre TEXT NOT NULL,
    descripcion TEXT,
    obligatorio_para_perfil_basico BOOLEAN DEFAULT 0,
    orden INTEGER DEFAULT 0
);

-- Datos semilla dominios normativos
INSERT INTO dominio_normativo (codigo, nombre, descripcion, obligatorio_para_perfil_basico, orden) VALUES
('A', 'Gobernanza, organización y responsabilidad', 'Estructura de gobernanza, responsabilidades, gestión de riesgos', 1, 1),
('B', 'Inteligencia artificial y gobernanza algorítmica', 'AI Act, ISO 42001, supervisión humana, seguridad IA', 1, 2),
('C', 'Seguridad de la información y ciberseguridad', 'ENS, ISO 27001, criptografía, gestión incidentes', 1, 3),
('D', 'Protección de datos y privacidad', 'RGPD, LOPDGDD, EIPD, derechos interesados', 1, 4),
('E', 'Gestión de riesgos, continuidad y resiliencia', 'ISO 31000, ISO 22301, DORA, NIS2', 0, 4),
('F', 'Cadena de suministro y seguridad del software', 'CRA, NIS2, SBOM, SLSA, OpenChain', 0, 5),
('G', 'Calidad del software y ciclo de vida', 'ISO 25010, ISO 12207, pruebas, deuda técnica', 0, 6),
('H', 'Accesibilidad e inclusión digital', 'EAA, EN 301 549, WCAG 2.2', 0, 7),
('I', 'Propiedad intelectual, licencias y derechos', 'SPD, EUPL, AGPL, atribución, IA generativa', 0, 8),
('J', 'Servicios digitales, comercio y consumidores', 'LSSI, DSA, DMA, derechos consumidores', 0, 9),
('K', 'Protección de infraestructuras y sectores críticos', 'CER, NIS2, DORA, sectores regulados', 0, 10),
('L', 'Interoperabilidad, identidad y confianza digital', 'eIDAS, cartera europea, Interoperable Europe Act', 0, 10),
('M', 'Gestión documental y conservación de evidencias', 'ISO 15489, OAIS, evidencias digitales', 0, 11),
('N', 'Transparencia, ética y responsabilidad tecnológica', 'ISO 26000, IA ética, UNESCO, OCDE', 0, 11),
('O', 'Sostenibilidad y responsabilidad medioambiental', 'CSRD, taxonomía UE, eficiencia energética', 0, 12),
('P', 'Contratación pública y relaciones con administraciones', 'LCSP, ENS, accesibilidad, interoperabilidad', 0, 12);

-- ============================================================================
-- CONFIGURACIÓN DE VERIFICADORES (Metadatos, no código)
-- ============================================================================

CREATE TABLE verificador (
    id TEXT PRIMARY KEY,                          -- 'CTRL_IA_001', 'CTRL_SEC_001', etc.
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
    estado TEXT DEFAULT 'activo',                 -- 'activo' | 'obsoleto' | 'experimental'
    fecha_registro DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- TRIGGERS PARA AUDITORÍA AUTOMÁTICA (Opcional, si se desea en BD)
-- ============================================================================

-- Trigger para actualizar fecha_modificacion en obligacion
CREATE TRIGGER trg_obligacion_modificacion
AFTER UPDATE ON obligacion
BEGIN
    UPDATE obligacion SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- Trigger para actualizar fecha_modificacion en control
CREATE TRIGGER trg_control_modificacion
AFTER UPDATE ON control
BEGIN
    UPDATE control SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- Trigger para mantener version_catalogo actualizada (opcional, mejor vía MSDA)
-- CREATE TRIGGER trg_version_catalogo_auto
-- AFTER INSERT ON obligacion
-- BEGIN
--     UPDATE version_catalogo SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = (SELECT MAX(id) FROM version_catalogo);
-- END;

-- ============================================================================
-- VISTAS ÚTILES
-- ============================================================================

-- Obligaciones vigentes por dominio
CREATE VIEW v_obligaciones_vigentes AS
SELECT o.id, o.legislacion_id, l.nombre as legislacion, o.articulo, o.apartado,
       o.titulo, o.descripcion, o.tipo, o.criticidad, o.dominio, o.estado,
       o.version, o.fecha_vigencia_desde, o.fecha_vigencia_hasta
FROM obligacion o
JOIN legislacion l ON o.legislacion_id = l.id
WHERE o.estado = 'vigente'
  AND (o.fecha_vigencia_desde IS NULL OR o.fecha_vigencia_desde <= date('now'))
  AND (o.fecha_vigencia_hasta IS NULL OR o.fecha_vigencia_hasta >= date('now'));

-- Controles con su verificador
CREATE VIEW v_controles_con_verificador AS
SELECT c.id, c.nombre, c.tipo, c.verificador_id, v.nombre as verificador_nombre,
       v.modulo, v.funcion
FROM control c
LEFT JOIN verificador v ON c.verificador_id = v.id;

-- Obligaciones con sus controles
CREATE VIEW v_obligaciones_con_controles AS
SELECT o.id as obligacion_id, o.articulo, o.titulo, o.criticidad, o.dominio,
       json_group_array(json_object(
           'control_id', c.id,
           'nombre', c.nombre,
           'tipo', c.tipo,
           'verificador', c.verificador_id
       )) as controles
FROM obligacion o
LEFT JOIN obligacion_control oc ON o.id = oc.obligacion_id
LEFT JOIN control c ON oc.control_id = c.id
WHERE o.estado = 'vigente'
GROUP BY o.id;

-- ============================================================================
-- DATOS SEMILLA MÍNIMOS (Ejemplos)
-- ============================================================================

-- Legislaciones base
INSERT INTO legislacion (id, nombre, nombre_corto, jurisdiccion, url_oficial, version, fecha_publicacion, fecha_vigencia, estado, descripcion) VALUES
(uuid7(), 'AI_ACT', 'AI Act', 'EU', 'https://eur-lex.europa.eu/eli/reg/2024/1689/oj', '2024/1689', '2024-07-12', '2026-08-02', 'vigente', 'Reglamento Europeo de Inteligencia Artificial'),
(uuid7(), 'RGPD', 'RGPD', 'EU', 'https://eur-lex.europa.eu/eli/reg/2016/679/oj', '2016/679', '2016-05-04', '2018-05-25', 'vigente', 'Reglamento General de Protección de Datos'),
(uuid7(), 'ENS', 'ENS', 'ES', 'https://www.boe.es/buscar/doc.php?id=BOE-A-2022-12345', '311/2022', '2022-05-03', '2022-05-04', 'vigente', 'Esquema Nacional de Seguridad (RD 311/2022)'),
(uuid7(), 'NIS2', 'NIS2', 'EU', 'https://eur-lex.europa.eu/eli/dir/2022/2555/oj', '2022/2555', '2023-01-16', '2024-10-18', 'vigente', 'Directiva NIS2 - Resiliencia operativa digital'),
(uuid7(), 'DORA', 'DORA', 'EU', 'https://eur-lex.europa.eu/eli/reg/2022/2554/oj', '2022/2554', '2023-01-16', '2025-01-17', 'vigente', 'Reglamento DORA - Resiliencia operativa digital financiera'),
(uuid7(), 'CRA', 'Cyber Resilience Act', 'EU', 'https://eur-lex.europa.eu/eli/reg/2024/2847/oj', '2024/2847', '2024-11-20', '2027-12-11', 'vigente', 'Cyber Resilience Act - Requisitos ciberseguridad productos digitales');

-- Jurisdicciones base
INSERT INTO jurisdiccion (codigo, nombre, tipo, organismo_emisor, url_oficial, activo) VALUES
('EU', 'Unión Europea', 'supranacional', 'UE', 'https://eur-lex.europa.eu', 1),
('ES', 'España', 'nacional', 'BOE', 'https://www.boe.es', 1),
('INT', 'Internacional', 'internacional', 'ISO/IEC/ITU', 'https://www.iso.org', 1);

-- Verificadores base (registrados en código, replicados aquí para referencia)
INSERT INTO verificador (id, nombre, descripcion, modulo, funcion, version_requerida, parametros_schema_json, categorias_proyecto_json, requisitos_previos_json, nivel_riesgo, capacidades_json, timeout_maximo_seg, version_minima_motor, estado) VALUES
('CTRL_IA_001', 'Seguridad IA - Prompt Injection', 'Detecta patrones de prompt injection, model extraction, data poisoning, tool abuse', 'norma.analyzers.security', 'auditar_ia_security', '2.0.0', '{}', '[]', '{}', 'alto', '["fs_read"]', 120, '2.0.0', 'activo'), -- norma: ignore-ai-pattern
('CTRL_SEC_001', 'Auditoría Seguridad General', 'Auditoría completa: secretos, cripto débil, HTTP plano, PQC, SBOM, workflows', 'norma.analyzers.security', 'auditar_seguridad', '1.0.0', '{}', '[]', '{}', 'medio', '["fs_read"]', 300, '1.0.0', 'activo'),
('CTRL_DOC_001', 'Auditoría Documental', 'Verifica documentos obligatorios, enlaces, afirmaciones PQC/certificación, equidad', 'norma.analyzers.documentation', 'auditar_documentacion', '1.0.0', '{}', '[]', '{}', 'bajo', '["fs_read"]', 120, '1.0.0', 'activo'),
('CTRL_COD_001', 'Auditoría Código - Duplicación', 'Detecta duplicación de constantes sin fuente única de verdad', 'norma.analyzers.duplicacion', 'auditar_codigo', '1.0.0', '{}', '[]', '{}', 'medio', '["fs_read"]', 120, '1.0.0', 'activo'),
('CTRL_DOC_AFI_001', 'Auditoría Afirmaciones Documentales', 'Verifica certificaciones y declaraciones PQC contra evidencias', 'norma.analyzers.documentation', '_afirmaciones', '1.0.0', '{}', '[]', '{}', 'medio', '["fs_read"]', 60, '1.0.0', 'activo'),
('CTRL_SBOM_001', 'Auditoría Supply Chain - SBOM', 'Verifica SBOM SPDX 2.3, estados declarada/resuelta/verificada, deriva', 'norma.core.sbom', 'evaluar_suministro', '1.0.0', '{}', '[]', '{}', 'medio', '["fs_read"]', 180, '1.0.0', 'activo');

-- ============================================================================
-- FIN 01_normativa.sql
-- ============================================================================