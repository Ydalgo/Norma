# Guía de personalización de NORMA

NORMA permite adaptar su comportamiento a cada proyecto y entorno sin tocar el código fuente, separando dos ficheros declarativos y respetando una frontera estricta de controles inmutables.

## 1. Jerarquía de precedencia

De menor a mayor prioridad:

1. **Valores por defecto canónicos** (`NORMA/norma/dependencias.py`).
2. **Preferencias globales del usuario** (`~/.norma/preferencias.json`, respeta `NORMA_HOME`).
3. **Preferencias del proyecto** (`<repo>/.norma/preferencias.json`).
4. **Configuración técnica del proyecto** (`<repo>/.norma/config.json`).

## 2. Preferencias de usuario (`preferencias.json`)

Gestionadas con `norma preferencias {mostrar,init,fijar,restablecer}`:

| Clave | Tipo | Defecto | Descripción |
|---|---|---|---|
| `idioma` | `string` | `es-ES` | Idioma efectivo del proyecto y los agentes. |
| `pais` | `string` | `ES` | País de referencia normativa. |
| `licencia_preset` | `string` | `dual-eupl-agpl-only` | Preset de licencia aplicado por `norma licencia`. |
| `licencia_spdx` | `string` | `EUPL-1.2 OR AGPL-3.0-only` | Identificador SPDX declarado. |
| `autor` | `string` | `Autor del proyecto` | Titular de derechos usado en plantillas. |
| `anio` | `int` | Año actual | Año de copyright. |
| `auto_actualizar` | `bool` | `true` | Comprobación automática periódica (TTL). |
| `auto_integraciones` | `bool` | `true` | Sincronización automática de plantillas en agentes. |
| `puerto_preferido` | `int \| null` | `null` | Puerto preferido para servicios locales. |

## 3. Configuración técnica del proyecto (`.norma/config.json`)

Validada y editable con:

```bash
norma config validar --repo .
norma config mostrar --repo .
norma config fijar perfil estricto --repo .
norma config fijar estructura.nivel basica --repo .
```

| Clave | Tipo | Descripción |
|---|---|---|
| `proyecto` | `string` | Nombre identificador del proyecto. |
| `perfil` | `string` | Perfil de exigencia: `estricto`, `estandar` (defecto) o `legacy`. |
| `exclude_paths` / `rutas_excluidas` | `list[str]` | Patrones glob excluidos del recorrido general. |
| `estructura` | `object` | Nivel de estructura documental (`{"nivel": "basica" \| "completa"}`). |
| `equivalencias` / `documentacion` | `dict \| list` | Rutas alternativas equivalentes a documentos obligatorios. |
| `seguridad` | `object` | `excluir` (sin comodines `*`/`**`), `excepciones_cripto` (con caducidad y responsable), `sbom`. |
| `arquitectura` | `object` | Límites de archivo/función y modo `legacy`/baseline. |
| `verificar` | `object` | `comandos`, `timeout`, `dev_tools` (opt-in). |
| `baterias` | `object` | Comandos personalizados para baterías (`REGRESION`, `FUNCIONALES`, etc.). |
| `memoria` | `object` | Retención (`max_runs`, defecto `1000`). |
| `ficheros_grandes` | `object` | Umbrales de advertencia y error. |
| `roadmap_solo_lectura` | `bool` | Convierte deriva de roadmap/changelog en aviso informativo. |
| `mcp` | `object` | Opciones del servidor MCP (también vía `NORMA_MCP_PERFIL=compacto`). |
| `glosario`, `estructuras`, `criterios` | `dict / list` | Capa de personalización gestionada por `norma personalizar`. |

## 4. Perfiles de exigencia

- **`estricto`:** máxima exigencia; pensado para proyectos nuevos o críticos (`bloquear_advertencias`, `exigir_sello`, `exigir_bump_en_codigo`).
- **`estandar`** *(defecto)*: gates bloqueantes activos y trinquete arquitectónico sin bloquear deuda heredada congelada.
- **`legacy`:** adopción gradual en repositorios antiguos sin permitir regresiones nuevas.

## 5. Reglas locales por proyecto (`.norma/reglas/*.json`)

Cualquier proyecto puede añadir reglas declarativas propias en `.norma/reglas/`:

```json
[
  {
    "id": "PRJ-001",
    "descripcion": "Todo servicio debe incluir archivo RUNBOOK.md",
    "severidad": "advertencia",
    "requiere_archivo": "docs/RUNBOOK.md"
  },
  {
    "id": "PRJ-002",
    "descripcion": "Prohibido usar print() de depuracion en src/",
    "severidad": "error",
    "archivos": "src/**/*.py",
    "patron_prohibido": "\\bprint\\("
  }
]
```

Se evalúan automáticamente con `norma config validar`.

## 6. Controles inmutables (no excepcionables)

NORMA rechaza en código (`CFG-001`, `CFG-003`) cualquier intento de:

- Desactivar seguridad, secretos, criptografía postcuántica o DCO (`desactivar_seguridad`, `desactivar_pqc`, `desactivar_dco`, `desactivar_secretos`, `omitir_*`).
- Introducir comodines totales (`*`, `**`, `**/*`, `.`) en `seguridad.excluir`.

## 7. Documentos relacionados

- [INDICE.md](../INDICE.md)
- [README.md](../README.md)
- [UNIVERSALES/seguridad.md](../UNIVERSALES/seguridad.md)
- [PROCEDIMIENTOS/gestion_excepciones_seguridad.md](../PROCEDIMIENTOS/gestion_excepciones_seguridad.md)
