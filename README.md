# NORMA

**Normativa Operativa y de Referencia para el Modelado y Desarrollo de Aplicaciones.**

Marco normativo y **motor determinista de verificación y flujos (DAG)** para construir, auditar y entregar software con personas y agentes de IA: **contrato previo antes de programar, ejecución paralela/condicional sin delegar el control al modelo y salidas adaptativas para ahorrar tokens.**

[![License: EUPL-1.2 or AGPL-3.0-only](https://img.shields.io/badge/License-EUPL--1.2%20%7C%20AGPL--3.0--only-blue.svg)](LICENSES/)
[![DCO 1.1](https://img.shields.io/badge/DCO-1.1-brightgreen.svg)](CONTRIBUTING.md)
![Python](https://img.shields.io/badge/Python-%E2%89%A53.9-blue.svg)
![Dependencias](https://img.shields.io/badge/deps%20runtime-0%20externas-brightgreen.svg)
[![Invítame a un café](https://img.shields.io/badge/%E2%98%95%20Inv%C3%ADtame%20a%20un%20caf%C3%A9-PayPal-00457C?logo=paypal&logoColor=white)](https://paypal.me/ydalgo)

## ¿Qué problema resuelve?

En proyectos asistidos por IA, lo más caro no es escribir código: es **descubrir al final que se incumplieron normas, encadenar decenas de comandos a mano o inundar la ventana de contexto con salidas irrelevantes**.

NORMA ataca ese problema con dos piezas complementarias:

1. **Cuerpo normativo en tres niveles** (`DEV-CORE`, `DEV-LANG` para 14 lenguajes y `DEV-TOOL`/`DEV-SEC`), junto con estándares universales (`UNIVERSALES/`), procedimientos (`PROCEDIMIENTOS/`) y verificación (`VERIFICACION/`).
2. **Motor ejecutable determinista (`norma`)** en biblioteca estándar de Python (`>= 3.9`, **0 dependencias externas en runtime**) con interfaz CLI y servidor MCP (`stdio`):
   - **Contrato previo *shift-left* (`norma preflight`):** devuelve 0–8 reglas verificables con ID (y `[]` en tareas triviales), con `fast_path` y `flujo` (`unico`/`separado`), sin reescribir el prompt humano.
   - **Orquestación de flujos (`norma ejecutar --flujo`):** ejecuta flujos declarativos (`rapido`, `cambios`, `entrega`, `publicacion`) en secuencia, en paralelo (auditorías de solo lectura con caché compartida) y con operadores condicionales cerrados (sin `eval`). Ningún paso omitido se cuenta como superado.
   - **Salidas adaptativas (`--detalle {minimo,resumen,completo}`):** recorta el *contenido* emitido por stdout mientras conserva el resultado completo en `.norma/runs.jsonl` para consulta bajo demanda (`norma resultados <run_id> [--incidencia ID]`).
   - **Auditoría modular real (`norma auditar arquitectura`):** cohesión, ciclos de imports, duplicación, trinquete legacy (`--generar-baseline`), detección de sobre-fragmentación y **`ARQ-012`** (wrappers pasamanos y pares guardia+acción fusionables).
   - **Seguridad multilenguaje (`norma auditar seguridad`):** secretos, inyección de prompts, excepciones y patrones criptográficos débiles en Python, JS/TS, Java, Go, Rust, C# y PHP.
   - **Integridad y trazabilidad:** `sello` (`sello/v1`), `sbom` (SPDX 2.3), `doc-tecnico generar` (documento técnico local oculto de GitHub), `roadmap sync` y `normativa` (TTL 24 h).

> **Principio rector:** los tokens se usan para razonar, no para repetir comprobaciones, descubrir comandos ni leer archivos que un programa determinista puede verificar.

## Arquitectura de estándares (`NORMA-DEV`)

- **Nivel 1 — Universal (`DEV-CORE`):** `UNIVERSALES/arquitectura_modular.md`, `seguridad.md`, `criptografia.md`, `documentacion.md`, entre otros.
- **Nivel 2 — Por lenguaje (`DEV-LANG`, fichas `LANG-001`..`LANG-014`):** Python, TypeScript, JavaScript, Rust, C, C++, C#, Java, Go, PHP, SQL, HTML, CSS y Shell (`TECNOLOGIAS/`).
- **Nivel 3 — Ecosistema y herramientas (`DEV-TOOL` / `DEV-SEC`):** detección automática según el repositorio en `norma contexto`.

## Inicio rápido

### Instalación en 1 paso

- **Windows (PowerShell):**
  ```powershell
  .\instalar.ps1
  ```
- **Linux / macOS:**
  ```bash
  bash instalar.sh
  ```

Ambos scripts comprueban **Git** (dependencia obligatoria: lo detectan, descargan/instalan vía gestor nativo si falta y aplican configuración básica segura sin inventar identidad DCO) y Python `>= 3.9`, instalan `NORMA` en modo global no-editable (evita bloqueos en sandboxes), ejecutan `norma integrar --save-root` y validan el entorno con `norma doctor`. Consulta [DEPENDENCIAS.md](DEPENDENCIAS.md) para el detalle completo.

### Flujo diario recomendado

```bash
# 1. Contrato previo (antes de programar)
norma preflight --tarea "Añadir validación de tokens" --archivos src/auth.py

# 2. Ejecución de flujo determinista con salida mínima
norma --detalle minimo ejecutar --flujo cambios

# 3. Inspeccionar un run o incidencia concreta bajo demanda
norma resultados --limit 5
norma resultados <run_id> --incidencia SEC-001
```

### Auditorías, entrega y gobernanza

```bash
norma contexto                      # Normas relevantes, decisiones y nivel sugerido
norma auditar arquitectura          # Modularidad, ciclos, duplicación, ARQ-012 y trinquete
norma auditar seguridad             # Secretos, cripto débil multilenguaje e inyecciones
norma auditar documentacion         # Integridad documental y DOC-TEC-001/002/003
norma auditar codigo                # Duplicación de constantes (fuente única)
norma ejecutar --flujo entrega      # Flujo completo de entrega (auditorías en paralelo)
norma ejecutar --flujo publicacion  # Incluye arquitectura antes de publicar
norma doc-tecnico generar --repo .  # Regenera docs/DOCUMENTO_TECNICO_LOCAL.md (gitignored)
norma sello generar                 # Manifiesto de integridad sello/v1
norma sbom generar                  # SBOM SPDX 2.3
norma normativa comprobar           # Seguimiento de fuentes normativas (TTL 24 h)
```

### Pipeline único de publicación

Para proyectos con o sin paquete Python (`base` / `con_paquete` autodetectados):

```bash
python scripts/publicar_norma.py -m "Descripción del cambio"
```

Ejecuta en secuencia: pre-gate (`flujo entrega` + `pytest`) → `versionar` (`VER-014`) → `sbom_generar` → `render` → `roadmap_sync` → `sello_generar` → `gtm ship --all -m "..."` → *(si hay `pyproject.toml`)* `pip install --no-build-isolation --no-deps` → *(si es NORMA)* `norma integrar --save-root` → `norma doc-tecnico generar --repo .`. Admite `--nivel {parche,menor,mayor}`, `--dry-run`, `--sin-pregate`, `--sin-pruebas`, `--sin-versionar`, `--sin-ship` y `--sin-paquete`.

### Personalización

Consulta la guía completa en [docs/PERSONALIZACION.md](docs/PERSONALIZACION.md) (`norma config validar|mostrar|fijar`, `norma preferencias`, perfiles `estricto`/`estandar`/`legacy` y reglas locales `.norma/reglas/*.json`).

## Contrato de salida (`norma/v1`)

```json
{
  "schema": "norma/v1",
  "ok": true,
  "version": 1,
  "tipo": "verificacion",
  "estado": "ok",
  "resumen": {"verificados": 12, "superados": 12, "fallidos": 0, "advertencias": 0},
  "incidencias": [],
  "evidencia": {}
}
```

Flags globales CLI: `--modo {vibecoding,governance}` (por defecto `vibecoding`), `--detalle {minimo,resumen,completo}`, `--compact`, `--pretty`, `--repo <ruta>`, `-V/--version`.

## Integración con agentes (MCP)

El servidor MCP usa transporte `stdio` y expone **26 herramientas** (20 heredadas + 6 capacidades consolidadas según [ADR-0007](docs/DECISIONES/ADR-0007-motor-flujos-y-detalle.md)). Con `NORMA_MCP_PERFIL=compacto` expone únicamente las 6 capacidades consolidadas para ahorrar contexto:

```bash
python -m norma.mcp.server
```

```json
{
  "mcpServers": {
    "norma": {
      "command": "python",
      "args": ["-m", "norma.mcp.server"],
      "cwd": "ruta/al/proyecto/NORMA"
    }
  }
}
```

## Autenticación con GitHub (`gtm`)

Para operaciones `git` y `gh` autenticadas, el estándar utiliza [GitHub Token Manager](https://github.com/Ydalgo/GitHub-Token-Manager), evitando exponer tokens en historial, configuración del repo o prompts:

```bash
gtm status
gtm ship --all -m "Descripción del cambio"
gtm exec -- gh api user
```

Consulta [Proyectos colaborativos](UNIVERSALES/seguridad.md#proyectos-colaborativos) para el flujo con credenciales individuales y firma DCO.

## Contenido del repositorio

| Ruta | Responsabilidad |
|---|---|
| `UNIVERSALES/` | Normas obligatorias para cualquier proyecto (`seguridad`, `criptografia`, `arquitectura_modular`, `documentacion`, …) |
| `TECNOLOGIAS/` | `NORMA_DEV.md` y fichas `DEV-LANG` para 14 lenguajes |
| `PROCEDIMIENTOS/` | Verificación, auditoría, publicación y documentación |
| `VERIFICACION/` | Catálogo de pruebas, baterías y criterios de aceptación |
| `NORMA/` | Paquete Python ejecutable (CLI, motor DAG, analizadores, persistencia, servidor MCP y pruebas) |
| `scripts/` | Utilidades del repo (`publicar_norma.py`, `check_ficheros_grandes.py`, `sbom.py`, `verificar_dco.py`) |
| `docs/DECISIONES/` | ADRs vigentes ([ADR-0005](docs/DECISIONES/ADR-0005-modularidad-idiomatica-por-lenguaje.md), [ADR-0006](docs/DECISIONES/ADR-0006-convergencia-v1-v2.md), [ADR-0007](docs/DECISIONES/ADR-0007-motor-flujos-y-detalle.md)) |
| `docs/ROADMAP.md` | Estado actual y prioridades del proyecto |

## Personalización, licencias y adopción

```bash
norma adoptar --dry-run             # Plan no destructivo para normalizar un repo existente
norma licencia listar               # Presets disponibles (defecto: dual-eupl-agpl-only)
norma licencia aplicar --repo .     # Genera LICENSES/, LICENSE y REUSE.toml
norma estructura aplicar --repo .   # Estructura estándar de Git/GitHub
norma personalizar --proyecto "MiProyecto" --config config.json
```

## Decisiones y estado actual

- **Modularidad idiomática (`ADR-0005`):** los límites de líneas son señales de revisión, no objetivos; se corrigen tanto el monolito como la sobre-fragmentación sin contratos y las funciones fusionables (`ARQ-012`).
- **Convergencia v1/v2 (`ADR-0006`):** se estabiliza el runtime operativo y `norma/v1` antes de migrar persistencia avanzada.
- **Motor de flujos y detalle (`ADR-0007`):** Fases 1 y 2 implementadas (`--detalle`, `norma ejecutar --flujo`, `norma resultados`); Fase 3 (consolidación MCP) planificada.
- Consulta el [roadmap](docs/ROADMAP.md) y la [auditoría de seguridad](docs/AUDITORIA_SEGURIDAD.md).

## Contribuir

Cada commit debe incluir certificación DCO:

```bash
git commit -s -m "Descripción del cambio"
```

Consulta [CONTRIBUTING.md](CONTRIBUTING.md) y [DCO](DCO).

## Licencia

NORMA se distribuye bajo **licencia dual** disyuntiva (`EUPL-1.2 OR AGPL-3.0-only`):

- **[EUPL-1.2](LICENSES/EUPL-1.2.txt):** Licencia Pública de la Unión Europea, *copyleft* sin cláusula de red.
- **[AGPL-3.0-only](LICENSES/AGPL-3.0-only.txt):** GNU Affero General Public License v3.0, *copyleft* con cláusula de red para servicios SaaS.

Consulta [LICENSING.md](LICENSING.md), [ATTRIBUTION.md](ATTRIBUTION.md), [NOTICE](NOTICE) y [TRADEMARK.md](TRADEMARK.md).

## Créditos y agradecimientos

NORMA se ha construido con desarrollo asistido por IA (*vibecoding*). Principales herramientas, proveedores y modelos colaboradores:

| Herramienta / modelo | Aporte |
|---|---|
| **Google Antigravity** | Arnés agéntico utilizado para evolución arquitectónica, auditorías, motor de flujos y verificación. |
| **Gemini Neon / Gemini Helium (Google)** | Modelos utilizados en implementación, modularización, `NORMA-DEV`, `preflight`, `ARQ-012` y `ADR-0007`. |
| **OpenCode** | Arnés de desarrollo agéntico utilizado en etapas previas del proyecto. |
| **ChatGPT (OpenAI)** | Auditoría técnica externa, diseño de `NORMA-SEC-001` y propuesta del motor de flujos/detalle. |
| **Flint40b Free / DeepSeekV4.1 Flash Free / Kimi K3** | Modelos de apoyo durante fases iniciales, coherencia documental y suite de pruebas. |
| **Muse Ember 1.1** | Implementación P0–P3 y consolidación de `NORMA-SEC-001`. |
| **NVIDIA Nemotron (3.5 Lightning / 3 Ultra)** | Colaboradores técnicos en descubrimiento y arquitectura. |

El diseño, las decisiones y la responsabilidad del proyecto corresponden a **Ydalgo**. Consulta [CREDITS.md](CREDITS.md) para el detalle completo.

## Invítame a un café

NORMA es software libre, local y sin telemetría. Si te resulta útil y quieres apoyar su desarrollo:

[![Invítame a un café](https://img.shields.io/badge/%E2%98%95%20Inv%C3%ADtame%20a%20un%20caf%C3%A9-PayPal-00457C?logo=paypal&logoColor=white)](https://paypal.me/ydalgo)

---

[![Volver arriba](https://img.shields.io/badge/%E2%AC%86%EF%B8%8F%20Volver%20arriba-Inicio-555555)](#norma)
