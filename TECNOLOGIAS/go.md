# Go (`DEV-LANG-GO`) — Estándar técnico NORMA-DEV

- **Identificador:** `DEV-LANG-GO`
- **Nivel:** Nivel 2 · Por lenguaje (complementa `DEV-CORE` en `UNIVERSALES/` y `NORMA-SEC-001`)
- **Base comunitaria:** Effective Go, Go Code Review Comments
- **Estado:** Adoptada en `NORMA-DEV` (ver [NORMA_DEV.md](NORMA_DEV.md))

---

## `LANG-001` · Fundamentos

- **GO-FUN-01** (`obligatoria`): Priorizar simplicidad, legibilidad directa y diseño explícito frente a abstracciones profundas o genéricos innecesarios.
  - **Fuente:** Effective Go.

## `LANG-002` · Arquitectura

- **GO-ARQ-01** (`obligatoria`): Organizar el repositorio por paquetes cohesivos (`cmd/` para binarios delgados, `internal/` para lógica privada y `pkg/` solo si se exporta a terceros), evitando imports circulares.
  - **Fuente:** [ADR-0005](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md).

## `LANG-003` · Sintaxis

- **GO-SIN-01** (`obligatoria`): Formatear siempre con `gofmt`; nombres cortos y claros en `camelCase`/`PascalCase` (visibilidad controlada por mayúscula inicial).

## `LANG-004` · Modularidad

- **GO-MOD-01** (`obligatoria`): Definir interfaces pequeñas en el paquete consumidor (no en el implementador) y evitar paquetes genéricos como `util` o `common`.

## `LANG-005` · Reutilización

- **GO-REU-01** (`obligatoria`): Aprovechar la biblioteca estándar de Go (`net/http`, `encoding/json`, `context`, `io`) antes de añadir dependencias externas.

## `LANG-006` · Tipado

- **GO-TIP-01** (`recomendada`): Evitar `any`/`interface{}` salvo en fronteras genéricas reales y usar `struct` con campos explícitos.

## `LANG-007` · Errores

- **GO-ERR-01** (`obligatoria`): Tratar explícitamente cada `error` devuelto; envolver con contexto (`fmt.Errorf("...: %w", err)`). Prohibido `panic` para errores esperados o descartar errores con `_` sin justificación.
  - **Verificación:** `go vet` / `staticcheck`.

## `LANG-008` · Seguridad

- **GO-SEG-01** (`obligatoria`): Aplicar `NORMA-SEC-001`. Consultas parametrizadas, límites de lectura en peticiones HTTP, validación de rutas y sin `unsafe` salvo justificación demostrada.
  - **Fuente:** [UNIVERSALES/desarrollo_seguro.md](../UNIVERSALES/desarrollo_seguro.md).

## `LANG-009` · Rendimiento

- **GO-REN-01** (`recomendada`): Medir con `pprof` y *benchmarks* antes de optimizar; propagar `context.Context` para cancelación y *timeouts* y evitar fugas de *goroutines*.

## `LANG-010` · Pruebas

- **GO-PRU-01** (`obligatoria`): Pruebas unitarias en `*_test.go` (preferiblemente *table-driven tests*) ejecutadas con detector de condiciones de carrera (`go test -race ./...`).

## `LANG-011` · Dependencias

- **GO-DEP-01** (`obligatoria`): Mantener `go.mod` y `go.sum` limpios y actualizados (`go mod tidy`), minimizando módulos externos.

## `LANG-012` · Documentación

- **GO-DOC-01** (`recomendada`): Comentarios `godoc` concisos en símbolos exportados empezando por el nombre del identificador.

## `LANG-013` · Calidad

- **GO-CAL-01** (`obligatoria`): Ejecutar `gofmt -l`, `go vet ./...`, `staticcheck ./...` (si está instalado) y `go test -race ./...` en CI.

## `LANG-014` · Migración

- **GO-MIG-01** (`obligatoria`): Declarar la versión de Go en `go.mod` y mantener compatibilidad de la API pública antes de incrementar versión mayor.

## Antipatrones a evitar

- Ignorar errores con `_`.
- *Goroutines* sin mecanismo claro de parada o cancelación.
- Paquetes `util`, `helpers` o `common` sin cohesión.
- Interfaces gigantes definidas "por si acaso".

## Documentos relacionados

- [NORMA_DEV.md](NORMA_DEV.md)
- [ADR-0005-modularidad-idiomatica-por-lenguaje.md](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md)
