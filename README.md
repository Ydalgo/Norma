# NORMA

**Normativa Operativa y de Referencia para el Modelado y Desarrollo de Aplicaciones.**

Estandar universal y propio de ingenieria de software para iniciar proyectos, unificar criterios y verificar el trabajo de personas y agentes de IA con el minimo gasto de tokens.

[![License: EUPL-1.2 or AGPL-3.0-only](https://img.shields.io/badge/License-EUPL--1.2%20%7C%20AGPL--3.0--only-blue.svg)](LICENSES/)
[![DCO 1.1](https://img.shields.io/badge/DCO-1.1-brightgreen.svg)](CONTRIBUTING.md)
![Estado](https://img.shields.io/badge/estado-Fase%204.1%20en%20curso-green)
[![Invítame a un café](https://img.shields.io/badge/%E2%98%95%20Inv%C3%ADtame%20a%20un%20caf%C3%A9-PayPal-00457C?logo=paypal&logoColor=white)](https://paypal.me/ydalgo)

## Que es

NORMA combina dos piezas complementarias:

1. **Un cuerpo normativo en cuatro niveles**: normas universales, normas por tecnologia, procedimientos y verificacion.
2. **Una herramienta ejecutable (`norma`)**: scripts deterministas y un servidor MCP que aplican las normas sin obligar al agente a leer documentacion completa.

El principio de diseno es claro: **los tokens se usan para razonar, no para ejecutar tareas repetitivas ni inspeccionar archivos que un script puede verificar**.

## Contenido

- `AGENTS.md`: mandato, reglas permanentes y router de normas.
- `INDICE.md`: catalogo con carga selectiva.
- `AREAS.md`: catalogo del marco de proceso de desarrollo.
- `SIVP.md`: Sistema Integral de Verificacion y Pruebas.
- `CHECKLIST.md`: reglas de cumplimiento antes de commit o publicacion.
- `GLOSARIO.md`: vocabulario y terminos reservados.
- `UNIVERSALES/`: normas obligatorias para cualquier proyecto.
- `TECNOLOGIAS/`: normas especificas por tecnologia.
- `PROCEDIMIENTOS/`: verificacion, auditoria, publicacion y documentacion.
- `VERIFICACION/`: catalogo de pruebas, baterias y criterios de aceptacion.
- `NORMA/`: herramienta Python (CLI + MCP) con el esquema de salida determinista v1.
- `docs/`: roadmap, auditoria de seguridad, ideas de diseno y plantillas.
- `CREDITS.md`: creditos y agradecimientos del proyecto.
- `LICENSING.md`: licencia dual EUPL-1.2 / AGPL-3.0 y comparacion.
- `ATTRIBUTION.md`, `NOTICE` y `TRADEMARK.md`: atribucion, avisos y marcas.
- `CONTRIBUTING.md`: flujo de contribucion y firma DCO.
- `DCO`: certificacion de origen de las contribuciones.

## Inicio rapido (instalacion en 1 paso)

NORMA **no tiene dependencias externas en tiempo de ejecucion** (solo biblioteca estandar de Python `>= 3.9`).

- **Windows (PowerShell):**
  ```powershell
  .\instalar.ps1
  ```
- **Linux / macOS:**
  ```bash
  bash instalar.sh
  ```

Ambos scripts comprueban Python `>= 3.9`, instalan `NORMA` en modo global no-editable (recomendado para evitar bloqueos en sandboxes), ejecutan `norma integrar --save-root` y validan el entorno con `norma doctor`.

### Instalacion manual

```bash
python -m pip install ./NORMA --no-build-isolation --no-deps
python -m norma integrar --save-root --repo .

# Analizar el proyecto
norma --modo vibecoding contexto
norma --modo vibecoding cambios
norma --modo vibecoding verificar

# Auditorias, entrega y seguimiento normativo (cada 24 h)
norma --modo vibecoding auditar documentacion
norma --modo vibecoding auditar seguridad
norma --modo vibecoding preparar entrega
norma --modo vibecoding normativa comprobar
```

Tambien se puede ejecutar sin instalar, desde la carpeta `NORMA/`:

```bash
python -m norma --modo vibecoding contexto
```

Salida canonica (esquema v1):

```json
{
  "version": 1,
  "tipo": "verificacion",
  "estado": "ok",
  "resumen": {"verificados": 0, "superados": 0, "fallidos": 0, "advertencias": 0},
  "incidencias": [],
  "evidencia": "..."
}
```

## Integracion con agentes (MCP)

El servidor MCP usa stdio y expone las mismas operaciones que la CLI:

```bash
python -m norma.mcp.server
```

Ejemplo de configuracion para un cliente MCP:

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

## Autenticacion con GitHub

Para operaciones `git` y `gh` contra GitHub, el estandar recomienda
[GitHub Token Manager](https://github.com/Ydalgo/GitHub-Token-Manager):
gestiona la autorizacion OAuth y ejecuta los comandos sin exponer credenciales
en el historial, en la configuracion del repositorio ni en los prompts del agente.

Uso basico:

```powershell
& "<ruta>/lanzador.cmd" exec -- gh api user
& "<ruta>/lanzador.cmd" exec -- git push origin main
```

Si no hay sesion activa, `start` inicia la autorizacion por codigo de dispositivo.
Si el proyecto usa un perfil propio, se asocia una sola vez con `bind <perfil>`.
El metodo habitual es una GitHub App acotada por repositorio (`gtm app token --repo <owner/repo>`);
la sesion local caduca a la hora (`GTM_SESSION_TTL`) y antes de comandos destructivos
`gtm exec` sincroniza un respaldo local append-only (`gtm backup`).
En proyectos colaborativos cada persona usa sus propias credenciales y firma sus
commits con DCO; consulta
[Proyectos colaborativos](UNIVERSALES/seguridad.md#proyectos-colaborativos).

## Personalizacion por proyecto

Cada proyecto puede definir su propia capa en `.norma/config.json`:

```bash
norma --modo vibecoding personalizar --proyecto "Equipo Sueco" --config config.json
```

La capa admite glosario, estructuras y criterios propios sin modificar el modelo central.

La licencia y la estructura del repositorio también son configurables:

```bash
norma --modo vibecoding licencia listar
norma --modo vibecoding licencia aplicar --repo .
norma --modo vibecoding estructura aplicar --repo .
```

`licencia aplicar` sin preset aplica el estándar por defecto:
`dual-eupl-agpl-only` (doble licencia libre disyuntiva `EUPL-1.2 OR
AGPL-3.0-only`, estilo GuarIdA: textos en `LICENSES/`, aviso `LICENSE` con
SPDX y `REUSE.toml`). Otros presets: `dual-eupl-agpl`, `agpl-3.0`, `eupl-1.2`
y `mit`. La norma de criptografía postcuántica está en
[UNIVERSALES/criptografia.md](UNIVERSALES/criptografia.md).

## Estado

- Fase 0 (fundacion): completada.
- Fase 1 (contenido semilla): completada.
- Fase 2 (funciones de normas): completada, con 19 acciones de CLI (17 comandos), 17 herramientas MCP, API formal, personalizacion, medicion de tokens y adopcion de proyectos existentes.
- Fase 2.1 (coherencia y pruebas): completada.
- Fase 3 (adopcion): en curso; primer proyecto real mergeado: PR [Ydalgo/GitHub-Token-Manager#1](https://github.com/Ydalgo/GitHub-Token-Manager/pull/1) (merge commit `c256269`, 2026-12-10, CI verde); migración documental a las zonas mergeada en PR [Ydalgo/GitHub-Token-Manager#2](https://github.com/Ydalgo/GitHub-Token-Manager/pull/2) (merge commit `74ee4b8`, 2026-12-10, CI verde).

Consulta el [roadmap](docs/ROADMAP.md) y la [auditoria de seguridad](docs/AUDITORIA_SEGURIDAD.md).

## Contribuir

Las contribuciones son bienvenidas y se aceptan bajo la licencia dual del
proyecto. Cada commit debe incluir la certificación DCO:

```bash
git commit -s -m "Descripcion del cambio"
```

Consulta [CONTRIBUTING.md](CONTRIBUTING.md) para el flujo completo y [DCO](DCO)
para el texto de la certificación. Al abrir un pull request, GitHub muestra la
plantilla con el checklist, incluida la firma DCO.

## Licencia

NORMA se distribuye bajo **licencia dual**. El usuario puede elegir, para cada
uso, una de estas dos licencias de software libre:

- **EUPL-1.2** — Licencia Pública de la Unión Europea. Texto oficial en español,
  compatible con GPLv3/AGPLv3 y sin cláusula de red.
- **AGPL-3.0-only** — GNU Affero General Public License v3.0 o posterior.
  Añade la cláusula de red: quien ofrezca una versión modificada como servicio
  debe ofrecer su código fuente a los usuarios.

Ambas son *copyleft*: los derivados distribuidos deben mantener la licencia y
publicar su código fuente. La diferencia práctica es la protección frente al
SaaS. El proyecto es y será siempre OpenSource.

Consulta [LICENSING.md](LICENSING.md) para la comparación y la elección, y los
textos completos en [LICENSES/EUPL-1.2.txt](LICENSES/EUPL-1.2.txt) y
[LICENSES/AGPL-3.0-only.txt](LICENSES/AGPL-3.0-only.txt). La atribución se detalla en
[ATTRIBUTION.md](ATTRIBUTION.md) y [NOTICE](NOTICE); el uso de nombres y marcas,
en [TRADEMARK.md](TRADEMARK.md).

[![License: EUPL-1.2 or AGPL-3.0-only](https://img.shields.io/badge/License-EUPL--1.2%20%7C%20AGPL--3.0--only-blue.svg)](LICENSES/)

## Créditos y agradecimientos

Este proyecto se ha construido y evolucionado con desarrollo asistido por IA.
Las herramientas y modelos principales han sido:

| Herramienta / modelo | Aporte |
|---|---|
| **OpenCode** | Arnés de desarrollo agéntico utilizado para construir, verificar y publicar el proyecto. |
| **Flint40b Free** | Modelo principal durante la mayor parte del desarrollo. |
| **DeepSeekV4.1 Flash Free** | Modelo de apoyo para análisis, implementación y revisión. |
| **Kimi K3** | Modelo de apoyo para la Fase 2.1: coherencia documental, suite de pruebas y sincronización de la API/MCP. |
| **ChatGPT (OpenAI)** | Revisión de seguridad y diseño de NORMA-SEC-001. ENS ALTA, funcionamiento offline y criptografía híbrida/PQC. Auditorías, verificaciones y cumplimiento normativo. |
| **Muse Ember 1.1** | Implementación P0–P3 de la auditoría completa, verificar real y consolidación NORMA-SEC-001 (2026-12-10/11). |
| **NVIDIA Nemotron 3.5 Lightning 30B-A3B-NVFP4** | Colaborador técnico en el flujo vibecoding del proyecto. |
| **NVIDIA Nemotron 3 Ultra 550B A55B** | Colaborador técnico en rediseño estructural del proyecto (fase 0 descubrimiento y arquitectura). |

El diseño, las decisiones y la responsabilidad del proyecto corresponden a **Ydalgo**.
Consulta [CREDITS.md](CREDITS.md) para el detalle.

## Invítame a un café

NORMA es software libre (EUPL-1.2 o AGPL-3.0), local y sin telemetría. Si el proyecto te resulta
útil y quieres apoyar de forma voluntaria su desarrollo y las pruebas, puedes
invitarme a un café:

[![Invítame a un café](https://img.shields.io/badge/%E2%98%95%20Inv%C3%ADtame%20a%20un%20caf%C3%A9-PayPal-00457C?logo=paypal&logoColor=white)](https://paypal.me/ydalgo)

---

[![License: EUPL-1.2 or AGPL-3.0-only](https://img.shields.io/badge/License-EUPL--1.2%20%7C%20AGPL--3.0--only-blue.svg)](LICENSES/)
[![DCO 1.1](https://img.shields.io/badge/DCO-1.1-brightgreen.svg)](CONTRIBUTING.md)
![Estado](https://img.shields.io/badge/estado-Fase%204.1%20en%20curso-green)
[![Volver arriba](https://img.shields.io/badge/%E2%AC%86%EF%B8%8F%20Volver%20arriba-Inicio-555555)](#norma)
