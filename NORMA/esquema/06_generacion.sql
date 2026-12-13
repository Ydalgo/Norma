-- 06_generacion.sql
-- Base de datos: norma_generacion.sqlite
-- Versión esquema: 1
-- Descripción: Plantillas, versiones y artefactos generados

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
-- PLANTILLAS
-- ============================================================================

CREATE TABLE plantilla (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    nombre TEXT NOT NULL UNIQUE,                  -- 'informe_ejecutivo', 'roadmap_md', 'changelog_md', 'certificado_adopcion'
    tipo_salida TEXT NOT NULL,                    -- 'markdown' | 'html' | 'json' | 'yaml' | 'pdf' | 'xml'
    descripcion TEXT,
    contenido_template TEXT NOT NULL,             -- Jinja2 template
    version INTEGER DEFAULT 1,
    hash_contenido TEXT,                          -- SHA-256 del template
    variables_schema_json TEXT,                   -- JSON Schema variables esperadas
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    creado_por BLOB                               -- UUIDv7 creador
);

CREATE TRIGGER trg_plantilla_modificacion
AFTER UPDATE ON plantilla
BEGIN
    UPDATE plantilla SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- ============================================================================
-- ARTEFACTOS GENERADOS
-- ============================================================================

CREATE TABLE artefacto_generado (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    plantilla_id BLOB NOT NULL REFERENCES plantilla(id) ON DELETE RESTRICT,
    proyecto_id BLOB,                             -- UUIDv7 proyecto (opcional)
    parametros_json TEXT,                         -- Variables usadas en generación
    ruta_salida TEXT,                             -- Ruta relativa generada
    hash_salida TEXT,                             -- SHA-256 del artefacto generado
    tamano_bytes INTEGER,
    version_plantilla INTEGER,                    -- Versión plantilla usada
    hash_plantilla TEXT,                          -- Hash plantilla en momento de generación
    version_motor_generacion TEXT,                -- Versión motor generación
    fecha_generacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    generado_por BLOB                             -- UUIDv7 usuario/proceso
);

CREATE INDEX idx_artefacto_proyecto ON artefacto_generado(proyecto_id);
CREATE INDEX idx_artefacto_plantilla ON artefacto_generado(plantilla_id);
CREATE INDEX idx_artefacto_fecha ON artefacto_generado(fecha_generacion);

-- ============================================================================
-- ESQUEMAS DE GENERACIÓN (Configuración por tipo de artefacto)
-- ============================================================================

CREATE TABLE esquema_generacion (
    id BLOB PRIMARY KEY,
    tipo_artefacto TEXT NOT NULL UNIQUE,          -- 'informe_ejecutivo', 'roadmap_md', 'changelog_md', 'certificado_adopcion', 'hoja_ruta'
    plantilla_id BLOB REFERENCES plantilla(id),
    parametros_por_defecto_json TEXT,             -- Valores por defecto para variables
    validacion_salida_json TEXT,                  -- JSON Schema validación salida generada
    hooks_pre_generacion_json TEXT,               -- Acciones previas (JSON array actions)
    hooks_post_generacion_json TEXT,              -- Acciones posteriores (JSON array actions)
    version INTEGER DEFAULT 1,
    activo BOOLEAN DEFAULT 1,
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_modificacion DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TRIGGER trg_esquema_generacion_modificacion
AFTER UPDATE ON esquema_generacion
BEGIN
    UPDATE esquema_generacion SET fecha_modificacion = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- ============================================================================
-- REGISTRO DE GENERACIONES (Historial para auditoría)
-- ============================================================================

CREATE TABLE historial_generacion (
    id BLOB PRIMARY KEY,                          -- UUIDv7
    esquema_generacion_id BLOB REFERENCES esquema_generacion(id),
    plantilla_id BLOB REFERENCES plantilla(id),
    proyecto_id BLOB,                             -- UUIDv7 proyecto (opcional)
    parametros_json TEXT,                         -- Variables usadas
    ruta_salida TEXT,
    hash_salida TEXT,                             -- SHA-256 del artefacto
    tamano_bytes INTEGER,
    version_plantilla INTEGER,                    -- Versión plantilla usada
    hash_plantilla TEXT,                          -- Hash plantilla en momento de generación
    version_motor_generacion TEXT,                -- Versión motor generación
    estado TEXT DEFAULT 'exitoso',                -- 'exitoso' | 'fallido' | 'parcial' | 'cancelado'
    error_mensaje TEXT,
    duracion_ms INTEGER,
    fecha_generacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    generado_por BLOB                             -- UUIDv7 usuario/proceso
);

CREATE INDEX idx_historial_plantilla ON historial_generacion(plantilla_id);
CREATE INDEX idx_historial_proyecto ON historial_generacion(proyecto_id);
CREATE INDEX idx_historial_fecha ON historial_generacion(fecha_generacion);
CREATE INDEX idx_historial_estado ON historial_generacion(estado);

-- ============================================================================
-- PLANTILLAS BASE (Datos semilla - Plantillas base del sistema)
-- ============================================================================

-- Plantilla: Informe Ejecutivo HTML
INSERT INTO plantilla (id, nombre, tipo_salida, descripcion, contenido_template, version, hash_contenido, variables_schema_json, creado_por) VALUES
(uuid7(), 'informe_ejecutivo', 'html',
 'Informe ejecutivo de cumplimiento normativo para dirección',
 '<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <title>{{ proyecto.nombre }} - Informe Ejecutivo de Cumplimiento</title>
    <style>
        body { font-family: system-ui, sans-serif; line-height: 1.6; max-width: 1200px; margin: 0 auto; padding: 2rem; }
        .header { border-bottom: 2px solid #2c3e50; padding-bottom: 1rem; margin-bottom: 2rem; }
        .metric { display: inline-block; padding: 1rem; margin: 0.5rem; background: #f8f9fa; border-radius: 4px; min-width: 120px; text-align: center; }
        .metric-value { font-size: 2rem; font-weight: bold; color: #2c3e50; }
        .metric-label { font-size: 0.9rem; color: #6c757d; }
        .critical { color: #e74c3c; }
        .warning { color: #f39c12; }
        .success { color: #27ae60; }
        table { width: 100%; border-collapse: collapse; margin: 1rem 0; }
        th, td { padding: 0.75rem; text-align: left; border-bottom: 1px solid #dee2e6; }
        th { background: #f8f9fa; }
        .badge { padding: 0.25rem 0.5rem; border-radius: 3px; font-size: 0.8rem; }
        .badge-critical { background: #fadbd8; color: #c0392b; }
        .badge-high { background: #fae8d0; color: #d68910; }
        .badge-medium { background: #fdebd0; color: #b7950b; }
        .badge-low { background: #e8f8f5; color: #1e8e49; }
    </style>
</head>
<body>
    <div class="header">
        <h1>{{ proyecto.nombre }} - Informe Ejecutivo de Cumplimiento</h1>
        <p>Versión catálogo: {{ version_catalogo }} | Fecha: {{ fecha_generacion }} | Motor: {{ version_motor }}</p>
    </div>
    
    <div class="metrics">
        <div class="metric">
            <div class="metric-value {{ "critical" if resumen.fallidos > 0 else "success" }}">{{ resumen.fallidos }}</div>
            <div class="metric-label">Incumplimientos Críticos</div>
        </div>
        <div class="metric">
            <div class="metric-value warning">{{ resumen.advertencias }}</div>
            <div class="metric-label">Advertencias</div>
        </div>
        <div class="metric">
            <div class="metric-value success">{{ resumen.superados }}</div>
            <div class="metric-label">Controles Superados</div>
        </div>
        <div class="metric">
            <div class="metric-value">{{ resumen.verificados }}</div>
            <div class="metric-label">Total Verificados</div>
        </div>
    </div>
    
    <h2>Resumen por Dominio</h2>
    <table>
        <thead>
            <tr><th>Dominio</th><th>Verificados</th><th>Superados</th><th>Fallidos</th><th>Advertencias</th><th>Puntuación</th></tr>
        </thead>
        <tbody>
            {% for dominio, datos in por_dominio.items() %}
            <tr>
                <td>{{ dominio }}</td>
                <td>{{ datos.verificados }}</td>
                <td>{{ datos.superados }}</td>
                <td class="{% if datos.fallidos > 0 %}critical{% elif datos.advertencias > 0 %}warning{% else %}success{% endif %}">{{ datos.fallidos }}</td>
                <td class="warning">{{ datos.advertencias }}</td>
                <td>{{ "%.1f"|format(datos.puntuacion * 100) }}%</td>
            </tr>
            {% endfor %}
        </tbody>
    </table>
    
    <h2>Incumplimientos Críticos (C0-C1)</h2>
    {% if incumplimientos_criticos %}
    <table>
        <thead><tr><th>ID</th><th>Dominio</th><th>Artículo</th><th>Criticidad</th><th>Detalle</th></tr></thead>
        <tbody>
        {% for inc in incumplimientos_criticos %}
            <tr>
                <td>{{ inc.id }}</td>
                <td>{{ inc.dominio }}</td>
                <td>{{ inc.articulo }}</td>
                <td><span class="badge badge-{{ "critical" if inc.criticidad in ["C0","C1"] else "high" }}">{{ inc.criticidad }}</span></td>
                <td>{{ inc.detalle[:100] }}...</td>
            </tr>
        {% endfor %}
        </tbody>
    </table>
    {% else %}
    <p class="success">No hay incumplimientos críticos.</p>
    {% endif %}
    
    <h2>Hoja de Ruta Priorizada</h2>
    <table>
        <thead><tr><th>Prioridad</th><th>Acción</th><th>Responsable</th><th>Fecha Límite</th><th>Esfuerzo</th></tr></thead>
        <tbody>
        {% for accion in hoja_ruta %}
            <tr>
                <td><span class="badge badge-{{ "critical" if accion.prioridad == "C0" else "high" if accion.prioridad == "C1" else "medium" }}">{{ accion.prioridad }}</span></td>
                <td>{{ accion.accion }}</td>
                <td>{{ accion.responsable }}</td>
                <td>{{ accion.fecha_limite }}</td>
                <td>{{ accion.esfuerzo }}</td>
            </tr>
        {% endfor %}
        </tbody>
    </table>
    
    <hr>
    <p><small>Generado por NORMA v{{ version_motor }} | Catálogo v{{ version_catalogo }} | {{ fecha_generacion }}</small></p>
</body>
</html>', 1, '', '{"proyecto": {"type": "object"}, "version_catalogo": {"type": "string"}, "version_motor": {"type": "string"}, "fecha_generacion": {"type": "string"}, "resumen": {"type": "object"}, "por_dominio": {"type": "object"}, "incumplimientos_criticos": {"type": "array"}, "hoja_ruta": {"type": "array"}, "version_motor": {"type": "string"}, "version_catalogo": {"type": "string"}, "fecha_generacion": {"type": "string"}}', uuid7()),

-- Plantilla: Roadmap Markdown
(uuid7(), 'roadmap_md', 'markdown',
 'Roadmap estratégico en formato Markdown',
 '# Roadmap - {{ proyecto.nombre }}

## 1. Propósito
{{ proposito }}

## 2. Fases

{% for fase in fases %}
### {{ fase.nombre }}
{% if fase.descripcion %}> {{ fase.descripcion }}{% endif %}

{% for item in fase.items %}
- [{{ "x" if item.completado else " " }}] {{ item.texto }}{% if item.criticidad %} ({{ item.criticidad }}){% endif %}
{% endfor %}

{% endfor %}

## 3. Estado Actual
{{ estado_actual }}

## 4. Documentos Relacionados
{% for doc in documentos_relacionados %}
- [{{ doc.titulo }}]({{ doc.url }})
{% endfor %}', 1, '', '{"proyecto": {"type": "object"}, "proposito": {"type": "string"}, "fases": {"type": "array"}, "estado_actual": {"type": "string"}, "documentos_relacionados": {"type": "array"}}', uuid7()),

-- Plantilla: Changelog Markdown
(uuid7(), 'changelog_md', 'markdown',
 'Changelog en formato Keep a Changelog',
 '# Changelog

Todas las modificaciones relevantes de {{ proyecto.nombre }} se registran en este documento.

El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/)
y el proyecto usa versionado semántico.

## [Unreleased]

### Añadido
{% for item in añadidos %}
- {{ item }}
{% endfor %}

### Cambiado
{% for item in cambiados %}
- {{ item }}
{% endfor %}

### Corregido
{% for item in corregidos %}
- {{ item }}
{% endfor %}

### Eliminado
{% for item in eliminados %}
- {{ item }}
{% endfor %}

## [{{ version }}] - {{ fecha }}
{% for item in añadidos %}
- {{ item }}
{% endfor %}', 1, '', '{"proyecto": {"type": "object"}, "version": {"type": "string"}, "fecha": {"type": "string"}, "añadidos": {"type": "array"}, "cambiados": {"type": "array"}, "corregidos": {"type": "array"}, "eliminados": {"type": "array"}}', uuid7()),

-- Plantilla: Certificado de Adopción NORMA
(uuid7(), 'certificado_adopcion', 'html',
 'Certificado de adopción NORMA para proyectos',
 '<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <title>Certificado NORMA - {{ proyecto.nombre }}</title>
    <style>
        body { font-family: system-ui, sans-serif; max-width: 800px; margin: 0 auto; padding: 3rem; border: 4px solid #2c3e50; }
        .header { text-align: center; margin-bottom: 2rem; }
        .seal { font-size: 4rem; margin: 1rem 0; }
        .field { margin: 1rem 0; }
        .label { font-weight: bold; color: #2c3e50; }
        .value { color: #34495e; }
        .checklist { margin: 2rem 0; }
        .check-item { margin: 0.5rem 0; }
        .footer { margin-top: 3rem; padding-top: 1rem; border-top: 1px solid #bdc3c7; text-align: center; font-size: 0.9rem; color: #7f8c8d; }
        .badge { display: inline-block; padding: 0.3rem 0.6rem; border-radius: 3px; font-size: 0.85rem; margin: 0.2rem; }
        .badge-success { background: #d5f5e3; color: #27ae60; }
        .badge-warning { background: #fef9e7; color: #f39c12; }
    </style>
</head>
<body>
    <div class="header">
        <div class="seal">🛡️</div>
        <h1>Certificado de Adopción NORMA</h1>
        <p class="subtitle">Marco Universal de Gobernanza, Cumplimiento y Responsabilidad Tecnológica</p>
    </div>
    
    <div class="field">
        <span class="label">Proyecto:</span>
        <span class="value">{{ proyecto.nombre }} v{{ proyecto.version }}</span>
    </div>
    <div class="field">
        <span class="label">Versión NORMA:</span>
        <span class="value">{{ version_norma }}</span>
    </div>
    <div class="field">
        <span class="label">Versión Catálogo:</span>
        <span class="value">{{ version_catalogo }}</span>
    </div>
    <div class="field">
        <span class="label">Fecha Certificación:</span>
        <span class="value">{{ fecha_certificacion }}</span>
    </div>
    <div class="field">
        <span class="label">Commit Git:</span>
        <span class="value">{{ commit_hash }}</span>
    </div>
    
    <h2>✅ Auditorías Superadas</h2>
    <div class="checklist">
        <div class="check-item"><span class="badge badge-success">✓</span> Auditoría Documental ({{ docs_verificados }}/{{ docs_total }})</div>
        <div class="check-item"><span class="badge badge-success">✓</span> Auditoría Seguridad ({{ sec_verificados }}/{{ sec_total }})</div>
        <div class="check-item"><span class="badge badge-success">✓</span> Verificación Completa ({{ ver_verificados }}/{{ ver_total }})</div>
    </div>
    
    <h2>📋 Estado de Cumplimiento</h2>
    <table style="width:100%; border-collapse: collapse;">
        <tr style="background:#f8f9fa;"><th style="padding:0.5rem;text-align:left;">Dominio</th><th style="padding:0.5rem;text-align:center;">Verificados</th><th style="padding:0.5rem;text-align:center;">Superados</th><th style="padding:0.5rem;text-align:center;">Fallidos</th><th style="padding:0.5rem;text-align:center;">Puntuación</th></tr>
        {% for dominio, datos in por_dominio.items() %}
        <tr style="border-bottom:1px solid #dee2e6;">
            <td style="padding:0.5rem;">{{ dominio }}</td>
            <td style="padding:0.5rem;text-align:center;">{{ datos.verificados }}</td>
            <td style="padding:0.5rem;text-align:center;">{{ datos.superados }}</td>
            <td style="padding:0.5rem;text-align:center;{{ "color:#e74c3c;" if datos.fallidos > 0 else "" }}">{{ datos.fallidos }}</td>
            <td style="padding:0.5rem;text-align:center;">{{ "%.1f"|format(datos.puntuacion * 100) }}%</td>
        </tr>
        {% endfor %}
    </table>
    
    <div class="footer">
        <p>Certificado generado por NORMA v{{ version_norma }} | Catálogo v{{ version_catalogo }}</p>
        <p>Hash commit: {{ commit_hash }} | Fecha: {{ fecha_certificacion }}</p>
        <p><strong>Este certificado es verificable mediante: <code>norma certificar --verify --repo &lt;repo&gt;</code></strong></p>
    </div>
</body>
</html>', 1, '', '{"proyecto": {"type": "object"}, "version_norma": {"type": "string"}, "version_catalogo": {"type": "string"}, "fecha_certificacion": {"type": "string"}, "commit_hash": {"type": "string"}, "docs_verificados": {"type": "integer"}, "docs_total": {"type": "integer"}, "sec_verificados": {"type": "integer"}, "sec_total": {"type": "integer"}, "ver_verificados": {"type": "integer"}, "ver_total": {"type": "integer"}, "por_dominio": {"type": "object"}, "version_norma": {"type": "string"}, "version_catalogo": {"type": "string"}, "fecha_certificacion": {"type": "string"}, "commit_hash": {"type": "string"}}', uuid7()),

-- Plantilla: Hoja de Ruta (Roadmap) Markdown
(uuid7(), 'hoja_ruta_md', 'markdown',
 'Hoja de ruta de corrección priorizada',
 '# Hoja de Ruta de Corrección - {{ proyecto.nombre }}

**Generado:** {{ fecha_generacion }} | **Versión NORMA:** {{ version_norma }} | **Catálogo:** {{ version_catalogo }}

## Acciones Prioritarias

{% for accion in hoja_ruta %}
### {{ loop.index }}. {{ accion.titulo }} [{{ accion.prioridad }}]
- **Responsable:** {{ accion.responsable }}
- **Fecha límite:** {{ accion.fecha_limite }}
- **Esfuerzo estimado:** {{ accion.esfuerzo }}
- **Dependencias:** {{ accion.dependencias | join(", ") if accion.dependencias else "Ninguna" }}
- **Descripción:** {{ accion.descripcion }}
- **Criterios de aceptación:**
{% for criterio in accion.criterios %}
  - {{ criterio }}
{% endfor %}

{% endfor %}

## Resumen de Incumplimientos

| Dominio | Críticos (C0-C1) | Altos (C2) | Medios (C3) | Total |
|---------|------------------|------------|-------------|-------|
{% for dominio, datos in resumen_dominios.items() %}
| {{ dominio }} | {{ datos.criticos }} | {{ datos.altos }} | {{ datos.medios }} | {{ datos.total }} |
{% endfor %}

---

*Generado por NORMA v{{ version_norma }} | Catálogo v{{ version_catalogo }} | {{ fecha_generacion }}*', 1, '', '{"proyecto": {"type": "object"}, "version_norma": {"type": "string"}, "version_catalogo": {"type": "string"}, "fecha_generacion": {"type": "string"}, "hoja_ruta": {"type": "array"}, "resumen_dominios": {"type": "object"}, "version_norma": {"type": "string"}, "version_catalogo": {"type": "string"}, "fecha_generacion": {"type": "string"}}', uuid7());

-- ============================================================================
-- ESQUEMAS DE GENERACIÓN (Configuración por tipo)
-- ============================================================================

INSERT INTO esquema_generacion (id, tipo_artefacto, plantilla_id, parametros_por_defecto_json, validacion_salida_json, hooks_pre_generacion_json, hooks_post_generacion_json, version, activo) VALUES
(uuid7(), 'informe_ejecutivo', (SELECT id FROM plantilla WHERE nombre = 'informe_ejecutivo'),
 '{"incluir_graficos": true, "idioma": "es"}',
 '{"type": "object", "properties": {"html": {"type": "string"}}, "required": ["html"]}',
 '[{"accion": "validar_datos_proyecto", "parametros": {}}]',
 '[{"accion": "validar_html_salida", "parametros": {}}]',
 1, 1),

(uuid7(), 'roadmap_md', (SELECT id FROM plantilla WHERE nombre = 'roadmap_md'),
 '{"incluir_fases_completadas": true, "incluir_pendientes": true}',
 '{"type": "object", "properties": {"markdown": {"type": "string"}}, "required": ["markdown"]}',
 '[{"accion": "validar_fases", "parametros": {}}]',
 '[{"accion": "validar_enlaces_md", "parametros": {}}]',
 1, 1),

(uuid7(), 'changelog_md', (SELECT id FROM plantilla WHERE nombre = 'changelog_md'),
 '{"formato": "keep_a_changelog", "idioma": "es"}',
 '{"type": "object", "properties": {"markdown": {"type": "string"}}, "required": ["markdown"]}',
 '[{"accion": "obtener_ultima_version", "parametros": {}}]',
 '[{"accion": "actualizar_fecha_version", "parametros": {}}]',
 1, 1),

(uuid7(), 'certificado_adopcion', (SELECT id FROM plantilla WHERE nombre = 'certificado_adopcion'),
 '{"incluir_qr": true, "idioma": "es"}',
 '{"type": "object", "properties": {"html": {"type": "string"}}, "required": ["html"]}',
 '[{"accion": "verificar_auditorias_completas", "parametros": {}}]',
 '[{"accion": "generar_qr_verificacion", "parametros": {}}]',
 1, 1),

(uuid7(), 'hoja_ruta_md', (SELECT id FROM plantilla WHERE nombre = 'hoja_ruta_md'),
 '{"ordenar_por": "prioridad", "incluir_esfuerzo": true}',
 '{"type": "object", "properties": {"markdown": {"type": "string"}}, "required": ["markdown"]}',
 '[{"accion": "priorizar_por_criticidad", "parametros": {}}]',
 '[{"accion": "validar_fechas_limite", "parametros": {}}]',
 1, 1);

-- ============================================================================
-- FIN 06_generacion.sql
-- ============================================================================