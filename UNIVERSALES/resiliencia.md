# Resiliencia y continuidad - NORMA-SEC-001

## Proposito
Que perder datos o servicios sea un incidente recuperable, no terminal.

## Requisitos
- SEC-RES-001 (M): respaldo de la información relevante.
- SEC-RES-002 (M): copias protegidas frente a acceso, modificación y borrado no autorizados.
- SEC-RES-003 (M): integridad de las copias comprobada.
- SEC-RES-004 (M): pruebas de restauración realizadas (no basta «hay copia»).
- SEC-RES-005 (M): procedimientos ante corrupción, pérdida y compromiso.
- SEC-RES-006 (R): copias aisladas o inmutables cuando el riesgo lo justifique.
- SEC-RES-007 (P): RPO/RTO y continuidad documentados cuando apliquen.
- SEC-RES-008 (M): la recuperación no depende exclusivamente de un proveedor externo.

## Verificacion
- Automático hoy: en GTM, respaldo append-only con restauración probada por su suite (referencia de adopción).
- Manual/pendiente motor SEC: simulacro de restauración periódico y registro de evidencia (SEC-RES).

## Documentos relacionados
- [UNIVERSALES/seguridad.md](seguridad.md)
- [UNIVERSALES/independencia_operativa.md](independencia_operativa.md)
- [VERIFICACION/SECURITY/catalogo.md](../VERIFICACION/SECURITY/catalogo.md)
