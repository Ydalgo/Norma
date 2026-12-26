# SQL (`DEV-LANG-SQL`) — Estándar técnico NORMA-DEV

- **Identificador:** `DEV-LANG-SQL`
- **Nivel:** Nivel 2 · Por lenguaje (complementa `DEV-CORE` en `UNIVERSALES/` y `NORMA-SEC-001`)
- **Base comunitaria:** Convenciones SQL normalizadas, SQLFluff
- **Estado:** Adoptada en `NORMA-DEV` (ver [NORMA_DEV.md](NORMA_DEV.md))

---

## `LANG-001` · Fundamentos

- **SQL-FUN-01** (`obligatoria`): Tratar el esquema de base de datos como un contrato versionado, declarativo y verificable que protege la integridad de los datos por sí mismo.
  - **Fuente:** [UNIVERSALES/datos.md](../UNIVERSALES/datos.md).

## `LANG-002` · Arquitectura

- **SQL-ARQ-01** (`obligatoria`): Separar esquema (DDL), migraciones versionadas, consultas de negocio (DML) y datos semilla/*fixtures*. No mezclar creación de tablas con lógica de consulta en un único script monolítico.
  - **Fuente:** [ADR-0005](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md).

## `LANG-003` · Sintaxis

- **SQL-SIN-01** (`recomendada`): Palabras clave en mayúsculas (`SELECT`, `FROM`, `WHERE`, `JOIN`), identificadores en `snake_case` y columnas explícitas en contratos estables (evitar `SELECT *`).
  - **Verificación:** `sqlfluff lint` (cuando esté configurado).

## `LANG-004` · Modularidad

- **SQL-MOD-01** (`obligatoria`): Cada migración aplica un cambio lógico atómico y numerado; encapsular consultas complejas reutilizables en vistas o CTEs legibles antes que repetir subconsultas anidadas.

## `LANG-005` · Reutilización

- **SQL-REU-01** (`recomendada`): Reutilizar vistas, índices y funciones estándar del motor SQL antes de duplicar lógica de filtrado o agregación en varios repositorios.

## `LANG-006` · Tipado

- **SQL-TIP-01** (`obligatoria`): Elegir tipos precisos y declarar restricciones en BD (`PRIMARY KEY`, `FOREIGN KEY`, `NOT NULL`, `UNIQUE`, `CHECK`) en lugar de confiar únicamente en validaciones de la aplicación.

## `LANG-007` · Errores

- **SQL-ERR-01** (`obligatoria`): Ejecutar operaciones multi-sentencia que deban ser atómicas dentro de transacciones explícitas con reversión (`ROLLBACK`) ante fallo.

## `LANG-008` · Seguridad

- **SQL-SEG-01** (`obligatoria`): Aplicar `NORMA-SEC-001`. Prohibida la concatenación directa de entrada externa en sentencias SQL; usar siempre consultas parametrizadas.
  - **Verificación:** `norma auditar seguridad` y revisión estática.
  - **Fuente:** [UNIVERSALES/desarrollo_seguro.md](../UNIVERSALES/desarrollo_seguro.md).

## `LANG-009` · Rendimiento

- **SQL-REN-01** (`recomendada`): Medir con `EXPLAIN` / `EXPLAIN ANALYZE` antes de crear índices especulativos; indexar claves foráneas y columnas de filtrado frecuente.

## `LANG-010` · Pruebas

- **SQL-PRU-01** (`obligatoria`): Toda migración exige prueba de datos sobre un esquema limpio y sobre un estado representativo previo.
  - **Fuente:** [UNIVERSALES/pruebas.md](../UNIVERSALES/pruebas.md).

## `LANG-011` · Dependencias

- **SQL-DEP-01** (`recomendada`): Documentar extensiones específicas del motor (p. ej. SQLite/PostgreSQL) y evitar acoplamiento no justificado a extensiones no portables.

## `LANG-012` · Documentación

- **SQL-DOC-01** (`recomendada`): Documentar el propósito de tablas sensibles, restricciones de negocio y migraciones destructivas.

## `LANG-013` · Calidad

- **SQL-CAL-01** (`obligatoria`): Ejecutar `sqlfluff` (cuando aplique), pruebas de migración y `norma auditar seguridad` en CI.

## `LANG-014` · Migración

- **SQL-MIG-01** (`obligatoria`): Las migraciones ya aplicadas en entornos compartidos son inmutables; todo ajuste posterior se realiza mediante una nueva migración y con estrategia de reversión o mitigación.

## Antipatrones a evitar

- Modificar el esquema desde rutas arbitrarias de la lógica de negocio.
- Concatenar parámetros en cadenas SQL.
- Reescribir migraciones históricas ya desplegadas.
- Usar `SELECT *` en contratos estables entre capas.

## Documentos relacionados

- [NORMA_DEV.md](NORMA_DEV.md)
- [UNIVERSALES/datos.md](../UNIVERSALES/datos.md)
- [UNIVERSALES/arquitectura.md](../UNIVERSALES/arquitectura.md)
- [ADR-0005-modularidad-idiomatica-por-lenguaje.md](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md)
