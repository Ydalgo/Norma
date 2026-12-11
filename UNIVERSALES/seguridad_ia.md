# Seguridad de IA y agentes autónomos - NORMA-SEC-001

## Proposito
El modelo propone; el código y la política externa disponen. Ningún agente
puede concederse permisos ni autorizarse acciones a sí mismo. Lo ejecutable
lo ejecuta NORMA (comandos, checks, gates) con salida determinista.

## Requisitos
- SEC-AI-001 (M): las decisiones de autorización están fuera del control del modelo.
- SEC-AI-002 (M): el modelo no puede concederse permisos a sí mismo.
- SEC-AI-003 (M): herramientas con permisos independientes, limitados y verificables.
- SEC-AI-004 (M): todo contenido externo es no confiable salvo validación expresa.
- SEC-AI-005 (M): defensas frente a prompt injection y manipulación de contexto.
- SEC-AI-006 (M): memorias de agentes protegidas frente a contaminación/extracción.
- SEC-AI-007 (M): operaciones sensibles/destructivas/irreversibles con autorización externa al modelo.
- SEC-AI-008 (M): acciones relevantes de agentes y herramientas registradas.
- SEC-AI-009 (M): límites de ejecución, tiempo, recursos, acceso y alcance.
- SEC-AI-010 (M): parada, aislamiento y revocación inmediata de la capacidad del agente.
- SEC-AI-011 (M): integridad y procedencia de modelos y componentes verificadas.
- SEC-AI-012 (R): aislamiento inferencia/ejecución de herramientas ante riesgo cruzado.
- SEC-AI-013 (M): la salida del modelo no es evidencia de que la operación ocurrió: se exige evidencia del código (tests, checks, CI).
- SEC-AI-014 (M): agentes probados frente a instrucciones contradictorias, datos maliciosos, exfiltración y abuso de herramientas.

## Verificacion
- Automático hoy: `verificar` real y baterías ejecutan código; `build_result` valida tipos; la compactación vibecoding no altera resúmenes ni exit codes.
- Manual/pendiente motor SEC: pruebas adversariales del agente y revisión de permisos de herramientas (SEC-AI).

## Documentos relacionados
- [UNIVERSALES/seguridad.md](seguridad.md)
- [SIVP.md](../SIVP.md)
- [VERIFICACION/SECURITY/catalogo.md](../VERIFICACION/SECURITY/catalogo.md)
