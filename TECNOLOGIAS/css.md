# CSS (`DEV-LANG-CSS`) — Estándar técnico NORMA-DEV

- **Identificador:** `DEV-LANG-CSS`
- **Nivel:** Nivel 2 · Por lenguaje (complementa `DEV-CORE` en `UNIVERSALES/` y `NORMA-SEC-001`)
- **Base comunitaria:** Google HTML/CSS Style Guide, especificaciones W3C CSS
- **Estado:** Adoptada en `NORMA-DEV` (ver [NORMA_DEV.md](NORMA_DEV.md))

---

## `LANG-001` · Fundamentos

- **CSS-FUN-01** (`obligatoria`): Aprovechar la cascada de forma predecible con `@layer`, baja especificidad y *tokens* de diseño en lugar de pelear contra ella con `!important`.
  - **Fuente:** Google HTML/CSS Style Guide.

## `LANG-002` · Arquitectura

- **CSS-ARQ-01** (`obligatoria`): Organizar estilos por responsabilidad (`tokens.css`, `base.css`, `layout.css`, `componentes/`, utilidades) en lugar de un único `styles.css` monolítico.
  - **Fuente:** [ADR-0005](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md), [UNIVERSALES/arquitectura_modular.md](../UNIVERSALES/arquitectura_modular.md).

## `LANG-003` · Sintaxis

- **CSS-SIN-01** (`recomendada`): Usar nombres de clase semánticos y consistentes (p. ej. BEM o módulos CSS por componente), en minúsculas con guiones (`kebab-case`), y mantener llaves balanceadas.
  - **Verificación:** `stylelint`.

## `LANG-004` · Modularidad

- **CSS-MOD-01** (`obligatoria`): Declarar explícitamente el orden de capas (`@layer reset, tokens, base, layout, components, utilities;`) y mantener las *media/container queries* junto al componente que modifican.

## `LANG-005` · Reutilización

- **CSS-REU-01** (`obligatoria`): Centralizar colores, tipografías, espaciados, radios y sombras en *custom properties* (`--color-*`, `--space-*`) en lugar de repetir valores mágicos.

## `LANG-006` · Tipado

- **CSS-TIP-01** (`recomendada`): Usar unidades relativas y fluidas (`rem`, `em`, `%`, `clamp()`) y evitar acoplar reglas a la estructura exacta del DOM (`div > section > ul > li > a`).

## `LANG-007` · Errores

- **CSS-ERR-01** (`recomendada`): Proveer valores de respaldo (*fallbacks*) cuando se utilicen funciones o propiedades modernas con soporte parcial en los navegadores objetivo.

## `LANG-008` · Seguridad

- **CSS-SEG-01** (`obligatoria`): No cargar hojas de estilo o fuentes externas no confiables ni construir declaraciones CSS dinámicas a partir de entrada de usuario sin validación.

## `LANG-009` · Rendimiento

- **CSS-REN-01** (`recomendada`): Eliminar reglas muertas al retirar componentes, evitar selectores excesivamente complejos y preferir animar `transform`/`opacity` sobre propiedades que fuerzan *layout*.

## `LANG-010` · Pruebas

- **CSS-PRU-01** (`recomendada`): Verificar contraste legible, adaptación *responsive* en los *breakpoints* clave y soporte de `prefers-reduced-motion` cuando existan animaciones.

## `LANG-011` · Dependencias

- **CSS-DEP-01** (`obligatoria`): Justificar frameworks CSS de terceros frente a CSS nativo moderno y fijar sus versiones.

## `LANG-012` · Documentación

- **CSS-DOC-01** (`recomendada`): Documentar la escala de *tokens*, el orden de capas `@layer` y cualquier excepción visual no evidente.

## `LANG-013` · Calidad

- **CSS-CAL-01** (`obligatoria`): Ejecutar `stylelint` (cuando esté configurado) y comprobación de balance de llaves en CI.

## `LANG-014` · Migración

- **CSS-MIG-01** (`recomendada`): Retirar gradualmente estilos heredados por capa o componente sin mezclar indefinidamente dos sistemas de estilos incompatibles.

## Antipatrones a evitar

- Un único `styles.css` gigante sin separación por capas.
- Uso sistemático de `!important` para corregir especificidad.
- Valores de color o tamaño codificados a mano en decenas de reglas.
- Reglas vacías o propiedades duplicadas dentro del mismo bloque.

## Documentos relacionados

- [NORMA_DEV.md](NORMA_DEV.md)
- [TECNOLOGIAS/html.md](html.md)
- [UNIVERSALES/arquitectura_modular.md](../UNIVERSALES/arquitectura_modular.md)
- [ADR-0005-modularidad-idiomatica-por-lenguaje.md](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md)
