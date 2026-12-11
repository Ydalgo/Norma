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
- DATOS, DESPLIEGUE, INTEGRACION, RENDIMIENTO, CUMPLIMIENTO: registradas pero aun no implementadas (error BAT-001 explicito).

## Documentos relacionados
- [SIVP.md](../SIVP.md)