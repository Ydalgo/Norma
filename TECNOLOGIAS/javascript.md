# JavaScript (`DEV-LANG-JS`) — Estándar técnico NORMA-DEV

- **Identificador:** `DEV-LANG-JS`
- **Nivel:** Nivel 2 · Por lenguaje (complementa `DEV-CORE` en `UNIVERSALES/` y `NORMA-SEC-001`)
- **Base comunitaria:** Google JavaScript Style Guide, ECMAScript estándar
- **Estado:** Adoptada en `NORMA-DEV` (ver [NORMA_DEV.md](NORMA_DEV.md))

---

## `LANG-001` · Fundamentos

- **JS-FUN-01** (`obligatoria`): Usar JavaScript moderno y explícito (`const`/`let`, módulos ES, `async/await`), evitando comportamiento implícito difícil de predecir (como coerción ambigua con `==` o variables globales).
  - **Verificación:** `eslint` (`eqeqeq`, `no-var`, `prefer-const`).
  - **Fuente:** Google JavaScript Style Guide.

## `LANG-002` · Arquitectura

- **JS-ARQ-01** (`obligatoria`): Separar entrada/enrutado (`app.js`, `index.js`), lógica de dominio (`servicios/` o `lib/`), acceso a API/datos y manipulación de UI, con dependencias unidireccionales y sin ciclos.
  - **Verificación:** `norma auditar arquitectura` (ciclos y cohesión).
  - **Fuente:** [ADR-0005](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md).
- **JS-ARQ-02** (`obligatoria`): Los *entrypoints* y *listeners* de DOM/HTTP solo validan la entrada, invocan la operación y actualizan la vista o respuesta.
  - **Ejemplo:** `✓` el *listener* llama a `guardarFiltro(valor)` · `✗` mezclar `fetch`, validación, reglas de negocio y `innerHTML` en un único callback.

## `LANG-003` · Sintaxis

- **JS-SIN-01** (`obligatoria`): `camelCase` para variables y funciones; `PascalCase` para clases; `UPPER_SNAKE_CASE` para constantes; formato consistente y respetando el idioma efectivo del proyecto.
  - **Verificación:** `eslint` / `prettier`.

## `LANG-004` · Modularidad

- **JS-MOD-01** (`obligatoria`): Usar módulos ES (`import`/`export`) con nombres claros y evitar estado global mutable en `window`/`globalThis`.
  - **Verificación:** `eslint` / `norma auditar arquitectura`.
- **JS-MOD-02** (`recomendada`): Extraer transformaciones puras y validaciones como funciones reutilizables sin efectos secundarios; usar `Object`/`Map` para despacho declarativo en lugar de `switch` o `if-else` extensos.

## `LANG-005` · Reutilización

- **JS-REU-01** (`obligatoria`): Priorizar APIs estándar del lenguaje/navegador/Node.js y módulos existentes antes de copiar bloques o instalar librerías pequeñas.
  - **Verificación:** `norma auditar codigo` (bloques duplicados).

## `LANG-006` · Tipado

- **JS-TIP-01** (`recomendada`): Documentar contratos públicos con JSDoc (`@param`, `@returns`, `@typedef`) y validar datos externos en las fronteras de entrada (tipos, rangos y valores esperados).
  - **Verificación:** revisión manual / `tsc --checkJs` (opcional).

## `LANG-007` · Errores

- **JS-ERR-01** (`obligatoria`): Capturar explícitamente errores en `async/await` y promesas; no dejar promesas rechazadas sin manejo ni bloques `catch` vacíos.
  - **Ejemplo:** `✓` `try { await cargar(); } catch (err) { mostrarError(err); }` · `✗` `fetch(url)` sin comprobar `res.ok` ni capturar errores.
  - **Verificación:** `eslint` (`no-empty`, `no-unused-vars`).

## `LANG-008` · Seguridad

- **JS-SEG-01** (`obligatoria`): Aplicar `NORMA-SEC-001`. Prohibido `eval`, `new Function`, `setTimeout` con cadenas, `innerHTML` con datos no confiables y concatenación directa de entrada externa en URLs o consultas.
  - **Verificación:** `norma auditar seguridad` / `eslint`.
  - **Fuente:** [UNIVERSALES/desarrollo_seguro.md](../UNIVERSALES/desarrollo_seguro.md).

## `LANG-009` · Rendimiento

- **JS-REN-01** (`recomendada`): Medir antes de optimizar; limpiar *listeners*, temporizadores y controladores `AbortController` cuando un componente o vista deje de usarse.
  - **Verificación:** revisión manual / perfiles del navegador o Node.js.

## `LANG-010` · Pruebas

- **JS-PRU-01** (`obligatoria`): Todo módulo nuevo de lógica incluye pruebas unitarias o de contrato mínimas (`*.test.js` / `*.spec.js`) para flujos principales y bordes.
  - **Verificación:** `node --test` / runner del proyecto y `norma auditar arquitectura`.
  - **Fuente:** [UNIVERSALES/pruebas.md](../UNIVERSALES/pruebas.md).

## `LANG-011` · Dependencias

- **JS-DEP-01** (`obligatoria`): Minimizar paquetes de terceros, justificar cada dependencia nueva (mantenimiento, licencia, seguridad) y versionar el `lockfile`.
  - **Verificación:** `norma auditar seguridad` (SBOM/suministro).
  - **Fuente:** [UNIVERSALES/cadena_suministro.md](../UNIVERSALES/cadena_suministro.md).

## `LANG-012` · Documentación

- **JS-DOC-01** (`recomendada`): Usar JSDoc conciso en funciones exportadas y comentar el *por qué* de decisiones no evidentes.
  - **Verificación:** revisión manual.

## `LANG-013` · Calidad

- **JS-CAL-01** (`obligatoria`): Ejecutar en local y en CI:
  - Comprobación de sintaxis: `node --check`
  - Análisis estático y formato: `eslint` (y `prettier` cuando aplique)
  - Pruebas automatizadas del proyecto
  - Controles normativos: `norma verificar`, `norma auditar seguridad`, `norma auditar documentacion`, `norma auditar arquitectura`

## `LANG-014` · Migración

- **JS-MIG-01** (`obligatoria`): Declarar versión mínima de Node.js (`engines.node` en `package.json`) o compatibilidad de navegadores objetivo y migrar gradualmente módulos comunes sin mezclar CommonJS y ESM sin necesidad.
  - **Verificación:** pruebas en el entorno objetivo.

## Antipatrones a evitar

- Archivos `utils.js` cajón de sastre sin cohesión.
- Lógica de negocio, red y manipulación del DOM mezcladas en la misma función.
- Variables globales implícitas o mutación silenciosa de parámetros compartidos.
- Imports circulares entre módulos.

## Documentos relacionados

- [NORMA_DEV.md](NORMA_DEV.md)
- [UNIVERSALES/arquitectura_modular.md](../UNIVERSALES/arquitectura_modular.md)
- [TECNOLOGIAS/typescript.md](typescript.md)
- [TECNOLOGIAS/html.md](html.md)
- [ADR-0005-modularidad-idiomatica-por-lenguaje.md](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md)
