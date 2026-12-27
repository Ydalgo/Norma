# Arquitectura modular y control de deuda - Normas universales

## Propósito

Establecer reglas medibles y verificables para obligar a trabajar de forma
modular desde el primer commit en proyectos nuevos y forzar la reducción
progresiva de deuda técnica en proyectos heredados (*legacy*), sin debilitar
los controles de seguridad ni de pruebas.

Los umbrales numéricos actúan como **alertas de revisión**, no como objetivo
de diseño: la prioridad es aplicar los patrones idiomáticos de cohesión y
separación de responsabilidades de cada lenguaje definidos en `TECNOLOGIAS/`
y recogidos en [ADR-0005](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md).

**Control bidireccional (anti-sobre-fragmentación):** tampoco es válido
dividir código cohesivo en micro-archivos pasamanos sin contrato propio solo
para cumplir un límite de líneas. Si un módulo nuevo no encapsula una
responsabilidad, dominio, contrato o borde de E/S identificable, debe
consolidarse en su módulo cohesivo natural.

## Umbrales por defecto

Configurables por proyecto en `.norma/config.json` bajo la clave `"arquitectura"`:

| Parámetro | Defecto | Descripción |
|---|---|---|
| `max_lineas_archivo` | `400` | Máximo de líneas por archivo de código (error). |
| `aviso_lineas_archivo` | `300` | Umbral de advertencia por archivo. |
| `max_lineas_funcion` | `60` | Máximo de líneas por función o método (error). |
| `aviso_lineas_funcion` | `45` | Umbral de advertencia por función o método. |
| `max_duplicacion_bloque` | `8` | Mínimo de líneas consecutivas normalizadas repetidas entre archivos para reportar duplicación (fuente única). |
| `prohibir_imports_circulares` | `true` | Fallo si existe un ciclo de imports entre módulos internos. |
| `cohesion_por_responsabilidad` | `true` | Los controladores y puntos de entrada solo enrutan y delegar; la lógica vive en `servicios/`, `comun/`, `lib/` o módulos dedicados. |
| `entrypoints` | `["server.py", "app.js", "main.py", "cli.py"]` | Nombres de archivo considerados controladores/puntos de entrada. |
| `baseline` | `".norma/baseline_arquitectura.json"` | Ruta de la línea base versionada para proyectos heredados. |

En proyectos web/UI, los umbrales por archivo aplican también a `.js`, `.ts`,
`.jsx`, `.tsx`, `.mjs`, `.cjs` y `.css`.

## Modo dual (proyecto nuevo vs. proyecto heredado)

### Proyecto nuevo (sin `.norma/baseline_arquitectura.json`)

- Cualquier archivo que supere `max_lineas_archivo` **falla** (`exit 1`).
- Cualquier función o método que supere `max_lineas_funcion` **falla** (`exit 1`).
- Cualquier ciclo de imports o bloque duplicado entre archivos **falla** (`exit 1`).
- No se permite entregar ni confirmar sin dividir la lógica en módulos cohesivos.

### Proyecto heredado (*legacy*, con línea base versionada)

- **Prohibido empeorar:** ningún archivo nuevo ni función nueva puede superar
  los umbrales, y ningún archivo registrado en la línea base puede aumentar su
  número de líneas ni su deuda.
- **Regla *Boy Scout* en cada intervención:** si un cambio toca un archivo que
  ya supera `max_lineas_archivo`, debe extraerse al menos una responsabilidad
  coherente (reduciendo su conteo de líneas respecto a la línea base) o
  justificarse explícitamente en la configuración (`arquitectura.justificaciones`)
  o en un ADR de `docs/DECISIONES/` por qué no procede en ese commit.
- **Trinquete unidireccional:** la línea base solo puede encogerse; nunca se
  regenera para ocultar crecimiento de deuda.

## Batería de pruebas obligatoria en refactorizaciones y módulos nuevos

1. **Antes de refactorizar:** ejecutar la batería de referencia y comprobar
   que parte en verde (o documentar fallos preexistentes).
2. **Por cada tanda pequeña y reversible de extracción:**
   - Comprobación de sintaxis/compilación de los archivos tocados (`py_compile`,
     `node --check`, balance CSS/HTML).
   - Prueba unitaria o de contrato mínima para **cada módulo nuevo** creado
     (no se admiten módulos nuevos sin prueba asociada).
   - Pruebas afectadas y *smoke test* de integración para detectar *imports*
     rotos, rutas desfasadas o regresiones silenciosas.
3. **Evidencia real:** `norma verificar` falla si faltan pruebas asociadas a
   los módulos nuevos detectados en el `diff`.

## Salida estructurada (`schema: "norma/v1"`)

El comando `norma auditar arquitectura` (y su integración en `norma verificar`)
emite un resultado `norma/v1` con `tipo: "arquitectura"` que incluye:

- `archivos_fuera_limite`: archivos que superan aviso o límite.
- `delta_baseline`: comparativa `antes -> ahora` y porcentaje respecto a la línea base.
- `funciones_mas_largas`: funciones/métodos de mayor extensión.
- `duplicacion_bloques`: bloques repetidos entre archivos.
- `imports_circulares`: ciclos detectados entre módulos.
- `cohesion_entrypoints`: incidencias en controladores/puntos de entrada.
- `modulos_sin_test`: módulos nuevos en el `diff` sin prueba asociada.
- `boy_scout_pendientes`: archivos heredados tocados sin reducción ni justificación.
- `sugerencias`: recomendaciones concretas de extracción.

## Verificación

```bash
python -m norma --modo vibecoding auditar arquitectura --repo .
python -m norma --modo vibecoding verificar --repo .
```

## Documentos relacionados

- [UNIVERSALES/arquitectura.md](arquitectura.md)
- [UNIVERSALES/ficheros_grandes.md](ficheros_grandes.md)
- [ADR-0005-modularidad-idiomatica-por-lenguaje.md](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md)
- [TECNOLOGIAS/python.md](../TECNOLOGIAS/python.md)
- [CHECKLIST.md](../CHECKLIST.md)
