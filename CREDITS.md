# Créditos y agradecimientos

NORMA es un proyecto de **Ydalgo**: normativa operativa y herramienta de
verificación para el desarrollo de software asistido por IA.

## Desarrollo asistido por IA

El proyecto se ha construido con un flujo de desarrollo agéntico. La mayor parte
del trabajo se realizó con:

| Herramienta / modelo | Aporte |
|---|---|
| **OpenCode** | Arnés de desarrollo agéntico utilizado para construir, verificar y publicar el proyecto. |
| **Flint40b Free** | Modelo principal durante la mayor parte del desarrollo. |
| **DeepSeekV4.1 Flash Free** | Modelo de apoyo para análisis, implementación y revisión. |
| **Kimi K3** | Modelo de apoyo para la Fase 2.1: coherencia documental, suite de pruebas y sincronización de la API/MCP. |
| **ChatGPT (OpenAI)** | Revisión de seguridad y diseño de NORMA-SEC-001. ENS ALTA, funcionamiento offline y criptografía híbrida/PQC. Auditorías, verificaciones y cumplimiento normativo. |
| **Muse Ember 1.1** | Implementación de las correcciones P0–P3 de la auditoría completa, modo vibecoding con compactación, verificar real, norma de límite de ficheros y consolidación NORMA-SEC-001 Fase 1 (2026-12-10/11). |
| **NVIDIA Nemotron 3.5 Lightning 30B-A3B-NVFP4** | Colaborador técnico en el flujo vibecoding del proyecto. |
| **NVIDIA Nemotron 3 Ultra 550B A55B** | Colaborador técnico en rediseño estructural del proyecto (fase 0 descubrimiento y arquitectura). |
| **Google Antigravity (Google DeepMind)** | Aplicación/entorno agéntico utilizado para desarrollo, auditoría y publicación en flujo vibecoding. |
| **Gemini Neon / Gemini Helium (Google DeepMind)** | Modelos de colaboración técnica en `NORMA-DEV`, `ADR-0005`/`ADR-0006`, correcciones `P0`–`P3` y modularización de `cli`, `mcp`, `catalog`, `actualizador`, `security`, `verificar` y `auditor`. |

## Tecnologías y lenguajes utilizados

En todo proyecto que adopte el estándar NORMA —en especial con flujo
vibecoding— deben documentarse los elementos técnicos empleados, para
garantizar la reproducibilidad y el mantenimiento futuro.

| Categoría | Elemento | Versión / Observación |
|---|---|---|
| **Lenguaje de programación** | Python | 3.12 (entorno de referencia de NORMA) |
| **Sistema operativo** | Windows / Linux | Según el entorno de desarrollo |
| **Modelo de IA** | OpenCode | Arnés de desarrollo agéntico |
| **Modelo de IA** | Flint40b Free | Modelo principal |
| **Modelo de IA** | DeepSeek V4.1 Flash Free | Modelo de apoyo |
| **Modelo de IA** | Kimi K3 | Modelo de apoyo para coherencia y pruebas |
| **Modelo de IA** | ChatGPT (OpenAI) | Revisión de seguridad y diseño NORMA-SEC-001. ENS ALTA, offline, criptografía híbrida/PQC. Auditorías y cumplimiento. |
| **Modelo de IA** | Muse Ember 1.1 | Implementación P0–P3, verificar real y NORMA-SEC-001 |
| **Modelo de IA** | NVIDIA Nemotron 3.5 Lightning 30B-A3B-NVFP4 | Colaborador técnico en el flujo vibecoding |
| **Modelo de IA** | NVIDIA Nemotron 3 Ultra 550B A55B | Colaborador técnico en rediseño estructural (fase 0) |
| **Aplicación / Entorno IA** | Google Antigravity (Google DeepMind) | Entorno agéntico de desarrollo vibecoding |
| **Modelo de IA** | Gemini Neon / Gemini Helium (Google DeepMind) | `NORMA-DEV`, `ADR-0005`/`ADR-0006`, correcciones `P0`–`P3` y modularización |
| **Herramientas complementarias** | Git / GitHub | Control de versiones y colaboración |
| **Herramientas complementarias** | Ruff | Linting (`ruff check`) y formateo de código |

## Responsabilidad

Las decisiones de diseño, la revisión final y la responsabilidad del proyecto
corresponden a **Ydalgo**. Los modelos y herramientas se citan como colaboradores
técnicos, no como autores legales.

## Colaboración con flujo vibecoding

NORMA está diseñado para ser utilizado por agentes de IA (vibecoding). Todo lo
implementable en código debe implementarse en código: el modelo solo debe
entrar donde la programación no pueda dar una solución precisa. Reglas
automáticas de incorporación:

1. **Tecnologías no documentadas:** si un modelo IA introduce una tecnología,
   lenguaje o herramienta no cubierta por las normas actuales, debe agregarla
   a la tabla anterior, con su función y versión.
2. **Partes del estándar no modificables:** los núcleos del estándar (esquema
   v1 y tipos de salida, salida determinista, licencia dual EUPL-1.2 /
   AGPL-3.0-only, DCO para contribuciones) no pueden ser modificados por
   el agente IA. Cualquier cambio debe proponerse como ADR o issue para
   revisión humana.
3. **Nuevas normas por proyecto:** lo que el proyecto necesite y no esté en
   las normas universales se propone en `docs/ROADMAP.md`, no se improvisa en
   el código sin documentar.
4. **Atribución obligatoria:** todo **proveedor**, **modelo de IA**,
   **aplicación/arnés de vibecoding** o tecnología empleada durante el
   desarrollo debe incorporarse como colaborador técnico en `CREDITS.md`
   (agradecimientos). Omitir citas para ahorrar tokens está prohibido; la
   documentación adecuada es un requisito obligatorio de la norma.

## Licencia

NORMA se distribuye bajo **licencia dual**: **EUPL-1.2** o
**AGPL-3.0-only**, a elección del usuario. Consulta
[LICENSING.md](LICENSING.md) para la comparación y los textos completos en
[LICENSES/EUPL-1.2.txt](LICENSES/EUPL-1.2.txt) y
[LICENSES/AGPL-3.0-only.txt](LICENSES/AGPL-3.0-only.txt).

La atribución y el uso de marcas se detallan en
[ATTRIBUTION.md](ATTRIBUTION.md), [NOTICE](NOTICE) y
[TRADEMARK.md](TRADEMARK.md).

## Apoyo voluntario

Si el proyecto te resulta útil, puedes invitarme a un café:

[![Invítame a un café](https://img.shields.io/badge/%E2%98%95%20Invitame%20a%20un%20caf%C3%A9-PayPal-00457C?logo=paypal&logoColor=white)](https://paypal.me/ydalgo)