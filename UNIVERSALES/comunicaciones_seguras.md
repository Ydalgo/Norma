# Comunicaciones seguras - NORMA-SEC-001

## Proposito
Confidencialidad, autenticidad y disponibilidad de las comunicaciones,
también por red interna (no se confía en el perímetro).

## Requisitos
- SEC-NET-001 (M): comunicaciones confidenciales con protocolos seguros.
- SEC-NET-002 (M): prohibidos protocolos obsoletos/inseguros (ver SEC-CRY).
- SEC-NET-003 (M): certificados y cadenas de confianza validados.
- SEC-NET-004 (M): APIs protegidas frente a acceso no autorizado y abuso de recursos.
- SEC-NET-005 (M): límites de conexiones, peticiones, tamaños y timeouts.
- SEC-NET-006 (C): segmentación de red/servicios según exposición y sensibilidad.
- SEC-NET-007 (M): no confiar en una red solo por ser «interna».
- SEC-NET-008 (R): híbridos postcuánticos cuando haya soporte interoperable apropiado.
- SEC-NET-009 (M): sin fugas por DNS, cabeceras, metadatos ni mensajes de error.

## Verificacion
- Automático hoy: `auditar seguridad` detecta HTTP plano en configuración.
- Manual/pendiente motor SEC: revisión TLS/certificados, límites y segmentación (SEC-NET).

## Documentos relacionados
- [UNIVERSALES/seguridad.md](seguridad.md)
- [UNIVERSALES/criptografia.md](criptografia.md)
- [VERIFICACION/SECURITY/catalogo.md](../VERIFICACION/SECURITY/catalogo.md)
