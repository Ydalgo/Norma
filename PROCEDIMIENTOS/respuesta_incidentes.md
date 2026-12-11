# Respuesta ante incidentes - Procedimiento

## Proposito
Contener, erradicar y aprender de los incidentes de seguridad (SEC-INC).

## Pasos
1. **Identificar y clasificar** el incidente y su alcance.
2. **Contener.** Aislar lo afectado; revocar credenciales, claves, sesiones y
   permisos comprometidos (SEC-INC-004).
3. **Preservar evidencias** para el analisis (registros sin secretos, SEC-AUD).
4. **Erradicar y recuperar** verificando integridad de datos y copias.
5. **Analisis posterior:** causa raiz, medidas correctoras con responsable y
   plazo, y actualizacion de normas/tests que lo habrian detectado.

## Reglas
- La recuperacion no depende de un unico proveedor externo (SEC-RES-008).
- Toda accion del agente durante el incidente queda registrada (SEC-AI-008).

## Documentos relacionados
- [UNIVERSALES/seguridad.md](../UNIVERSALES/seguridad.md)
- [UNIVERSALES/resiliencia.md](../UNIVERSALES/resiliencia.md)
- [Gestion de vulnerabilidades](gestion_vulnerabilidades.md)
