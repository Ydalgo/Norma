# Java (`DEV-LANG-JAVA`) — Estándar técnico NORMA-DEV

- **Identificador:** `DEV-LANG-JAVA`
- **Nivel:** Nivel 2 · Por lenguaje (complementa `DEV-CORE` en `UNIVERSALES/` y `NORMA-SEC-001`)
- **Base comunitaria:** Google Java Style Guide
- **Estado:** Adoptada en `NORMA-DEV` (ver [NORMA_DEV.md](NORMA_DEV.md))

---

## `LANG-001` · Fundamentos

- **JAVA-FUN-01** (`obligatoria`): Favorecer simplicidad, inmutabilidad cuando aporte claridad y APIs explícitas sobre jerarquías de herencia innecesarias.
  - **Fuente:** Google Java Style Guide.

## `LANG-002` · Arquitectura

- **JAVA-ARQ-01** (`obligatoria`): Organizar paquetes por dominio/capacidad manteniendo separadas las capas de entrada, dominio y persistencia, sin dependencias circulares.
  - **Fuente:** [ADR-0005](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md).

## `LANG-003` · Sintaxis

- **JAVA-SIN-01** (`obligatoria`): `PascalCase` para clases/interfaces/`record`, `camelCase` para métodos y variables, `UPPER_SNAKE_CASE` para constantes `static final` y paquetes en minúsculas.
  - **Verificación:** Checkstyle.

## `LANG-004` · Modularidad

- **JAVA-MOD-01** (`obligatoria`): Clases cohesivas y pequeñas, visibilidad mínima (paquete-privado antes que `public`) e inyección por constructor en lugar de estado estático mutable.

## `LANG-005` · Reutilización

- **JAVA-REU-01** (`recomendada`): Reutilizar la biblioteca estándar de Java (colecciones, `Optional`, `Stream`, `java.time`) antes de duplicar utilidades o añadir dependencias pesadas.

## `LANG-006` · Tipado

- **JAVA-TIP-01** (`obligatoria`): Evitar tipos crudos (*raw types*), usar `record` para DTOs inmutables y validar argumentos en fronteras públicas.

## `LANG-007` · Errores

- **JAVA-ERR-01** (`obligatoria`): Capturar excepciones específicas preservando la causa (`new MiException(msg, cause)`). Prohibido `catch` vacío o devolver `null` silencioso donde corresponda `Optional` o excepción.

## `LANG-008` · Seguridad

- **JAVA-SEG-01** (`obligatoria`): Aplicar `NORMA-SEC-001`. Consultas parametrizadas (`PreparedStatement`), deshabilitar entidades externas XML (XXE) y evitar deserialización Java insegura sobre entradas no confiables.
  - **Verificación:** SpotBugs / `norma auditar seguridad`.
  - **Fuente:** [UNIVERSALES/desarrollo_seguro.md](../UNIVERSALES/desarrollo_seguro.md).

## `LANG-009` · Rendimiento

- **JAVA-REN-01** (`recomendada`): Medir antes de optimizar; cerrar recursos con `try-with-resources` y elegir estructuras de colección adecuadas al patrón de acceso.

## `LANG-010` · Pruebas

- **JAVA-PRU-01** (`obligatoria`): Pruebas unitarias y de integración (JUnit 5) para cada módulo nuevo y flujos de riesgo.

## `LANG-011` · Dependencias

- **JAVA-DEP-01** (`obligatoria`): Fijar versiones reproducibles en Maven/Gradle, minimizar dependencias transitivas y revisar vulnerabilidades conocidas.

## `LANG-012` · Documentación

- **JAVA-DOC-01** (`recomendada`): Javadoc conciso en APIs públicas explicando contratos, parámetros y excepciones relevantes.

## `LANG-013` · Calidad

- **JAVA-CAL-01** (`obligatoria`): Ejecutar Checkstyle, SpotBugs y la suite JUnit en CI.

## `LANG-014` · Migración

- **JAVA-MIG-01** (`obligatoria`): Fijar versión LTS de Java en la configuración de build y retirar APIs `@Deprecated` de forma planificada.

## Antipatrones a evitar

- Clases `*Utils` o `*Manager` cajón de sastre.
- Ignorar excepciones o capturar `Throwable`/`Exception` genéricos sin razón.
- Recursos E/S o conexiones sin `try-with-resources`.
- Ciclos de dependencia entre paquetes.

## Documentos relacionados

- [NORMA_DEV.md](NORMA_DEV.md)
- [ADR-0005-modularidad-idiomatica-por-lenguaje.md](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md)
