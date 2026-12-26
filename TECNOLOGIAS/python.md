# Python (`DEV-LANG-PY`) — Estándar técnico NORMA-DEV

- **Identificador:** `DEV-LANG-PY`
- **Nivel:** Nivel 2 · Por lenguaje (complementa `DEV-CORE` en `UNIVERSALES/` y `NORMA-SEC-001`)
- **Base comunitaria:** PEP 8, PEP 257, documentación oficial de Python
- **Versión de referencia en NORMA:** Python ≥ 3.9 (referencia 3.12)
- **Estado:** Piloto canónico de `NORMA-DEV` (ver [NORMA_DEV.md](NORMA_DEV.md))

---

## `LANG-001` · Fundamentos

- **PY-FUN-01** (`obligatoria`): Priorizar claridad, simplicidad y comportamiento explícito sobre trucos dinámicos o metaprogramación innecesaria.
  - **Justificación:** el código Python se lee y audita muchas más veces de las que se escribe.
  - **Verificación:** revisión manual / `ruff`.
  - **Fuente:** PEP 20 (*Zen of Python*), `UNIVERSALES/codigo.md`.

## `LANG-002` · Arquitectura

- **PY-ARQ-01** (`obligatoria`): Organizar el proyecto en paquetes cohesivos por capa o dominio (`domain/`, `core/`, `analyzers/`, `runners/`, `persistence/`, `cli/`, `mcp/`), con dependencias unidireccionales y sin ciclos.
  - **Justificación:** evita macroarchivos, acoplamiento accidental y *spaghetti* de imports.
  - **Verificación:** `norma auditar arquitectura` (detecta ciclos de imports).
  - **Excepciones:** scripts autónomos de un solo propósito.
  - **Fuente:** [ADR-0005](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md).
- **PY-ARQ-02** (`obligatoria`): Los puntos de entrada (`cli.py`, `__main__.py`, `server.py`) solo parsean argumentos, enrutan y delegan; la lógica de negocio vive en módulos dedicados.
  - **Ejemplo:** `✓` `cli` invoca `handler = DESPACHO.get(comando)` · `✗` `main()` de cientos de líneas mezclando *parsing*, E/S y reglas de negocio.
  - **Verificación:** `norma auditar arquitectura` (cohesión de *entrypoints*).

## `LANG-003` · Sintaxis

- **PY-SIN-01** (`obligatoria`): Seguir PEP 8: `snake_case` para módulos, funciones y variables; `PascalCase` para clases; `UPPER_SNAKE_CASE` para constantes; respetar el idioma efectivo del proyecto en identificadores y comentarios.
  - **Justificación:** uniformidad inmediata entre personas y agentes.
  - **Verificación:** `ruff check` / `ruff format --check`.
  - **Fuente:** PEP 8.
- **PY-SIN-02** (`obligatoria`): Usar `pathlib.Path` para rutas y codificación `encoding="utf-8"` explícita al leer/escribir archivos de texto.
  - **Justificación:** portabilidad entre Windows y Linux.
  - **Verificación:** `ruff` (reglas `PTH`/`PLW1514`) o revisión manual.

## `LANG-004` · Modularidad

- **PY-MOD-01** (`obligatoria`): Cada módulo y función resuelve una responsabilidad identificable. `__init__.py` se limita a reexportaciones explícitas (`__all__`), sin lógica ni efectos secundarios al importar.
  - **Justificación:** modularidad real significa cohesión, no partir archivos cohesivos para bajar el número de líneas.
  - **Verificación:** `norma auditar arquitectura` (alerta de tamaño/funciones largas como señal de revisión).
  - **Fuente:** [ADR-0005](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md).
- **PY-MOD-02** (`recomendada`): Preferir tablas de despacho (`dict[str, Callable]`) y registro declarativo de *handlers* frente a cadenas largas de `if/elif`.
  - **Ejemplo:** `✓` `HANDLER = TOOLS.get(name)` · `✗` 20 ramas `elif name == ...`.
  - **Verificación:** revisión manual / complejidad ciclomática en `scripts/check_ficheros_grandes.py`.

## `LANG-005` · Reutilización

- **PY-REU-01** (`obligatoria`): Antes de crear utilidades o dependencias propias, comprobar si la biblioteca estándar o un módulo existente del repositorio ya resuelve la necesidad.
  - **Justificación:** evita duplicidad y reduce superficie de mantenimiento.
  - **Verificación:** `norma auditar codigo` (bloques duplicados).
- **PY-REU-02** (`recomendada`): En cargadores o validadores paralelos (p. ej. múltiples normativas o formatos), usar un motor genérico dirigido por datos y aislar solo las diferencias reales.
  - **Excepciones:** cuando una abstracción genérica oscurezca más de lo que ahorra (evitar sobreingeniería).

## `LANG-006` · Tipado

- **PY-TIP-01** (`recomendada`): Anotar tipos en firmas públicas y usar `dataclass`, `TypedDict`, `Enum` y `Protocol` (biblioteca estándar) para contratos entre capas.
  - **Ejemplo:** `✓` `def evaluar(cfg: Config) -> Resultado:` · `✗` diccionarios sin esquema implícitos viajando entre cinco módulos.
  - **Verificación:** `mypy` (cuando esté configurado en el proyecto).
  - **Fuente:** PEP 484, PEP 544.

## `LANG-007` · Errores

- **PY-ERR-01** (`obligatoria`): Capturar excepciones específicas, conservar contexto (`raise ... from err`) y devolver errores estructurados en fronteras públicas. Prohibido `except:` desnudo o silenciar fallos sin justificación.
  - **Ejemplo:** `✓` `except (OSError, ValueError) as exc:` · `✗` `except Exception: pass`.
  - **Verificación:** `ruff` (reglas `E722`, `BLE001`, `S110`).
- **PY-ERR-02** (`obligatoria`): No usar `print()` libre en bibliotecas ni analizadores; la salida pública respeta el contrato del proyecto (en NORMA, esquema v1) y solo la CLI formatea para consola.

## `LANG-008` · Seguridad

- **PY-SEG-01** (`obligatoria`): Aplicar `NORMA-SEC-001` y evitar ejecución dinámica o deserialización insegura (`eval`, `exec`, `pickle` sobre datos no confiables, `shell=True` con entradas externas, SQL concatenado).
  - **Verificación:** `norma auditar seguridad` y revisión estática (`ruff` reglas `S`).
  - **Fuente:** [UNIVERSALES/desarrollo_seguro.md](../UNIVERSALES/desarrollo_seguro.md).
- **PY-SEG-02** (`obligatoria`): Validar rutas externas (`--repo`, `--root`, `--destino`) para impedir escapes fuera del ámbito permitido (*path traversal*).
  - **Verificación:** pruebas de regresión de ruta / revisión manual.

## `LANG-009` · Rendimiento

- **PY-REN-01** (`recomendada`): Medir antes de optimizar; preferir algoritmos y estructuras adecuados (`set`/`dict` para búsquedas, generadores para flujos grandes) frente a microoptimizaciones ilegibles.
  - **Verificación:** perfiles o *benchmarks* cuando el rendimiento sea un requisito.

## `LANG-010` · Pruebas

- **PY-PRU-01** (`obligatoria`): Todo módulo nuevo incluye pruebas unitarias o de contrato mínimas en `tests/` (`test_<modulo>.py`), priorizando flujos críticos, bordes y regresiones.
  - **Verificación:** `pytest` / `unittest` y `norma auditar arquitectura` (`modulos_sin_test`).
  - **Fuente:** [UNIVERSALES/pruebas.md](../UNIVERSALES/pruebas.md).

## `LANG-011` · Dependencias

- **PY-DEP-01** (`obligatoria`): Priorizar la biblioteca estándar; toda dependencia externa nueva exige justificación (mantenimiento, seguridad, licencia y necesidad real) y versiones fijadas/auditables en `pyproject.toml`.
  - **Verificación:** `norma auditar seguridad` (suministro/SBOM) y revisión de `pyproject.toml`.
  - **Fuente:** [UNIVERSALES/cadena_suministro.md](../UNIVERSALES/cadena_suministro.md).

## `LANG-012` · Documentación

- **PY-DOC-01** (`recomendada`): Docstrings claros y concisos en módulos, clases y funciones públicas siguiendo PEP 257; comentarios solo para explicar el *por qué*, no para repetir lo que el código ya dice.
  - **Verificación:** `ruff` (reglas `D`) / revisión manual.
  - **Fuente:** PEP 257, [UNIVERSALES/documentacion.md](../UNIVERSALES/documentacion.md).

## `LANG-013` · Calidad

- **PY-CAL-01** (`obligatoria`): Ejecutar en local y en CI la batería mínima del proyecto:
  - Compilación sintáctica: `python -m compileall`
  - Estilo y análisis estático: `ruff check` (y `mypy` cuando aplique)
  - Pruebas automatizadas: `pytest`
  - Controles normativos: `norma verificar`, `norma auditar seguridad`, `norma auditar documentacion`, `norma auditar arquitectura`

## `LANG-014` · Migración

- **PY-MIG-01** (`obligatoria`): Declarar `requires-python` en `pyproject.toml`, evitar APIs obsoletas y documentar cambios incompatibles en `CHANGELOG.md` o ADR antes de retirar contratos públicos.
  - **Verificación:** pruebas en la matriz de versiones soportadas en CI.

## Antipatrones a evitar

- Funciones monolíticas de orquestación (`main()` o *dispatchers* con cientos de líneas).
- Archivos cajón de sastre (`utils.py`, `helpers.py`) sin responsabilidad definida.
- Dividir un módulo cohesivo en pasamanos solo para reducir el conteo de líneas.
- Estado global mutable compartido entre módulos.
- Duplicar cargadores o validadores casi idénticos.

## Documentos relacionados

- [NORMA_DEV.md](NORMA_DEV.md)
- [UNIVERSALES/arquitectura.md](../UNIVERSALES/arquitectura.md)
- [UNIVERSALES/arquitectura_modular.md](../UNIVERSALES/arquitectura_modular.md)
- [UNIVERSALES/codigo.md](../UNIVERSALES/codigo.md)
- [UNIVERSALES/pruebas.md](../UNIVERSALES/pruebas.md)
- [ADR-0005-modularidad-idiomatica-por-lenguaje.md](../docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md)
