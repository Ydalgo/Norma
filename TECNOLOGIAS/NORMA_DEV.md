# NORMA-DEV — Familia de estándares técnicos de desarrollo

## Propósito

Separar los principios **universales** de ingeniería de software de las reglas
que dependen de cada **lenguaje** o **ecosistema**, evitando reinventar
convenciones consolidadas y sin duplicar lo que ya cubren `UNIVERSALES/` y
`NORMA-SEC-001`.

## 1. Arquitectura en tres niveles

| Nivel | Identificador | Alcance | Ubicación en NORMA |
|---|---|---|---|
| **Nivel 1 · Universal** | `DEV-CORE` | Principios aplicables a cualquier lenguaje (arquitectura, modularidad, SOLID, DRY, KISS, YAGNI, pruebas, documentación, errores, rendimiento, dependencias) | `UNIVERSALES/` (`arquitectura.md`, `arquitectura_modular.md`, `codigo.md`, `pruebas.md`, `documentacion.md`, `datos.md`) |
| **Nivel 2 · Por lenguaje** | `DEV-LANG-<COD>` | Convenciones idiomáticas, estructura, tipado, errores, pruebas y herramientas de cada lenguaje | `TECNOLOGIAS/<lenguaje>.md` (una ficha modular con bloques `LANG-001`..`LANG-014`) |
| **Nivel 3 · Por ecosistema** | `DEV-FWK-<COD>` | Frameworks, bibliotecas y entornos específicos (p. ej. React, FastAPI, Django) | Reservado en `TECNOLOGIAS/frameworks/` cuando un proyecto lo requiera |
| **Transversal · Herramientas** | `DEV-TOOL` | Mapeo de formateadores, *linters*, verificadores de tipos y analizadores estáticos | Declarado en cada ficha `DEV-LANG-<COD>` (`LANG-013`) |
| **Transversal · Seguridad** | `NORMA-SEC-001` | Requisitos de desarrollo seguro, cadena de suministro, criptografía y privacidad | Reutilizado sin duplicar (`UNIVERSALES/desarrollo_seguro.md`, `UNIVERSALES/cadena_suministro.md`, `VERIFICACION/SECURITY/catalogo.md`) |

**Resolución prevista por proyecto (ejemplo):**

- Proyecto Python → `DEV-CORE` + `DEV-LANG-PY` + `NORMA-SEC-001`
- Proyecto Rust → `DEV-CORE` + `DEV-LANG-RS` + `NORMA-SEC-001`
- Proyecto TypeScript + React → `DEV-CORE` + `DEV-LANG-TS` + `DEV-FWK-REACT` + `NORMA-SEC-001`

> **Estado de implementación:** las fichas documentales definen el criterio
> normativo. Los controles automáticos ejecutables actualmente por CLI/MCP se
> encuentran en `norma auditar arquitectura`, `norma auditar seguridad`,
> `norma auditar documentacion` y `norma auditar codigo`. Además,
> `norma contexto` selecciona automáticamente las fichas
> `TECNOLOGIAS/<lenguaje>.md` correspondientes a las extensiones de archivo
> detectadas en los cambios de Git.

## 2. Bases comunitarias de referencia

NORMA-DEV adopta los estándares consolidados de cada comunidad y los amplía
solo donde aportan rigor estructural o verificabilidad:

| Lenguaje | Código | Base recomendada | Herramientas de referencia |
|---|---|---|---|
| Python | `PY` | PEP 8, PEP 257 | `ruff`, `mypy`, `pytest` |
| JavaScript | `JS` | Google JavaScript Style Guide | `eslint`, `prettier` |
| TypeScript | `TS` | Google TypeScript Style Guide | `eslint`, `tsc` |
| Java | `JAVA` | Google Java Style | `checkstyle`, `spotbugs` |
| C | `C` | SEI CERT C | `clang-tidy` |
| C++ | `CPP` | C++ Core Guidelines | `clang-tidy` |
| C# | `CS` | Microsoft .NET Guidelines | Roslyn, StyleCop |
| Rust | `RS` | Rust Style Guide | `clippy`, `rustfmt` |
| Go | `GO` | Effective Go | `go vet`, `staticcheck` |
| PHP | `PHP` | PSR-12 | `phpstan`, `php-cs-fixer` |
| SQL | `SQL` | Convenciones SQL normalizadas | `sqlfluff` |
| HTML | `HTML` | WHATWG HTML Living Standard | Nu HTML Checker |
| CSS | `CSS` | Google HTML/CSS Style Guide | `stylelint` |
| Shell | `SH` | Google Shell Style Guide | `shellcheck` |

## 3. Orden de adopción recomendado

No se desarrollan veinte lenguajes en paralelo. El orden de referencia es:

1. **Python (`DEV-LANG-PY`)** — *completado en [python.md](python.md)*
2. **TypeScript (`DEV-LANG-TS`)** — *completado en [typescript.md](typescript.md)*
3. **JavaScript (`DEV-LANG-JS`)** — *completado en [javascript.md](javascript.md)*
4. **Rust (`DEV-LANG-RS`)** — *completado en [rust.md](rust.md)*
5. **C (`DEV-LANG-C`) y C++ (`DEV-LANG-CPP`)** — *completados en [c.md](c.md) y [cpp.md](cpp.md)*
6. **C# (`DEV-LANG-CS`)** — *completado en [csharp.md](csharp.md)*
7. **Java (`DEV-LANG-JAVA`)** — *completado en [java.md](java.md)*
8. **Go (`DEV-LANG-GO`)** — *completado en [go.md](go.md)*
9. **SQL (`DEV-LANG-SQL`)** — *completado en [sql.md](sql.md)*
10. **PHP (`DEV-LANG-PHP`)** — *completado en [php.md](php.md)*

Además, **HTML (`DEV-LANG-HTML`)**, **CSS (`DEV-LANG-CSS`)** y **Shell (`DEV-LANG-SH`)** ya siguen la plantilla `LANG-001`..`LANG-014` en [html.md](html.md), [css.md](css.md) y [shell.md](shell.md).

## 4. Plantilla canónica de ficha (`LANG-001`..`LANG-014`)

Cada lenguaje se mantiene en **un único archivo estructurado**
(`TECNOLOGIAS/<lenguaje>.md`) para preservar legibilidad, versionado y bajo
consumo de contexto. Incluye estos 14 bloques:

| ID | Sección | Qué define |
|---|---|---|
| `LANG-001` | Fundamentos | Filosofía, principios y alcance del lenguaje |
| `LANG-002` | Arquitectura | Organización de paquetes/módulos y capas |
| `LANG-003` | Sintaxis | Estilo, nomenclatura y convenciones de escritura |
| `LANG-004` | Modularidad | Funciones, clases, interfaces, cohesión y acoplamiento |
| `LANG-005` | Reutilización | Bibliotecas estándar, utilidades y abstracciones razonadas |
| `LANG-006` | Tipado | Tipos, contratos, validaciones y fronteras |
| `LANG-007` | Errores | Excepciones, errores explícitos y recuperación |
| `LANG-008` | Seguridad | Programación defensiva específica del lenguaje (enlaza `NORMA-SEC-001`) |
| `LANG-009` | Rendimiento | Memoria, concurrencia y optimización basada en medición |
| `LANG-010` | Pruebas | Unitarias, integración y cobertura basada en riesgos |
| `LANG-011` | Dependencias | Gestión, versiones y cadena de suministro |
| `LANG-012` | Documentación | Comentarios, docstrings, API y decisiones |
| `LANG-013` | Calidad | Formateadores, analizadores estáticos y CI |
| `LANG-014` | Migración | Compatibilidad de versiones y evolución controlada |

### Esquema recomendado por regla

Cada regla clave dentro de un bloque debe indicar:

- **ID:** único (p. ej. `PY-MOD-01`).
- **Criticidad:** `obligatoria` | `recomendada` | `revisión`.
- **Justificación:** por qué evita caos, errores o acoplamiento.
- **Ejemplo:** contraste breve correcto (`✓`) e incorrecto (`✗`).
- **Verificación:** herramienta automática exacta o `revisión manual`.
- **Excepciones:** cuándo y cómo puede justificarse una excepción.
- **Fuente:** referencia a la guía comunitaria o ADR aplicable.

## Documentos relacionados

- [INDICE.md](../INDICE.md)
- [UNIVERSALES/arquitectura_modular.md](../UNIVERSALES/arquitectura_modular.md)
- [ADR-0005-modularidad-idiomatica-por-lenguaje.md](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md)
- [python.md](python.md)
