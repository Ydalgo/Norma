# Shell (`DEV-LANG-SH`) — Estándar técnico NORMA-DEV

- **Identificador:** `DEV-LANG-SH`
- **Nivel:** Nivel 2 · Por lenguaje (complementa `DEV-CORE` en `UNIVERSALES/` y `NORMA-SEC-001`)
- **Base comunitaria:** Google Shell Style Guide, POSIX / Bash
- **Estado:** Adoptada en `NORMA-DEV` (ver [NORMA_DEV.md](NORMA_DEV.md))

---

## `LANG-001` · Fundamentos

- **SH-FUN-01** (`obligatoria`): Usar Shell para orquestación sencilla de comandos y automatización ligera; cuando la lógica supere operaciones lineales o necesite estructuras de datos complejas, migrar a Python u otro lenguaje de propósito general.
  - **Fuente:** Google Shell Style Guide.

## `LANG-002` · Arquitectura

- **SH-ARQ-01** (`obligatoria`): Declarar explícitamente el intérprete en el *shebang* (`#!/usr/bin/env bash` o `#!/bin/sh`), agrupar la lógica en funciones cohesivas y cerrar con una llamada clara a `main "$@"`.
  - **Fuente:** [ADR-0005](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md).

## `LANG-003` · Sintaxis

- **SH-SIN-01** (`obligatoria`): Entrecomillar siempre las expansiones de variables (`"$var"`, `"${arr[@]}"`) y usar `snake_case` para funciones y variables locales, `UPPER_SNAKE_CASE` para constantes y variables de entorno.
  - **Verificación:** `shellcheck`.

## `LANG-004` · Modularidad

- **SH-MOD-01** (`obligatoria`): Declarar variables dentro de funciones como `local` para no contaminar el ámbito global y mantener cada función con un único propósito claro.

## `LANG-005` · Reutilización

- **SH-REU-01** (`recomendada`): Extraer utilidades comunes solo si varios scripts las comparten de forma real y cargarlas con rutas resueltas explícitamente (no relativas al *cwd* impredecible).

## `LANG-006` · Tipado

- **SH-TIP-01** (`obligatoria`): Validar argumentos posicionales, variables requeridas (`"${VAR:?mensaje}"`) y existencia de archivos/comandos antes de operar sobre ellos.

## `LANG-007` · Errores

- **SH-ERR-01** (`obligatoria`): En scripts Bash, iniciar con `set -euo pipefail` (salvo excepción justificada) y enviar mensajes de error a `stderr` (`>&2`) devolviendo códigos de salida distintos de cero ante fallo.
  - **Ejemplo:** `✓` `echo "error: falta ruta" >&2; exit 1` · `✗` ignorar fallos y terminar con código `0`.
  - **Verificación:** `shellcheck` / revisión manual.

## `LANG-008` · Seguridad

- **SH-SEG-01** (`obligatoria`): Aplicar `NORMA-SEC-001`. Prohibido `eval` con entrada externa, `rm -rf "$VAR"` sin validar que no esté vacío, y credenciales incrustadas o impresas en trazas (`set -x` con secretos).
  - **Verificación:** `shellcheck` y `norma auditar seguridad`.
  - **Fuente:** [UNIVERSALES/desarrollo_seguro.md](../UNIVERSALES/desarrollo_seguro.md).

## `LANG-009` · Rendimiento

- **SH-REN-01** (`recomendada`): Evitar bucles `for` innecesarios que lancen un subproceso por línea; usar herramientas de flujo (`awk`, `sed`, `grep`) o migrar a Python si crece el volumen.

## `LANG-010` · Pruebas

- **SH-PRU-01** (`obligatoria`): Probar scripts críticos con casos nominales y de error (p. ej. `bats` o pruebas de integración desde `pytest`) y comprobar sintaxis con `bash -n` o `sh -n`.

## `LANG-011` · Dependencias

- **SH-DEP-01** (`obligatoria`): Comprobar disponibilidad de herramientas externas requeridas (`command -v`) con un error claro si faltan; preferir utilidades estándar POSIX.

## `LANG-012` · Documentación

- **SH-DOC-01** (`recomendada`): Incluir cabecera breve con propósito, uso/argumentos y variables de entorno necesarias.

## `LANG-013` · Calidad

- **SH-CAL-01** (`obligatoria`): Ejecutar en local y en CI:
  - Sintaxis: `bash -n <script>` (o `sh -n`)
  - Análisis estático: `shellcheck <script>`
  - Controles normativos: `norma auditar seguridad` y `norma verificar`

## `LANG-014` · Migración

- **SH-MIG-01** (`recomendada`): Evitar *bashisms* en scripts con `#!/bin/sh` y documentar la versión mínima de Bash si se usan características modernas (p. ej. `mapfile`).

## Antipatrones a evitar

- Variables sin comillas (`rm -rf $DIR`).
- `eval` sobre cadenas construidas dinámicamente.
- Parsear la salida de `ls` en lugar de usar *globbing* (`for f in *.txt`).
- Scripts de cientos de líneas que deberían ser un módulo Python.

## Documentos relacionados

- [NORMA_DEV.md](NORMA_DEV.md)
- [ADR-0005-modularidad-idiomatica-por-lenguaje.md](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md)
