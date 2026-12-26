# C++ (`DEV-LANG-CPP`) — Estándar técnico NORMA-DEV

- **Identificador:** `DEV-LANG-CPP`
- **Nivel:** Nivel 2 · Por lenguaje (complementa `DEV-CORE` en `UNIVERSALES/` y `NORMA-SEC-001`)
- **Base comunitaria:** C++ Core Guidelines, estándar ISO C++17/C++20
- **Estado:** Adoptada en `NORMA-DEV` (ver [NORMA_DEV.md](NORMA_DEV.md))

---

## `LANG-001` · Fundamentos

- **CPP-FUN-01** (`obligatoria`): Aplicar C++ moderno (RAII, seguridad de tipos y semántica de valor) en lugar de "C con clases".
  - **Fuente:** C++ Core Guidelines.

## `LANG-002` · Arquitectura

- **CPP-ARQ-01** (`obligatoria`): Separar declaraciones (`.hpp`/`.h`) e implementaciones (`.cpp`), usar `namespace` propios y evitar `using namespace` en cabeceras.
  - **Fuente:** [ADR-0005](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md).

## `LANG-003` · Sintaxis

- **CPP-SIN-01** (`recomendada`): Mantener una convención de nomenclatura coherente en todo el proyecto, usar `const`/`constexpr` por defecto y evitar conversiones implícitas peligrosas (`explicit` en constructores de un argumento).
  - **Verificación:** `clang-format` / `clang-tidy`.

## `LANG-004` · Modularidad

- **CPP-MOD-01** (`obligatoria`): Diseñar clases pequeñas con invariantes claros y aplicar la Regla de Cero (delegar la gestión de recursos a tipos RAII estándar antes que escribir destructores manuales).

## `LANG-005` · Reutilización

- **CPP-REU-01** (`obligatoria`): Preferir la STL (`std::vector`, `std::string`, `std::span`, `std::optional`, algoritmos) antes de implementar estructuras o punteros crudos propios.

## `LANG-006` · Tipado

- **CPP-TIP-01** (`obligatoria`): Prohibir `new`/`delete` manuales en lógica de aplicación; usar `std::unique_ptr`, `std::shared_ptr` solo cuando exista propiedad compartida real y referencias cuando no pueda ser nulo.

## `LANG-007` · Errores

- **CPP-ERR-01** (`obligatoria`): Usar una estrategia consistente (excepciones o tipos de resultado explícitos) sin mezclarla arbitrariamente en la misma capa; no capturar `catch (...)` para ocultar fallos.

## `LANG-008` · Seguridad

- **CPP-SEG-01** (`obligatoria`): Aplicar `NORMA-SEC-001`. Evitar *casts* estilo C, aritmética de punteros crudos, *dangling references* y accesos sin comprobación de límites.
  - **Verificación:** `clang-tidy` y sanitizers (`ASan`/`UBSan`/`TSan`).
  - **Fuente:** [UNIVERSALES/desarrollo_seguro.md](../UNIVERSALES/desarrollo_seguro.md).

## `LANG-009` · Rendimiento

- **CPP-REN-01** (`recomendada`): Medir antes de optimizar; preferir pasar objetos no triviales por `const&` o vista (`std::string_view`, `std::span`) y evitar copias innecesarias.

## `LANG-010` · Pruebas

- **CPP-PRU-01** (`obligatoria`): Incluir pruebas unitarias y de integración para cada módulo (p. ej. GoogleTest/Catch2) ejecutadas con sanitizers en CI.

## `LANG-011` · Dependencias

- **CPP-DEP-01** (`obligatoria`): Minimizar dependencias externas, fijar versiones (CMake/gestor reproducible) y revisar licencias y seguridad.

## `LANG-012` · Documentación

- **CPP-DOC-01** (`recomendada`): Documentar invariantes, propiedad de recursos y seguridad en hilos (*thread-safety*) en las cabeceras públicas.

## `LANG-013` · Calidad

- **CPP-CAL-01** (`obligatoria`): Compilar con `-Wall -Wextra -Werror`, ejecutar `clang-tidy`, `clang-format --dry-run` y pruebas con sanitizers en CI.

## `LANG-014` · Migración

- **CPP-MIG-01** (`obligatoria`): Fijar el estándar C++ en `CMakeLists.txt` (p. ej. `cxx_std_20`) y migrar APIs obsoletas de forma gradual con pruebas de regresión.

## Antipatrones a evitar

- `new`/`delete` manuales dispersos por la lógica de negocio.
- `using namespace std;` en archivos de cabecera.
- *Casts* estilo C (`(Tipo)valor`).
- Herencia profunda cuando composición o plantillas simples bastan.

## Documentos relacionados

- [NORMA_DEV.md](NORMA_DEV.md)
- [TECNOLOGIAS/c.md](c.md)
- [ADR-0005-modularidad-idiomatica-por-lenguaje.md](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md)
