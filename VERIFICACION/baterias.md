# Batterias - Verificacion

## Proposito
Baterias predefinidas de verificacion.

## Contenido
Cada batería resuelve a checks ejecutables por código (sin interpretación
del modelo). `verificar` ejecuta el análisis de cambios más los comandos de
`verificar.comandos` de `.norma/config.json` cuando están configurados.

- RAPIDAS: `verificar`.
- CAMBIOS: `verificar`.
- CODIGO: `verificar`.
- SEGURIDAD: auditoria de seguridad.
- DOCUMENTACION: auditoria documental.
- COMPLETAS / PUBLICACION: `verificar` + auditoria documental + auditoria de seguridad (fusionadas; tipo `pruebas`).
- REGRESION / FUNCIONALES: `verificar`.
- DATOS, DESPLIEGUE, INTEGRACION, RENDIMIENTO, CUMPLIMIENTO: ejecutables por configuracion. Cada proyecto declara sus comandos en `.norma/config.json` (`baterias.<NOMBRE>.comandos`, lista sin shell; `timeout` opcional) y el ejecutor generico los corre y los suma al resultado (incidencias BAT-011..014). Sin comandos declarados se reportan como no implementadas (BAT-001).

## Documentos relacionados
- [SIVP.md](../SIVP.md)