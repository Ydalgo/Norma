# Docker - Normas por tecnología

## Propósito

Definir convenciones idiomáticas de modularidad, reproducibilidad y seguridad
para imágenes y entornos basados en Docker.

## Estructura y modularidad idiomática

- **Builds multietapa (*multi-stage*):** separar etapa de compilación/instalación
  de la imagen final de ejecución para reducir tamaño y superficie de ataque.
- **Orden de capas eficiente:** copiar manifiestos de dependencias antes que el
  código fuente para aprovechar caché y mantener *builds* rápidos y reproducibles.
- **Separación de responsabilidades por contenedor:** un proceso/servicio
  principal por contenedor; no empaquetar bases de datos, colas y aplicación
  dentro de la misma imagen salvo justificación explícita.
- **Configuración externa:** inyectar configuración y secretos en tiempo de
  ejecución; nunca incrustar credenciales ni archivos `.env` en capas de imagen.
- **Entorno mínimo y sin privilegios:** fijar versiones base concretas (evitar
  `latest` sin control), usar `.dockerignore` y ejecutar como usuario no-root
  cuando la aplicación lo permita.

## Verificación

- Toda imagen se valida con `build` limpio y pruebas de integración o *smoke test*.
- Revisar que el archivo no exponga puertos ni volúmenes innecesarios.

## Antipatrones a evitar

- Imágenes monolíticas con herramientas de compilación, caché de paquetes y
  secretos residuales en producción.
- `Dockerfile` con pasos largos sin separación lógica ni `.dockerignore`.

## Documentos relacionados

- [UNIVERSALES/arquitectura.md](../UNIVERSALES/arquitectura.md)
- [UNIVERSALES/seguridad.md](../UNIVERSALES/seguridad.md)
- [ADR-0005-modularidad-idiomatica-por-lenguaje.md](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md)
