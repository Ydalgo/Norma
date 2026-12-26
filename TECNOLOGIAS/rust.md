# Rust (`DEV-LANG-RS`) — Estándar técnico NORMA-DEV

- **Identificador:** `DEV-LANG-RS`
- **Nivel:** Nivel 2 · Por lenguaje (complementa `DEV-CORE` en `UNIVERSALES/` y `NORMA-SEC-001`)
- **Base comunitaria:** Rust Style Guide, Rust API Guidelines, The Rust Programming Language
- **Estado:** Adoptada en `NORMA-DEV` (ver [NORMA_DEV.md](NORMA_DEV.md))

---

## `LANG-001` · Fundamentos

- **RS-FUN-01** (`obligatoria`): Aprovechar *ownership*, *borrowing* y el sistema de tipos para garantizar seguridad de memoria y concurrencia en compilación sin recurrir a `unsafe` salvo necesidad demostrada.
  - **Fuente:** Rust Style Guide, Rust API Guidelines.

## `LANG-002` · Arquitectura

- **RS-ARQ-01** (`obligatoria`): Separar `src/lib.rs` (lógica reutilizable y API pública) de `src/main.rs` (arranque, CLI y cableado). En proyectos grandes, dividir por *crates* cohesivos en un *workspace* de Cargo.
  - **Verificación:** revisión manual / `cargo check`.
  - **Fuente:** [ADR-0005](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md).

## `LANG-003` · Sintaxis

- **RS-SIN-01** (`obligatoria`): `snake_case` para módulos, funciones, variables y campos; `PascalCase` para `struct`, `enum` y `trait`; `UPPER_SNAKE_CASE` para constantes y estáticos.
  - **Verificación:** `cargo fmt --check` y `cargo clippy`.

## `LANG-004` · Modularidad

- **RS-MOD-01** (`obligatoria`): Organizar módulos con `mod` por responsabilidad cohesiva y mantener la visibilidad mínima necesaria (`pub(crate)` antes que `pub`).
  - **Verificación:** `cargo clippy` / revisión manual.
- **RS-MOD-02** (`recomendada`): Usar `trait` solo cuando exista polimorfismo real o necesidad de prueba/sustitución; evitar abstracciones genéricas prematuras.

## `LANG-005` · Reutilización

- **RS-REU-01** (`obligatoria`): Reutilizar la biblioteca estándar y los *traits* idiomáticos (`From`, `Into`, `TryFrom`, `Default`, `Display`, `Iterator`) antes de crear utilidades propias.
  - **Verificación:** `cargo clippy`.

## `LANG-006` · Tipado

- **RS-TIP-01** (`obligatoria`): Modelar estados válidos con `enum` y *newtypes* en lugar de combinaciones ambiguas de booleanos o primitivos sin contexto.
  - **Verificación:** revisión manual.

## `LANG-007` · Errores

- **RS-ERR-01** (`obligatoria`): Usar `Result<T, E>` y el operador `?` para errores recuperables; prohibido `unwrap()` / `expect()` en rutas de producción salvo invariantes demostrables y documentados.
  - **Ejemplo:** `✓` `let cfg = cargar_config()?;` · `✗` `cargar_config().unwrap()`.
  - **Verificación:** `cargo clippy` (`unwrap_used`, `expect_used`).

## `LANG-008` · Seguridad

- **RS-SEG-01** (`obligatoria`): Aplicar `NORMA-SEC-001`. Todo bloque `unsafe` exige un comentario `// SAFETY:` explicando el invariante garantizado y pruebas específicas; minimizar su alcance.
  - **Verificación:** `norma auditar seguridad` y `cargo clippy` (`undocumented_unsafe_blocks`).
  - **Fuente:** [UNIVERSALES/desarrollo_seguro.md](../UNIVERSALES/desarrollo_seguro.md).

## `LANG-009` · Rendimiento

- **RS-REN-01** (`recomendada`): Medir antes de optimizar; preferir préstamos (`&str`, `&[T]`) frente a clonaciones innecesarias (`.clone()`), sin complicar firmas con *lifetimes* artificiales cuando el coste sea despreciable.
  - **Verificación:** `cargo bench` / perfiles cuando aplique.

## `LANG-010` · Pruebas

- **RS-PRU-01** (`obligatoria`): Incluir pruebas unitarias (`#[cfg(test)]`) para lógica interna y pruebas de integración en `tests/` para la API pública.
  - **Verificación:** `cargo test`.
  - **Fuente:** [UNIVERSALES/pruebas.md](../UNIVERSALES/pruebas.md).

## `LANG-011` · Dependencias

- **RS-DEP-01** (`obligatoria`): Minimizar *crates* externos, auditar licencias y vulnerabilidades (`Cargo.lock` versionado) y desactivar *features* no usadas.
  - **Verificación:** `norma auditar seguridad` / `cargo audit` (si está instalado).
  - **Fuente:** [UNIVERSALES/cadena_suministro.md](../UNIVERSALES/cadena_suministro.md).

## `LANG-012` · Documentación

- **RS-DOC-01** (`recomendada`): Documentar ítems públicos con `///` incluyendo secciones `# Errors`, `# Panics` y `# Safety` cuando correspondan.
  - **Verificación:** `cargo doc --no-deps`.

## `LANG-013` · Calidad

- **RS-CAL-01** (`obligatoria`): Ejecutar en local y en CI:
  - Formato: `cargo fmt --check`
  - Análisis estático: `cargo clippy --all-targets -- -D warnings`
  - Pruebas: `cargo test`
  - Controles normativos: `norma verificar`, `norma auditar seguridad`, `norma auditar documentacion`

## `LANG-014` · Migración

- **RS-MIG-01** (`obligatoria`): Declarar `edition` y `rust-version` (MSRV) en `Cargo.toml` y planificar cambios de *edition* con `cargo fix --edition`.
  - **Verificación:** compilación en la MSRV declarada en CI.

## Antipatrones a evitar

- `unwrap()`/`expect()` dispersos en código de producción.
- `.clone()` sistemático para evitar pensar el diseño de *ownership*.
- Bloques `unsafe` sin justificación `// SAFETY:`.
- Poner toda la aplicación dentro de `src/main.rs`.

## Documentos relacionados

- [NORMA_DEV.md](NORMA_DEV.md)
- [UNIVERSALES/arquitectura_modular.md](../UNIVERSALES/arquitectura_modular.md)
- [ADR-0005-modularidad-idiomatica-por-lenguaje.md](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md)
