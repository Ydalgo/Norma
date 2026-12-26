# C# (`DEV-LANG-CS`) — Estándar técnico NORMA-DEV

- **Identificador:** `DEV-LANG-CS`
- **Nivel:** Nivel 2 · Por lenguaje (complementa `DEV-CORE` en `UNIVERSALES/` y `NORMA-SEC-001`)
- **Base comunitaria:** Microsoft .NET Coding Conventions & Framework Design Guidelines
- **Estado:** Adoptada en `NORMA-DEV` (ver [NORMA_DEV.md](NORMA_DEV.md))

---

## `LANG-001` · Fundamentos

- **CS-FUN-01** (`obligatoria`): Escribir C# moderno, explícito y orientado a contratos claros, aprovechando `nullable reference types` y la biblioteca base de .NET.
  - **Fuente:** Microsoft .NET Guidelines.

## `LANG-002` · Arquitectura

- **CS-ARQ-01** (`obligatoria`): Separar dominio, aplicación/servicios, infraestructura y presentación/API en proyectos o *namespaces* cohesivos con dependencias unidireccionales.
  - **Fuente:** [ADR-0005](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md).

## `LANG-003` · Sintaxis

- **CS-SIN-01** (`obligatoria`): `PascalCase` para tipos, métodos, propiedades y espacios de nombres; `camelCase` para parámetros y locales; prefijo `I` para interfaces.
  - **Verificación:** `dotnet format` / analizadores Roslyn.

## `LANG-004` · Modularidad

- **CS-MOD-01** (`obligatoria`): Controladores y *minimal APIs* delgados que solo validan y delegan; usar inyección de dependencias nativa de .NET para desacoplar infraestructura y facilitar pruebas.

## `LANG-005` · Reutilización

- **CS-REU-01** (`recomendada`): Reutilizar APIs estándar de .NET (LINQ, `Span<T>`, `System.Text.Json`) antes de añadir paquetes o utilidades redundantes.

## `LANG-006` · Tipado

- **CS-TIP-01** (`obligatoria`): Habilitar `<Nullable>enable</Nullable>` en proyectos nuevos y usar `record` para DTOs e inmutabilidad.

## `LANG-007` · Errores

- **CS-ERR-01** (`obligatoria`): Usar `async`/`await` de extremo a extremo (evitando `.Result`/`.Wait()` bloqueantes) y capturar excepciones específicas sin bloques `catch` vacíos.

## `LANG-008` · Seguridad

- **CS-SEG-01** (`obligatoria`): Aplicar `NORMA-SEC-001`. Consultas parametrizadas (sin concatenar SQL), validación de entradas y prohibida deserialización binaria insegura (`BinaryFormatter`).
  - **Fuente:** [UNIVERSALES/desarrollo_seguro.md](../UNIVERSALES/desarrollo_seguro.md).

## `LANG-009` · Rendimiento

- **CS-REN-01** (`recomendada`): Medir antes de optimizar; liberar recursos `IDisposable`/`IAsyncDisposable` con `using` y propagar `CancellationToken` en operaciones asíncronas.

## `LANG-010` · Pruebas

- **CS-PRU-01** (`obligatoria`): Pruebas unitarias e integración (xUnit/NUnit/MSTest) para cada módulo nuevo y rutas críticas.
  - **Verificación:** `dotnet test`.

## `LANG-011` · Dependencias

- **CS-DEP-01** (`obligatoria`): Minimizar paquetes NuGet, fijar versiones y revisar vulnerabilidades (`dotnet list package --vulnerable`).

## `LANG-012` · Documentación

- **CS-DOC-01** (`recomendada`): Documentar APIs públicas con comentarios XML (`///`).

## `LANG-013` · Calidad

- **CS-CAL-01** (`obligatoria`): Ejecutar `dotnet format --verify-no-changes`, compilación con analizadores Roslyn (`TreatWarningsAsErrors` cuando aplique) y `dotnet test` en CI.

## `LANG-014` · Migración

- **CS-MIG-01** (`obligatoria`): Declarar `TargetFramework` LTS en `.csproj` y planificar actualizaciones de .NET con pruebas de regresión.

## Antipatrones a evitar

- Bloquear hilos asíncronos con `.Result` o `.Wait()`.
- Controladores o servicios monolíticos mezclando reglas de negocio y acceso a BD.
- `catch (Exception)` silenciosos.
- Olvidar `using` en recursos descartables.

## Documentos relacionados

- [NORMA_DEV.md](NORMA_DEV.md)
- [ADR-0005-modularidad-idiomatica-por-lenguaje.md](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md)
