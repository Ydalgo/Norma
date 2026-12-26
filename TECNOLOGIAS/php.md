# PHP (`DEV-LANG-PHP`) — Estándar técnico NORMA-DEV

- **Identificador:** `DEV-LANG-PHP`
- **Nivel:** Nivel 2 · Por lenguaje (complementa `DEV-CORE` en `UNIVERSALES/` y `NORMA-SEC-001`)
- **Base comunitaria:** PSR-12, PSR-4
- **Estado:** Adoptada en `NORMA-DEV` (ver [NORMA_DEV.md](NORMA_DEV.md))

---

## `LANG-001` · Fundamentos

- **PHP-FUN-01** (`obligatoria`): Escribir PHP moderno con tipado estricto (`declare(strict_types=1);`), autocarga PSR-4 y separación clara entre lógica de negocio y presentación.
  - **Fuente:** PSR-12, PSR-4.

## `LANG-002` · Arquitectura

- **PHP-ARQ-01** (`obligatoria`): Separar controladores, servicios/dominio, repositorios y plantillas de vista; evitar scripts monolíticos que mezclen HTML, SQL y lógica de negocio.
  - **Fuente:** [ADR-0005](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md).

## `LANG-003` · Sintaxis

- **PHP-SIN-01** (`obligatoria`): Cumplir PSR-12: `PascalCase` para clases/interfaces/`enum`, `camelCase` para métodos y variables, `UPPER_SNAKE_CASE` para constantes.
  - **Verificación:** `php-cs-fixer`.

## `LANG-004` · Modularidad

- **PHP-MOD-01** (`obligatoria`): Una clase por archivo (PSR-4), dependencias inyectadas por constructor y evitar estado global (`$_SESSION`/`global`) dentro de servicios de dominio.

## `LANG-005` · Reutilización

- **PHP-REU-01** (`recomendada`): Reutilizar APIs nativas modernas de PHP y componentes estándar antes de duplicar utilidades.

## `LANG-006` · Tipado

- **PHP-TIP-01** (`obligatoria`): Activar `declare(strict_types=1);` y tipar parámetros, propiedades y valores de retorno en código nuevo.
  - **Verificación:** `phpstan`.

## `LANG-007` · Errores

- **PHP-ERR-01** (`obligatoria`): Usar excepciones tipadas sin ocultar fallos (`@` de supresión de errores o `catch` vacíos); nunca mostrar trazas internas en producción.

## `LANG-008` · Seguridad

- **PHP-SEG-01** (`obligatoria`): Aplicar `NORMA-SEC-001`. Consultas preparadas (PDO/ORM parametrizado), escape de salida en plantillas (prevenir XSS) y prohibidos `eval()`, `unserialize()` sobre entrada no confiable e `include` dinámico con rutas de usuario.
  - **Fuente:** [UNIVERSALES/desarrollo_seguro.md](../UNIVERSALES/desarrollo_seguro.md).

## `LANG-009` · Rendimiento

- **PHP-REN-01** (`recomendada`): Medir antes de optimizar; evitar consultas N+1 y operaciones bloqueantes innecesarias.

## `LANG-010` · Pruebas

- **PHP-PRU-01** (`obligatoria`): Incluir pruebas unitarias y de integración (PHPUnit/Pest) para cada módulo nuevo y flujos críticos.

## `LANG-011` · Dependencias

- **PHP-DEP-01** (`obligatoria`): Gestionar dependencias con Composer, versionar `composer.lock` y auditar vulnerabilidades (`composer audit`).

## `LANG-012` · Documentación

- **PHP-DOC-01** (`recomendada`): PHPDoc conciso solo para complementar información que el sistema de tipos no exprese (p. ej. tipos genéricos de arrays).

## `LANG-013` · Calidad

- **PHP-CAL-01** (`obligatoria`): Ejecutar `php-cs-fixer --dry-run`, `phpstan` y `phpunit` en CI.

## `LANG-014` · Migración

- **PHP-MIG-01** (`obligatoria`): Declarar la versión mínima de PHP en `composer.json` (`require.php`) y mantener compatibilidad con versiones soportadas activamente.

## Antipatrones a evitar

- Mezclar consultas SQL, lógica de negocio y HTML en un mismo archivo.
- Suprimir errores con `@` o usar `catch (\Throwable $e) {}`.
- `extract()`, `eval()` o `unserialize()` con entrada externa.
- Acceso directo a superglobales (`$_GET`, `$_POST`) dentro de la capa de dominio.

## Documentos relacionados

- [NORMA_DEV.md](NORMA_DEV.md)
- [ADR-0005-modularidad-idiomatica-por-lenguaje.md](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md)
