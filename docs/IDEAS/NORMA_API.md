# NORMA API - Formalizacion de la API de normas (v1)

## 1. Proposito

Definir el contrato formal con el que la herramienta NORMA expone operaciones a agentes de desarrollo (Codex, Antigravity y otros), ya sea mediante comandos CLI o herramientas MCP, garantizando salidas deterministas y consumibles sin ambiguedad.

## 2. Principio rector

- Toda operacion emite el **esquema canonico v1**, siempre con la misma forma.
- El agente recibe JSON minimo y determinista; el informe completo a archivo es responsabilidad de fases posteriores.

## 3. Esquema canonico v1

```json
{
  "version": 1,
  "tipo": "cambios|contexto|verificacion|documentacion|seguridad|diagnostico|pruebas|generacion|estado|preparacion|comparacion|personalizacion|renombrado|tokens|licencia|estructura|adopcion|error",
  "estado": "ok|incidencias|error",
  "resumen": {
    "verificados": 0,
    "superados": 0,
    "fallidos": 0,
    "advertencias": 0
  },
  "incidencias": [
    {
      "identificador": "XXX-###",
      "tipo": "...",
      "severidad": "error|advertencia",
      "referencia": "...",
      "detalle": "..."
    }
  ],
  "evidencia": "..."
}
```

## 4. Operaciones y mapeo

| Operacion | Comando CLI | Tool MCP | Tipo canonico | Descripcion |
|---|---|---|---|---|
| Analisis de cambios | `cambios` | `cambios` | cambios | Estado git y archivos con cambios. |
| Contexto | `contexto` | `contexto` | contexto | Contexto resumido del proyecto. |
| Verificacion | `verificar` | `verificar` | verificacion | Cambios + comandos configurados ejecutados por codigo (`verificar.comandos`). |
| Documentacion | `auditar documentacion` | `auditar_documentacion` | documentacion | Integridad documental. |
| Auditoria de codigo | `auditar codigo` | `auditar_codigo` | codigo | Duplicacion de constantes entre ficheros. |
| Auditoria de arquitectura | `auditar arquitectura` | `auditar_arquitectura` | arquitectura | Modularidad, duplicacion, ciclos de imports, cohesion de entrypoints y pruebas de modulos nuevos. |
| Seguridad | `auditar seguridad` | `auditar_seguridad` | seguridad | Escaneo de secretos. |
| Diagnostico | `diagnostico` | `diagnostico` | diagnostico | Analisis de errores/logs. |
| Pruebas | `pruebas` | `pruebas` | pruebas | Ejecucion de baterias. |
| Generacion | `generar documento` | `generar_documento` | generacion | Generacion de documentos. |
| Estado | `estado` | `estado` | estado | Reporte de estado del repositorio. |
| Preparacion | `preparar entrega` | `preparar_entrega` | preparacion | Gate de entrega (verificar + documentacion + seguridad). |
| Comparacion | `comparar` | `comparar` | comparacion | Comparacion entre dos puntos git. |
| Personalizacion | `personalizar` | `personalizar` | personalizacion | Configuracion de capa por proyecto. |
| Renombrado | `renombrar` (solo CLI) | — | renombrado | Renombrado masivo con validacion de rutas. |
| Tokens | `tokens` | `tokens` | tokens | Ahorro de tokens de una operacion. |
| Licencia | `licencia listar` / `licencia aplicar` | `licencia` | licencia | Presets de licencia del proyecto (por defecto `dual-eupl-agpl-only`, estilo GuarIdA). |
| Estructura | `estructura aplicar` | `estructura` | estructura | Estructura estandar de git y GitHub. |
| Adopcion | `adoptar` | `adoptar` | adopcion | Normaliza un proyecto ya empezado (plan v1, no destructivo). |
| Sincronizacion roadmap | `roadmap sync` | `roadmap_sync` | roadmap_sync | Sincroniza `docs/ROADMAP.md` y `CHANGELOG.md` desde `.norma/project.db`. |

## 5. Reglas de interoperabilidad

- Toda operacion emite el envelope canonico v1.
- `estado` permitido: `ok`, `incidencias`, `error`.
- `severidad` permitido: `error`, `advertencia`.
- Prefijos de identificador por familia: GIT, DOC, SEC, EST, ERR, BAT, GEN, CMP, ENT, PER, TOK, LIC, EST, MCP, ADP, CTX, VER.
- Exit codes: `0` para `ok`/`incidencias` sin fallidos; `1` para `error` o cuando `resumen.fallidos > 0`; `2` para uso incorrecto de la CLI (argumentos invalidos). `renombrar` (solo CLI) emite el envelope v1 de tipo `renombrado` y sale con `1` si alguna operación no se aplica o si el mapa no se puede leer.
- Modo por defecto `vibecoding`: si una salida supera 20 incidencias, se emiten las 20 primeras y la `evidencia` incluye `resumen_compacto` (total, mostradas y grupos por detalle normalizado con cantidades y ejemplos); `tipo`, `estado` y `resumen` no cambian. `--modo governance` emite la lista completa. El servidor MCP aplica siempre la compactacion `vibecoding`.
- La auditoria documental aplica el perfil segun `estructura.nivel` en `.norma/config.json`: `basica` exige 12 documentos obligatorios; `completa` (o ausente/desconocido) exige los 21.
- `verificar` ejecuta los comandos de `verificar.comandos` en `.norma/config.json` (listas de argumentos sin shell; `verificar.timeout` en segundos, defecto 120, maximo 600) desde el repo y los incorpora al resumen y a la evidencia. Las baterias `COMPLETAS`/`PUBLICACION` fusionan `verificar` + auditoria documental + auditoria de seguridad con tipo `pruebas`.
- Cualquier bateria puede declarar comandos propios en `baterias.<NOMBRE>.comandos` (o la lista directamente) con `timeout` opcional; el ejecutor generico los corre sin shell y los suma al resultado (BAT-011..014). Sin comandos ni ejecutor interno, la bateria se reporta como no implementada (BAT-001).
- Memoria de runs: cada accion CLI/MCP registra una linea en `.norma/runs.jsonl` (`run_id`, `timestamp`, `proyecto`, `rama`, `tipo`, `estado`, `resumen`, `exit`, `bytes_salida`, `tokens_est`); retencion `memoria.max_runs` (defecto 1000). Es la base para medir eficiencia por ejecucion.
- `tokens` declara su metodologia en la evidencia: usados = estimacion `len(salida)/4`; base = corpus de texto versionado (contexto/verificacion) o ficheros cambiados (cambios), nunca un fijo. `contexto` emite ademas `normas_relevantes` (segun ficheros tocados; ampliable con `contexto.mapa`) y `decisiones` (ADR en `docs/DECISIONES/`).

## 6. Versionado

- Version `1` actual. Cualquier cambio breaking en el envelope o tipos requiere version `2`.

## 7. Modelo de amenaza del servidor MCP (`S7`)

- El servidor MCP (`python -m norma.mcp.server`) usa transporte `stdio` local y se ejecuta con los privilegios del usuario que lo lanza.
- Acepta rutas locales (`repo`, `log`, `destino`); no está diseñado ni debe exponerse en red sin autenticación, aislamiento adicional y control de acceso.
- Las herramientas con efectos de escritura (`adoptar`, `generar_documento`, `personalizar`, `licencia`, `estructura`, `roadmap_sync`) operan exclusivamente sobre la ruta indicada; `renombrar` permanece exclusivo de CLI por seguridad.

## 8. Estado actual

- Envelope canonico implementado y validado.
- CLI: comandos de nivel superior con contrato `norma/v1`.
- MCP expone 20 herramientas (sin `renombrar`, que es exclusivo de CLI por seguridad).
- Suite de pruebas en `NORMA/tests/` (unittest/pytest) ejecutada en CI.
