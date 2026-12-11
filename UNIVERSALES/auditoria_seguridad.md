# Auditoría y trazabilidad - NORMA-SEC-001

## Proposito
Poder reconstruir quién hizo qué, cuándo y con qué evidencia —sin que los
registros contengan los secretos que debían proteger.

## Requisitos
- SEC-AUD-001 (M): registro de operaciones relevantes para la seguridad.
- SEC-AUD-002 (M): accesos administrativos, cambios de permisos y operaciones sensibles registrados.
- SEC-AUD-003 (M): los registros nunca contienen contraseñas, tokens ni claves privadas.
- SEC-AUD-004 (M): registros protegidos frente a modificación/borrado no autorizados.
- SEC-AUD-005 (M): política de conservación y eliminación definida.
- SEC-AUD-006 (M): trazabilidad incidente → operación → evidencia.
- SEC-AUD-007 (R): registros append-only, encadenamiento criptográfico o equivalente cuando el riesgo lo exija.
- SEC-AUD-008 (M): detección de anomalías incompatibles con la política.
- SEC-AUD-009 (P): resultados de verificaciones y auditorías conservados.

## Verificacion
- Automático hoy: evidencias estructuradas v1 de cada acción (`norma` emite resumen, incidencias y evidencia por operación).
- Manual/pendiente motor SEC: revisión de integridad de logs y cadena de custodia (SEC-AUDIT).

## Documentos relacionados
- [UNIVERSALES/seguridad.md](seguridad.md)
- [PROCEDIMIENTOS/auditoria_seguridad.md](../PROCEDIMIENTOS/auditoria_seguridad.md)
- [VERIFICACION/SECURITY/catalogo.md](../VERIFICACION/SECURITY/catalogo.md)
