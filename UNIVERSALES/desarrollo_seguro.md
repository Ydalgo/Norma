# Desarrollo seguro - NORMA-SEC-001

## Proposito
El código se revisa y verifica antes de publicarse; la seguridad del
desarrollo no depende de la memoria del modelo ni del desarrollador.

## Requisitos
- SEC-DEV-001 (M): revisión y verificación de todo código antes de publicar.
- SEC-DEV-002 (M): análisis estático cuando exista soporte para la tecnología (lint en CI).
- SEC-DEV-003 (M): dependencias y vulnerabilidades conocidas comprobadas (SEC-SUP).
- SEC-DEV-004 (M): análisis de secretos antes de incorporar cambios (`auditar seguridad` bloqueante en CI cuando el proyecto lo configure).
- SEC-DEV-005 (M): rutas, ficheros, procesos y recursos protegidos (contención de rutas, sin shell con entrada externa).
- SEC-DEV-006 (M): sin inyección SQL/comandos/código/plantillas/consultas.
- SEC-DEV-007 (M): defensas frente a XSS, CSRF, SSRF, traversal, deserialización insegura y equivalentes.
- SEC-DEV-008 (M): límites de tamaño de entrada, memoria, concurrencia, tiempo y recursos.
- SEC-DEV-009 (M): errores y excepciones con gestión segura (sin filas de fuga internas ni secretos).
- SEC-DEV-010 (M): sin configuraciones inseguras por defecto (denegación por defecto).
- SEC-DEV-011 (C): pruebas dinámicas/de seguridad cuando haya interfaces expuestas.
- SEC-DEV-012 (R): pruebas de penetración independientes en entregas de alto riesgo o cambios sustanciales.

## Verificacion
- Automático hoy: suite del proyecto vía `verificar` real, `ruff check`, auditorías NORMA y escaneo de secretos en CI.
- Manual/pendiente motor SEC: revisión de seguridad por cambio, DAST/pentest según riesgo (SEC-DEV).

## Documentos relacionados
- [UNIVERSALES/seguridad.md](seguridad.md)
- [UNIVERSALES/codigo.md](codigo.md)
- [VERIFICACION/SECURITY/catalogo.md](../VERIFICACION/SECURITY/catalogo.md)
