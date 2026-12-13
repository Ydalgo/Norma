# IA - Norma Universal

## Propósito

Establecer requisitos para el desarrollo, despliegue y operación responsable de sistemas de inteligencia artificial, con énfasis en seguridad, transparencia y supervisión humana.

## Alcance

Aplica a sistemas que incorporen:
- Modelos de lenguaje (LLM) y modelos fundacionales
- Aprendizaje automático (ML) con toma de decisiones
- Agentes autónomos y sistemas multi-agente
- IA generativa (texto, código, imagen, audio)

## Requisitos

### IA-001 (M): Supervisión humana (Human-in-the-loop / Human-on-the-loop)
**Debe** existir supervisión humana efectiva en decisiones de alto impacto:
- **Human-in-the-loop**: Humano aprueba cada decisión de alto riesgo antes de ejecutarse
- **Human-on-the-loop**: Humano supervisa y puede intervenir en tiempo real

**Evidencia**: Diagrama de flujo de decisión con puntos de control humano, logs de intervención.

### IA-002 (M): Modelo card / Ficha técnica
**Debe** existir ficha técnica (model card) por cada modelo IA usado:
- Proveedor, versión, licencia, fecha
- Propósito, limitaciones, casos de uso no recomendados
- Datos de entrenamiento (fuente, licencia, representatividad)
- Métricas de rendimiento y equidad
- Evaluación de seguridad (red teaming, adversarial testing)
- Plan de monitoreo y retiro

**Evidencia**: Ficha técnica versionada en repositorio.

### IA-003 (M): Seguridad IA (SEC-AI)
**Debe** implementarse defensas contra:
- **Prompt injection**: Validación/sanitización de entradas, separador de contexto
- **Extracción de modelo**: Rate limiting, detección de consultas de extracción
- **Data poisoning**: Validación de datos de entrenamiento/fine-tuning, detección de anomalías
- **Tool abuse**: Sandboxing, allowlist de herramientas, timeouts, límites de recursos

**Evidencia**: Pruebas de red teaming, logs de detección, arquitectura de sandboxing.

### IA-004 (M): Threat modeling
**Debe** existir modelo de amenazas documentado (STRIDE/PASTA) específico para el sistema IA:
- Activos: modelo, datos, prompts, salidas, herramientas
- Amenazas: extracción, inversión, evasión, abuso, fuga de datos
- Controles: validación, monitoreo, sandboxing, alertas

**Evidencia**: Documento de threat model versionado.

### IA-005 (M): Trazabilidad y reproducibilidad
**Debe** registrarse para cada ejecución/inferencia:
- Modelo (proveedor, versión, hash)
- Prompt/contexto de entrada (hash, no contenido sensible)
- Parámetros (temperatura, top-p, seed)
- Salida (hash)
- Herramientas invocadas y resultados

**Evidencia**: Logs estructurados append-only (JSONL) con retención configurable.

### IA-006 (M): Monitoreo continuo
**Debe** monitorearse en producción:
- Deriva de datos (data drift) y concepto (concept drift)
- Métricas de calidad (precisión, latencia, errores)
- Incidentes de seguridad (inyección, extracción, abuso)
- Métricas de equidad por grupos

**Evidencia**: Dashboards/alertas con SLOs definidos.

### IA-005 (R): Red teaming periódico
**Debe** realizarse ejercicio de red teaming al menos semestral:
- Prompt injection, jailbreak, extracción
- Tool abuse, privilege escalation
- Data extraction, membership inference

**Evidencia**: Informe de red teaming con hallazgos y mitigaciones.

### IA-006 (C): Derecho a explicación
**Debe** proporcionar explicación comprensible de decisiones automatizadas que afecten significativamente a personas.

**Evidencia**: Interfaz/endpoint de explicación, logs de solicitudes.

## Referencias

- NIST AI RMF 1.0 (AI Risk Management Framework)
- EU AI Act (Reglamento UE 2024/1689)
- NIST SP 800-218 (SSDF) / NIST AI 100-1
- OWASP Top 10 for LLMs / OWASP ML Top 10
- ISO/IEC 42001 (AI Management System)
- ISO/IEC 23894 (AI Risk Management)
- MITRE ATLAS (Adversarial Threat Landscape for AI)