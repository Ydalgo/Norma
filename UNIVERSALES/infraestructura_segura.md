# Infraestructura segura - NORMA-SEC-001

## Proposito
Ejecución con privilegios mínimos, superficies cerradas por defecto y
entornos separados.

## Requisitos
- SEC-INF-001/008 (M): privilegios mínimos; nada de administración innecesaria.
- SEC-INF-002 (M): eliminar servicios, puertos, cuentas y componentes innecesarios.
- SEC-INF-003 (M): configuración segura por defecto.
- SEC-INF-004 (M): separar desarrollo, pruebas y producción.
- SEC-INF-005 (M): configuración y secretos protegidos (fuera del repo o cifrados).
- SEC-INF-006 (C): contenedores/VMs/entornos aislados con límites y permisos explícitos.
- SEC-INF-007 (M): actualización y corrección de vulnerabilidades de la plataforma.
- SEC-INF-009 (R): aislamiento adicional para componentes de riesgo elevado.
- SEC-INF-010 (P): inventario de activos y configuraciones relevantes.

## Verificacion
- Automático hoy: nada de privilegios en el código de NORMA (sin ejecución con elevación); configuración segura de la plantilla de CI.
- Manual/pendiente motor SEC: revisión de superficie (puertos/servicios), separación de entornos (SEC-INFRA).

## Documentos relacionados
- [UNIVERSALES/seguridad.md](seguridad.md)
- [UNIVERSALES/repositorio.md](repositorio.md)
- [VERIFICACION/SECURITY/catalogo.md](../VERIFICACION/SECURITY/catalogo.md)
