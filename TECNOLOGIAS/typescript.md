# TypeScript (`DEV-LANG-TS`) — Estándar técnico NORMA-DEV

- **Identificador:** `DEV-LANG-TS`
- **Nivel:** Nivel 2 · Por lenguaje (complementa `DEV-CORE` en `UNIVERSALES/` y `NORMA-SEC-001`)
- **Base comunitaria:** Google TypeScript Style Guide, TypeScript Handbook
- **Estado:** Adoptada en `NORMA-DEV` (ver [NORMA_DEV.md](NORMA_DEV.md))

---

## `LANG-001` · Fundamentos

- **TS-FUN-01** (`obligatoria`): Usar el sistema de tipos como herramienta de diseño y prevención de errores en tiempo de compilación, evitando anularlo con aserciones forzadas o `any`.
  - **Justificación:** aporta contratos verificables entre módulos y refactors seguros.
  - **Verificación:** `tsc --noEmit` / `eslint`.
  - **Fuente:** Google TypeScript Style Guide.

## `LANG-002` · Arquitectura

- **TS-ARQ-01** (`obligatoria`): Organizar el código por dominio o capacidad (agrupando tipos, lógica y pruebas cerca del concepto), con dependencias unidireccionales y sin imports circulares.
  - **Verificación:** `norma auditar arquitectura` (detecta ciclos) / `eslint`.
  - **Fuente:** [ADR-0005](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md).
- **TS-ARQ-02** (`obligatoria`): Los controladores, rutas HTTP y *handlers* de UI solo validan el contrato de entrada, delegan al caso de uso y devuelven el tipo de salida.
  - **Ejemplo:** `✓` controlador llama a `crearUsuario(dtoValidado)` · `✗` lógica de dominio y acceso a BD mezclados dentro del *handler*.
  - **Verificación:** `norma auditar arquitectura` (cohesión de *entrypoints*).

## `LANG-003` · Sintaxis

- **TS-SIN-01** (`obligatoria`): `camelCase` para variables, funciones y propiedades; `PascalCase` para tipos, interfaces, clases y componentes; `UPPER_SNAKE_CASE` para constantes globales inmutables; respetar el idioma efectivo del proyecto.
  - **Verificación:** `eslint` (`@typescript-eslint/naming-convention`) / `prettier`.
  - **Fuente:** Google TypeScript Style Guide.
- **TS-SIN-02** (`recomendada`): Usar `import type` para importaciones que solo aportan tipos y evitar efectos secundarios al importar.
  - **Verificación:** `eslint` (`@typescript-eslint/consistent-type-imports`).

## `LANG-004` · Modularidad

- **TS-MOD-01** (`obligatoria`): Cada módulo resuelve una responsabilidad cohesiva. Evitar archivos *barrel* (`index.ts`) que reexporten árboles enteros si generan ciclos o acoplamiento innecesario.
  - **Justificación:** mantiene dependencias explícitas y *tree-shaking* eficiente.
  - **Verificación:** `norma auditar arquitectura` / revisión manual.
- **TS-MOD-02** (`recomendada`): Preferir mapas tipados (`Record<Clave, Handler>`) y uniones discriminadas frente a `switch` extensos sin comprobación de exhaustividad.
  - **Verificación:** `tsc --noEmit` (`noFallthroughCasesInSwitch`).

## `LANG-005` · Reutilización

- **TS-REU-01** (`obligatoria`): Reutilizar tipos utilitarios nativos (`Partial`, `Pick`, `Omit`, `Readonly`) y módulos existentes antes de duplicar definiciones o funciones.
  - **Verificación:** `norma auditar codigo` (bloques duplicados).

## `LANG-006` · Tipado

- **TS-TIP-01** (`obligatoria`): Activar `strict: true` en `tsconfig.json` para proyectos nuevos y declarar tipos explícitos en contratos públicos y funciones exportadas.
  - **Ejemplo:** `✓` `export function calcular(entrada: Entrada): Salida` · `✗` `export function calcular(entrada: any): any`.
  - **Verificación:** `tsc --noEmit` / `eslint` (`@typescript-eslint/no-explicit-any`).
  - **Excepciones:** migración gradual documentada en proyectos *legacy*.
- **TS-TIP-02** (`obligatoria`): Los tipos se borran en ejecución; validar siempre en frontera los datos externos (HTTP, archivos, `localStorage`, IPC) antes de confiar en su tipo.
  - **Verificación:** pruebas de contrato / revisión manual.

## `LANG-007` · Errores

- **TS-ERR-01** (`obligatoria`): No dejar promesas sin capturar ni usar bloques `catch` vacíos. Tratar `unknown` en `catch` estrechando el tipo (`instanceof Error`) antes de leer propiedades.
  - **Verificación:** `eslint` (`@typescript-eslint/no-floating-promises`, `no-empty`).

## `LANG-008` · Seguridad

- **TS-SEG-01** (`obligatoria`): Aplicar `NORMA-SEC-001`. Prohibido `eval`, `new Function`, concatenación SQL y HTML crudo sin sanitizar (`dangerouslySetInnerHTML`, `innerHTML`).
  - **Verificación:** `norma auditar seguridad` y `eslint`.
  - **Fuente:** [UNIVERSALES/desarrollo_seguro.md](../UNIVERSALES/desarrollo_seguro.md).

## `LANG-009` · Rendimiento

- **TS-REN-01** (`recomendada`): Medir antes de optimizar; evitar recomputaciones innecesarias en rutas calientes y fugas por *listeners*, temporizadores o suscripciones no liberadas.
  - **Verificación:** perfiles y revisión manual.

## `LANG-010` · Pruebas

- **TS-PRU-01** (`obligatoria`): Todo módulo nuevo de lógica incluye pruebas unitarias o de contrato mínimas (`*.test.ts` / `*.spec.ts`) cubriendo casos nominales y bordes.
  - **Verificación:** runner de pruebas del proyecto (`vitest`, `jest`, `node --test`) y `norma auditar arquitectura`.
  - **Fuente:** [UNIVERSALES/pruebas.md](../UNIVERSALES/pruebas.md).

## `LANG-011` · Dependencias

- **TS-DEP-01** (`obligatoria`): Justificar cada paquete npm nuevo (mantenimiento, licencia, seguridad y peso), mantener `lockfile` versionado y preferir APIs nativas del entorno.
  - **Verificación:** `norma auditar seguridad` (SBOM/suministro) / auditoría del gestor de paquetes.
  - **Fuente:** [UNIVERSALES/cadena_suministro.md](../UNIVERSALES/cadena_suministro.md).

## `LANG-012` · Documentación

- **TS-DOC-01** (`recomendada`): Documentar contratos públicos y decisiones no obvias con TSDoc/JSDoc conciso; evitar comentarios que repitan el tipo o el nombre de la función.
  - **Verificación:** revisión manual / `eslint`.

## `LANG-013` · Calidad

- **TS-CAL-01** (`obligatoria`): Ejecutar en local y en CI:
  - Comprobación de tipos: `tsc --noEmit`
  - Análisis estático y formato: `eslint` (y `prettier` cuando aplique)
  - Pruebas automatizadas del proyecto
  - Controles normativos: `norma verificar`, `norma auditar seguridad`, `norma auditar documentacion`, `norma auditar arquitectura`

## `LANG-014` · Migración

- **TS-MIG-01** (`obligatoria`): Fijar la versión de TypeScript y `target`/`module` en `tsconfig.json`; desactivar `@ts-ignore` para ocultar errores de contrato y preferir `@ts-expect-error` solo con justificación temporal.
  - **Verificación:** `eslint` (`@typescript-eslint/ban-ts-comment`).

## Antipatrones a evitar

- Propagar `any` o `as unknown as T` entre capas.
- Archivos *barrel* gigantes que crean ciclos de imports.
- Lógica de negocio acoplada al framework HTTP o de UI.
- Confiar en tipos de TypeScript para datos externos sin validación en ejecución.

## Documentos relacionados

- [NORMA_DEV.md](NORMA_DEV.md)
- [UNIVERSALES/arquitectura_modular.md](../UNIVERSALES/arquitectura_modular.md)
- [TECNOLOGIAS/javascript.md](javascript.md)
- [ADR-0005-modularidad-idiomatica-por-lenguaje.md](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md)
