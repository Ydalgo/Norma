# Independencia operativa (offline) - NORMA-SEC-001

## Proposito
Autonomía completa de seguridad sin Internet: perder conectividad no puede
derribar la autenticación, el cifrado ni la auditoría del proyecto.

## Requisitos
- SEC-OFF-001 (M): las funciones esenciales de seguridad operan sin proveedores externos obligatorios.
- SEC-OFF-002 (M): alternativas autónomas para autenticación local, autorización, cifrado, secretos, auditoría y recuperación.
- SEC-OFF-003 (M): los controles no se desactivan por falta de conectividad.
- SEC-OFF-004 (M): inteligencia/firmas/vulnerabilidades descargables se verifican y se usan en local.
- SEC-OFF-005 (M): instalación y configuración sin servicios externos obligatorios.
- SEC-OFF-006 (P): documentar qué pierde actualidad/capacidad durante periodos prolongados sin conexión.
- SEC-OFF-007 (M): sin telemetría innecesaria; toda comunicación externa justificada y documentada.

## Verificacion
- Automático hoy: la herramienta NORMA es stdlib-only y opera offline (auditorías, verificar, baterías sin red).
- Manual/pendiente motor SEC: prueba de funcionamiento sin conexión (SEC-OFFLINE).

## Documentos relacionados
- [UNIVERSALES/seguridad.md](seguridad.md)
- [UNIVERSALES/resiliencia.md](resiliencia.md)
- [VERIFICACION/SECURITY/catalogo.md](../VERIFICACION/SECURITY/catalogo.md)
