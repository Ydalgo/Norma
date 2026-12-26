# HTML (`DEV-LANG-HTML`) — Estándar técnico NORMA-DEV

- **Identificador:** `DEV-LANG-HTML`
- **Nivel:** Nivel 2 · Por lenguaje (complementa `DEV-CORE` en `UNIVERSALES/` y `NORMA-SEC-001`)
- **Base comunitaria:** WHATWG HTML Living Standard, WCAG
- **Estado:** Adoptada en `NORMA-DEV` (ver [NORMA_DEV.md](NORMA_DEV.md))

---

## `LANG-001` · Fundamentos

- **HTML-FUN-01** (`obligatoria`): Usar marcado semántico nativo (`<header>`, `<nav>`, `<main>`, `<section>`, `<article>`, `<aside>`, `<footer>`, `<button>`, `<label>`, `<dialog>`) antes que `<div>`/`<span>` genéricos.
  - **Fuente:** WHATWG HTML Living Standard.

## `LANG-002` · Arquitectura

- **HTML-ARQ-01** (`obligatoria`): Separar estructura (HTML), presentación (CSS externo) y comportamiento (módulos JS/TS). Evitar bloques `<style>`/`<script>` extensos en línea y manejadores `onclick`/`onchange` incrustados.
  - **Fuente:** [ADR-0005](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md).

## `LANG-003` · Sintaxis

- **HTML-SIN-01** (`obligatoria`): Declarar `<!DOCTYPE html>`, `<meta charset="utf-8">` y atributo `lang` en `<html>`; mantener etiquetas balanceadas y sin IDs duplicados.
  - **Verificación:** Nu HTML Checker / revisión manual.

## `LANG-004` · Modularidad

- **HTML-MOD-01** (`obligatoria`): En sitios o apps con múltiples vistas, extraer cabeceras, navegación, modales y formularios repetidos a parciales o componentes reutilizables.

## `LANG-005` · Reutilización

- **HTML-REU-01** (`recomendada`): Reutilizar controles nativos y plantillas (`<template>`) antes de reinventar componentes interactivos con `<div>`.

## `LANG-006` · Tipado

- **HTML-TIP-01** (`recomendada`): Usar atributos de validación semántica en formularios (`type`, `required`, `min`, `max`, `pattern`, `autocomplete`) como ayuda de UX, sin sustituir la validación en servidor.

## `LANG-007` · Errores

- **HTML-ERR-01** (`obligatoria`): Asociar mensajes de error y ayuda de formulario de forma accesible (p. ej. `aria-describedby`, `role="alert"`) y mantener estados vacíos o de fallo comprensibles.

## `LANG-008` · Seguridad

- **HTML-SEG-01** (`obligatoria`): Aplicar `NORMA-SEC-001`. No inyectar contenido no confiable como HTML crudo; usar `rel="noopener noreferrer"` en enlaces externos con `target="_blank"` y respetar políticas CSP.
  - **Fuente:** [UNIVERSALES/desarrollo_seguro.md](../UNIVERSALES/desarrollo_seguro.md).

## `LANG-009` · Rendimiento

- **HTML-REN-01** (`recomendada`): Evitar anidaciones DOM excesivas (*div soup*), declarar dimensiones en imágenes/medios para evitar saltos de maquetación y usar `loading="lazy"` fuera del primer pliegue.

## `LANG-010` · Pruebas

- **HTML-PRU-01** (`recomendada`): Verificar renderizado, navegación por teclado, asociaciones `<label>` y balance de etiquetas en vistas críticas.

## `LANG-011` · Dependencias

- **HTML-DEP-01** (`obligatoria`): Minimizar scripts y fuentes externas de terceros; justificar cualquier recurso remoto e incluir integridad (SRI) cuando proceda.

## `LANG-012` · Documentación

- **HTML-DOC-01** (`obligatoria`): Mantener jerarquía lógica de encabezados (`<h1>` → `<h2>` → `<h3>`), `alt` descriptivo en imágenes informativas y `<title>` único por vista.

## `LANG-013` · Calidad

- **HTML-CAL-01** (`obligatoria`): Validar con Nu HTML Checker o herramienta equivalente del proyecto y comprobar accesibilidad básica en CI cuando exista interfaz web.

## `LANG-014` · Migración

- **HTML-MIG-01** (`recomendada`): Sustituir etiquetas y atributos obsoletos por estándares HTML5 vigentes y mantener compatibilidad con los navegadores objetivo.

## Antipatrones a evitar

- Documentos monolíticos mezclando HTML, cientos de líneas de CSS y lógica JS.
- Usar `<a>` sin `href` o `<div>` clicables en lugar de `<button>`.
- Duplicar bloques enteros de navegación o modales entre páginas.
- Usar atributos ARIA cuando un elemento nativo ya resuelve la semántica.

## Documentos relacionados

- [NORMA_DEV.md](NORMA_DEV.md)
- [TECNOLOGIAS/css.md](css.md)
- [TECNOLOGIAS/javascript.md](javascript.md)
- [UNIVERSALES/arquitectura_modular.md](../UNIVERSALES/arquitectura_modular.md)
- [ADR-0005-modularidad-idiomatica-por-lenguaje.md](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md)
