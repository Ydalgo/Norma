# Protección de datos y privacidad - NORMA-SEC-001

## Proposito
Datos mínimos, cifrados y autorizados en todo su ciclo de vida, sin fugas en
registros ni residuos en temporales.

## Requisitos
- SEC-DAT-001 (M): recopilar solo los datos necesarios para la finalidad.
- SEC-DAT-002 (M): datos confidenciales cifrados en reposo y en tránsito (SEC-CRY).
- SEC-DAT-003 (M): nada sensible en registros, errores, métricas ni trazas.
- SEC-DAT-004 (M): validar toda entrada de fuentes no confiables.
- SEC-DAT-005/006 (M): proteger importación/exportación/sincronización/eliminación bajo autorización.
- SEC-DAT-007 (M): proteger temporales, cachés, volcados y archivos de intercambio con datos sensibles.
- SEC-DAT-008 (C): anonimización/seudonimización cuando corresponda.
- SEC-DAT-009 (P): documentar finalidades, conservación, eliminación y acceso.
- SEC-DAT-010 (M): el borrado cubre réplicas, copias, índices, cachés y soportes secundarios.

## Verificacion
- Automático hoy: `auditar seguridad` (secretos en texto, HTTP plano) y redacción de coincidencias.
- Manual/pendiente motor SEC: revisión de logs/trazas, prueba de borrado completo, minimización (SEC-DATA).

## Documentos relacionados
- [UNIVERSALES/seguridad.md](seguridad.md)
- [UNIVERSALES/criptografia.md](criptografia.md)
- [VERIFICACION/SECURITY/catalogo.md](../VERIFICACION/SECURITY/catalogo.md)
