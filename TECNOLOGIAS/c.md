# C (`DEV-LANG-C`) — Estándar técnico NORMA-DEV

- **Identificador:** `DEV-LANG-C`
- **Nivel:** Nivel 2 · Por lenguaje (complementa `DEV-CORE` en `UNIVERSALES/` y `NORMA-SEC-001`)
- **Base comunitaria:** SEI CERT C, estándar ISO C11/C17
- **Estado:** Adoptada en `NORMA-DEV` (ver [NORMA_DEV.md](NORMA_DEV.md))

---

## `LANG-001` · Fundamentos

- **C-FUN-01** (`obligatoria`): Escribir código determinista, sin comportamiento indefinido (*undefined behavior*), asumiendo control explícito de memoria, tamaños y límites.
  - **Fuente:** SEI CERT C.

## `LANG-002` · Arquitectura

- **C-ARQ-01** (`obligatoria`): Separar interfaz pública en cabeceras (`.h` con *include guards* o `#pragma once`) e implementación en `.c`; ocultar detalles internos con `static`.
  - **Fuente:** [ADR-0005](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md).

## `LANG-003` · Sintaxis

- **C-SIN-01** (`recomendada`): `snake_case` para funciones y variables, prefijo de módulo para evitar colisiones de símbolos globales y `UPPER_SNAKE_CASE` para macros y constantes.
  - **Verificación:** `clang-format` / `clang-tidy`.

## `LANG-004` · Modularidad

- **C-MOD-01** (`obligatoria`): Un módulo `.h/.c` representa una abstracción cohesiva (p. ej. usando punteros opacos cuando convenga encapsular la estructura interna). Evitar estado global mutable.

## `LANG-005` · Reutilización

- **C-REU-01** (`obligatoria`): Preferir funciones `static inline` sobre macros complejas y reutilizar la biblioteca estándar antes de reimplementar rutinas básicas.

## `LANG-006` · Tipado

- **C-TIP-01** (`obligatoria`): Usar enteros de tamaño fijo (`<stdint.h>`, `size_t`) en interfaces y formatos binarios, y `const` siempre que no se modifique el dato.

## `LANG-007` · Errores

- **C-ERR-01** (`obligatoria`): Comprobar siempre los códigos de retorno de funciones que pueden fallar (E/S, memoria, sistema) y liberar recursos de forma ordenada (p. ej. salida única con `goto cleanup;`).

## `LANG-008` · Seguridad

- **C-SEG-01** (`obligatoria`): Aplicar `NORMA-SEC-001`. Prohibidas funciones inseguras (`gets`, `strcpy`, `sprintf` sin límite); validar tamaños, desbordamientos de enteros y punteros `NULL`.
  - **Verificación:** `clang-tidy`, compilación con `-Wall -Wextra -Werror` y sanitizers (`ASan`/`UBSan`).
  - **Fuente:** [UNIVERSALES/desarrollo_seguro.md](../UNIVERSALES/desarrollo_seguro.md).

## `LANG-009` · Rendimiento

- **C-REN-01** (`recomendada`): Medir con perfiladores antes de optimizar; evitar copias grandes innecesarias y fugas de memoria verificando con `ASan` o `valgrind`.

## `LANG-010` · Pruebas

- **C-PRU-01** (`obligatoria`): Incluir pruebas unitarias para cada módulo (cubriendo límites, entradas inválidas y fallos de reserva) ejecutadas con sanitizers activos.

## `LANG-011` · Dependencias

- **C-DEP-01** (`obligatoria`): Minimizar bibliotecas externas, fijar versiones y verificar compatibilidad de licencias y superficie de ataque.

## `LANG-012` · Documentación

- **C-DOC-01** (`recomendada`): Documentar en la cabecera `.h` propiedad de memoria (*quién reserva y quién libera*), precondiciones, postcondiciones y códigos de error.

## `LANG-013` · Calidad

- **C-CAL-01** (`obligatoria`): Compilar con advertencias estrictas (`-Wall -Wextra -Wpedantic`), analizar con `clang-tidy` y ejecutar pruebas con `ASan`/`UBSan` en CI.

## `LANG-014` · Migración

- **C-MIG-01** (`obligatoria`): Fijar el estándar C en el sistema de compilación (p. ej. `-std=c17`) y evitar extensiones específicas del compilador salvo necesidad documentada.

## Antipatrones a evitar

- Ignorar el valor de retorno de `malloc`, `read`, `write` o funciones de E/S.
- Macros con efectos secundarios sobre argumentos evaluados más de una vez.
- Aritmética de punteros sin comprobación de límites.
- Exponer variables globales mutables en cabeceras públicas.

## Documentos relacionados

- [NORMA_DEV.md](NORMA_DEV.md)
- [TECNOLOGIAS/cpp.md](cpp.md)
- [ADR-0005-modularidad-idiomatica-por-lenguaje.md](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md)
