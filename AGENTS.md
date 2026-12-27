# AGENTS.md — Instrucciones del repositorio NORMA

## 1. Idioma de trabajo (obligatorio)

NORMA establece un idioma base para cada proyecto. Todos los agentes, herramientas y procesos deben respetarlo.

- El idioma predeterminado de NORMA es **español (`es-ES`)**.
- El idioma efectivo del proyecto se obtiene de su configuración. Si existe otro idioma seleccionado, prevalece sobre el predeterminado.
- Toda comunicación con el usuario debe realizarse en el idioma efectivo.
- Las instrucciones, configuraciones, documentación, informes, mensajes, comentarios y contenido generado deben utilizar ese mismo idioma siempre que el formato lo permita.
- El código debe seguir las convenciones lingüísticas del proyecto, incluidos nombres descriptivos, variables, funciones, clases y comentarios, siempre que no existan requisitos de interoperabilidad o convenciones técnicas que lo impidan.
- No cambiar al inglés por iniciativa propia ni mezclar idiomas innecesariamente.
- Los agentes no pueden modificar el idioma base por decisión propia. Cualquier cambio debe proceder de una configuración autorizada del proyecto.
- Se conservarán los nombres originales de lenguajes, palabras reservadas, APIs, bibliotecas, protocolos, estándares, herramientas e identificadores externos cuando sea necesario.
- Los resultados de herramientas y dependencias externas deben explicarse al usuario en el idioma efectivo.

Esta política es transversal y obligatoria. No es una preferencia estilística ni puede quedar anulada por las preferencias predeterminadas de un modelo.

## 2. Descripción del proyecto

NORMA tiene dos componentes principales:

1. **Marco normativo (raíz del repositorio):** contiene estándares universales, normas específicas de tecnologías, procedimientos y sistemas de verificación.
2. **Herramienta ejecutable (`NORMA/`):** contiene una aplicación Python con interfaz CLI y servidor MCP para realizar verificaciones deterministas.

El marco normativo define los criterios que deben respetarse. La herramienta ejecutable facilita su aplicación, consulta, evaluación y verificación.

No confundir las normas documentadas con las capacidades que realmente implementa el código. Nunca afirmar que una funcionalidad está implementada si no se ha comprobado su existencia y funcionamiento.

## 3. Comandos principales

### 3.1. Instalación y ejecución

Ejecutar desde el directorio `NORMA/`:

```bash
cd NORMA
python -m pip install .
python -m norma integrar --save-root --repo ..
python -m norma --modo vibecoding doctor
python -m norma --modo vibecoding contexto
python -m norma --modo vibecoding cambios
python -m norma --modo vibecoding verificar
```

La instalación global no-editable evita bloqueos de acceso en sandboxes al
ejecutar `norma` desde otros repositorios. El puntero de usuario (`~/.norma/project_root.txt`
o `NORMA_PROJECT_ROOT`) permite que `norma update` localice el clon origen,
ejecute `git pull --ff-only`, reinstale el paquete no-editable y resincronice
las integraciones. Para limpiar la instalación preservando los datos, usa
`norma uninstall` (añade `--purge` solo para borrar `~/.norma`).

### 3.2. Suite de pruebas

Ejecutar desde `NORMA/`:

```bash
python -m pytest tests/ -v
python -m pytest tests/test_domain.py -v
python -m pytest tests/test_norma.py -v
python -m pytest tests/test_auditoria.py -v
```

La suite de referencia documentada contiene 481 pruebas (verificable con `pytest`). Esta cifra es orientativa y debe contrastarse con el resultado real de la ejecución.

### 3.3. Verificaciones previas a la entrega

Ejecutar desde `NORMA/`:

```bash
python -m compileall norma
python -m norma --modo vibecoding auditar documentacion --repo ..
python -m norma --modo vibecoding auditar seguridad --repo ..
python -m norma --modo vibecoding verificar --repo ..
```

Las verificaciones deben seleccionarse según el alcance y el impacto de los cambios. No declarar resultados satisfactorios sin disponer de evidencias de ejecución.

## 4. Arquitectura y criterios técnicos

- **Dependencias de ejecución:** prioridad a la biblioteca estándar de Python. El diseño de referencia no requiere dependencias externas en tiempo de ejecución.
- **Compatibilidad:** Python 3.9 o superior.
- **Esquema de salida determinista:** versión 1. Los comandos generan JSON con los campos:
  `version`, `tipo`, `estado`, `resumen`, `incidencias` y `evidencia`.
- **Modos de ejecución:**
  - `vibecoding`: salida compactada, orientada a agentes y consumo reducido de contexto.
  - `governance`: salida completa, orientada a supervisión y gobernanza.
- **Servidor MCP:** transporte estándar por entrada/salida (`stdio`). La implementación actual expone 20 herramientas. Ejecución mediante:

```bash
python -m norma.mcp.server
```

### 4.1. Principios de arquitectura

- Priorizar soluciones deterministas, reproducibles y verificables.
- Separar la lógica de negocio, los datos, los esquemas y las políticas de autorización.
- Evitar condiciones y funciones específicas cuando el comportamiento pueda resolverse mediante datos estructurados y lógica genérica.
- No convertir datos o configuraciones en código ejecutable arbitrario.
- Mantener la integridad, trazabilidad y procedencia de los datos.
- No introducir dependencias externas sin justificación técnica y evaluación de impacto.
- Mantener la compatibilidad de las interfaces y contratos existentes, salvo modificación expresamente justificada y documentada.
- Las funcionalidades planificadas no deben presentarse como implementadas.

## 5. Estructura del repositorio

Estructura de referencia del componente ejecutable:

```text
NORMA/
├── norma/
│   ├── cli.py             # Comandos CLI y punto de entrada
│   ├── core/              # Esquema de salida, memoria de ejecuciones,
│   │                      # configuración y operaciones Git
│   ├── analyzers/         # Analizadores de seguridad, documentación,
│   │                      # duplicaciones, cambios y diagnóstico
│   ├── domain/            # Modelos de dominio: entidades, estados y relaciones
│   ├── persistence/       # Repositorios SQLite y migraciones
│   ├── mcp/               # Servidor MCP
│   └── runners/           # Baterías de pruebas y controles de entrega
├── tests/                 # Pruebas automatizadas
└── scripts/               # Herramientas auxiliares
```

Directorios principales de la raíz:

```text
UNIVERSALES/
TECNOLOGIAS/
PROCEDIMIENTOS/
VERIFICACION/
docs/
docs/DECISIONES/
NORMA/
```

La estructura anterior es una referencia de organización. Antes de crear, mover o eliminar componentes, comprobar la estructura real del repositorio y respetar las decisiones arquitectónicas vigentes.

## 6. Reglas de desarrollo

### 6.1. Contribuciones y Git

- Los commits deben incluir la firma DCO:

```bash
git commit -s -m "Descripción del cambio"
```

- Los mensajes de commit deben redactarse en el idioma efectivo del proyecto.
- El idioma predeterminado es español.
- Mantener commits de propósito único, con mensajes claros y descriptivos.
- No modificar el historial compartido ni realizar operaciones destructivas sin autorización cuando corresponda.

### 6.2. Dependencias

- Priorizar la biblioteca estándar de Python.
- Toda dependencia externa nueva debe justificarse.
- Evaluar mantenimiento, seguridad, licencia, compatibilidad, superficie de ataque y necesidad real.
- No introducir dependencias que puedan sustituirse razonablemente por funcionalidades existentes sin una justificación técnica.

### 6.3. Seguridad y protección de datos

- No incorporar secretos, credenciales, tokens ni datos sensibles a código, configuraciones, documentación o historial Git.
- No imprimir ni registrar credenciales durante las operaciones.
- Utilizar GitHub Token Manager para las operaciones Git/GitHub que requieran autenticación:

  https://github.com/Ydalgo/GitHub-Token-Manager

- Respetar los controles de seguridad, privacidad, criptografía, licencias y procedencia.
- No debilitar verificaciones existentes para facilitar una implementación o reducir consumo de tokens.
- No considerar las afirmaciones del agente como evidencia de seguridad.
- Las excepciones deben seguir el procedimiento autorizado, conservar su justificación y disponer de trazabilidad.

### 6.4. Documentación

- Actualizar la documentación afectada por cada cambio.
- Actualizar `CHANGELOG.md` cuando corresponda.
- Mantener coherencia entre documentación, código, configuración, pruebas y funcionalidades realmente disponibles.
- No documentar como implementadas funcionalidades que únicamente estén planificadas.
- Mantener el idioma efectivo del proyecto en toda la documentación generada o modificada.

### 6.5. Pruebas y verificaciones

- Ejecutar las pruebas pertinentes antes de entregar los cambios.
- Ejecutar las verificaciones adicionales exigidas por el impacto de la modificación.
- La integración continua contempla compilación, auditorías, detección de secretos y comprobación DCO.
- No declarar una prueba superada si no se ha ejecutado o no existe evidencia verificable.
- Si una comprobación no puede ejecutarse, indicar la limitación expresamente.
- Los cambios en normas, políticas, catálogos y verificadores deben comprobar que no introducen regresiones ni reducen controles existentes.

## 7. Contexto de trabajo y eficiencia

Antes de intervenir en el repositorio:

1. Ejecutar `norma contexto`.
2. Consultar las `normas_relevantes` y las `decisiones` aplicables.
3. Respetar el `nivel_sugerido` calculado por NORMA.
4. Consultar `INDICE.md` únicamente cuando el contexto disponible sea insuficiente.

### Niveles de intervención

- **Mínimo:** consultar las normas relevantes y realizar las comprobaciones esenciales sobre los cambios y los secretos afectados.
- **Normal:** realizar las verificaciones pertinentes al alcance de la modificación.
- **Crítico:** realizar todas las verificaciones aplicables y conservar las evidencias correspondientes.

El nivel mínimo nunca desactiva las protecciones universales, incluidas seguridad, privacidad, secretos, criptografía/PQC y DCO.

### Optimización del contexto y los recursos

- No releer documentación que ya esté disponible y siga vigente.
- No duplicar instrucciones nativas de la herramienta.
- No repetir comprobaciones cuyo resultado siga siendo válido para el mismo estado del código.
- Reutilizar pruebas, herramientas, procedimientos y resultados verificables.
- No cargar normas ajenas a la tarea.
- Priorizar consultas y respuestas estructuradas frente a la carga indiscriminada de documentación.
- Utilizar las interfaces CLI y MCP existentes antes de crear mecanismos alternativos.

**Orden de prioridades:**

1. Garantizar el cumplimiento de los requisitos aplicables.
2. Preservar seguridad, integridad, privacidad y trazabilidad.
3. Reducir el consumo de contexto, tokens y recursos sin debilitar las garantías anteriores.

## 8. Tareas habituales

| Tarea | Comando |
|---|---|
| Ejecutar un archivo de pruebas | `python -m pytest tests/test_norma.py -v` |
| Ejecutar una prueba concreta | `python -m pytest tests/test_norma.py::TestEsquemaV1 -v` |
| Comprobar límites de tamaño de archivos | `python scripts/check_ficheros_grandes.py --raiz .` |
| Generar SBOM | `python scripts/sbom.py --raiz .` |
| Consultar el registro de experimentos | `python scripts/registrar_experimento.py --help` |

Antes de utilizar un comando auxiliar, comprobar que el script existe y que sus argumentos siguen vigentes.

## 9. Entorno de desarrollo

- **Python:** 3.9 o superior.
- **Versión de referencia:** Python 3.12.
- **Sistemas operativos:** Windows y Linux.
- **GPU:** no necesaria.
- **Servicios en la nube:** no necesarios para las funciones esenciales.
- **Servicios externos:** no deben ser obligatorios para las funciones esenciales de NORMA.
- **Autenticación GitHub:** mediante GitHub Token Manager cuando corresponda.

Las funciones esenciales deben mantener su disponibilidad sin conexión cuando así lo establezcan los requisitos del proyecto.

## 10. Archivos importantes

| Archivo | Responsabilidad |
|---|---|
| `NORMA/pyproject.toml` | Configuración del paquete y puntos de entrada |
| `NORMA/norma/core/output.py` | Esquema determinista de salida, versión 1 |
| `NORMA/norma/domain/__init__.py` | Exportaciones del modelo de dominio |
| `docs/INVENTARIO_FASE0.md` | Inventario de arquitectura |
| `docs/DECISIONES/ADR-0003-rediseño-arquitectónico.md` | Decisiones del rediseño arquitectónico |
| `CHANGELOG.md` | Historial de cambios |

El esquema de salida versión 1 debe tratarse como un contrato estable. Cualquier modificación requiere analizar compatibilidad, consumidores afectados, migraciones y pruebas correspondientes.

## 11. Criterio general de actuación

El agente debe trabajar como parte del proyecto NORMA, no como un generador de código independiente.

Por tanto:

- Debe comprender el contexto antes de modificar.
- Debe respetar las decisiones arquitectónicas y normativas existentes.
- Debe utilizar las capacidades ya implementadas.
- Debe distinguir entre funcionalidades existentes, en desarrollo y planificadas.
- Debe justificar los cambios estructurales y las nuevas dependencias.
- Debe preservar la información, la trazabilidad y la integridad.
- Debe verificar los resultados y comunicar las limitaciones.
- Debe hablar, configurar, documentar y programar en el idioma efectivo del proyecto.

**Principio rector:** NORMA debe evolucionar mediante soluciones reutilizables, datos estructurados y verificaciones reproducibles, evitando complejidad innecesaria y sin sacrificar garantías por eficiencia.