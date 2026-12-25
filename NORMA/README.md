# Norma

Herramientas de eficiencia y verificacion para agentes de desarrollo.

Forma parte del estandar universal NORMA: aplica las normas mediante scripts
deterministas para que el agente gaste tokens razonando, no inspeccionando.

## Estado

Fase 2 completada: esquema de salida v1, 19 acciones de CLI (17 comandos), 17 herramientas MCP, API formal,
personalizacion por proyecto y medicion de tokens. Fase 2.1 en curso: coherencia y pruebas.

## Instalacion

```bash
cd NORMA
python -m pip install -e .
```

La instalacion registra dos ejecutables:

- `norma`: interfaz de linea de comandos.
- `norma-mcp`: servidor MCP por stdio.

Tambien se puede ejecutar sin instalar, desde `NORMA/`:

```bash
python -m norma --modo vibecoding contexto
python -m norma.mcp.server
```

En Windows hay lanzadores en `scripts/norma.ps1` y `scripts/norma.cmd`.

## Portabilidad, entorno y fuente unica

- `norma/dependencias.py` es la fuente unica de verdad para identidad, version,
  esquema de salida, rutas, nombres de ficheros, activos web, overrides y
  pilares del ecosistema.
- Variables de entorno soportadas: `NORMA_HOME` (carpeta base global; por
  defecto `~/.norma`), `GT_TOOLS_DIR` o `NORMA_TOOLS_DIR` (destino de pilares
  faltantes) y `GT_REPO_GT`, `GT_REPO_GTM`, `GT_REPO_NORMA` (URLs de
  repositorios del ecosistema).
- Los activos HTML, CSS y JS del informe estan separados y empaquetados en
  `norma/plantillas/web/`.
- Sin dependencias externas obligatorias en tiempo de ejecucion: funciona con
  biblioteca estandar de Python 3.9 o superior en Windows y Linux.
- `norma update --install-missing` instala los pilares faltantes (`gt`, `gtm`)
  y `norma doctor` diagnostica el entorno sin crear `.norma/` ni migrar bases.

## Contrato `norma/v1` y flags globales

Todas las salidas usan el sobre `norma/v1`: `schema`, `ok`, `version`, `tipo`,
`estado`, `resumen`, `incidencias` y `evidencia` (objeto/lista JSON real, sin
doble serializacion). `stdout` contiene un unico JSON valido; los avisos van a
`stderr`. En Windows se configura UTF-8 al inicio de `main()`.

Flags globales (antes del subcomando): `-V`/`--version`, `--compact`,
`--pretty`, `--envelope`, `--repo` y `--modo {vibecoding,governance}`.
`vibecoding` emite compacto por defecto y `governance` indentado; `--compact` y
`--pretty` sobrescriben el modo.

## Comandos

- `norma version`: version de NORMA, Python, plataforma y disponibilidad de `gt`, `gtm` y `git`.
- `norma doctor`: diagnostica Python, `.norma/`, migraciones SQLite en solo lectura, `git` y pilares del ecosistema.
- `norma update`: comprueba o ejecuta `git pull --ff-only`, sincroniza reglas obligatorias en agentes locales e instala/actualiza pilares (`--check`, `--no-pull`, `--no-integrations`, `--install-missing`, `--sync-ecosystem`, `--tools-dir`).
- `norma integrar`: instala o actualiza la regla de uso obligatorio de NORMA en los agentes locales detectados (`--check`, `--home`).
- `norma --modo vibecoding cambios`: analiza cambios con git y emite el esquema v1.
- `norma --modo vibecoding estado`: reporta el estado del repositorio.
- `norma --modo vibecoding contexto`: genera contexto resumido del proyecto.
- `norma --modo vibecoding verificar`: verifica los cambios y emite el veredicto (esquema v1).
- `norma --modo vibecoding auditar documentacion`: audita la integridad documental.
- `norma --modo vibecoding auditar seguridad`: audita seguridad y secretos.
- `norma --modo vibecoding diagnostico --log <RUTA>`: analiza errores y logs.
- `norma --modo vibecoding pruebas --bateria <CODIGO>`: ejecuta baterias predefinidas.
- `norma --modo vibecoding generar documento --tipo <TIPO> --destino <RUTA>`: genera documentos desde plantillas.
- `norma --modo vibecoding preparar entrega`: ejecuta el gate de entrega (verificar + documentacion + seguridad).
- `norma --modo vibecoding documentar`: genera y audita la documentacion del proyecto.
- `norma --modo vibecoding comparar --base <REF> --head <REF>`: compara cambios entre dos puntos del repositorio.
- `norma --modo vibecoding personalizar --proyecto <NOMBRE> --config <JSON>`: configura la capa por proyecto.
- `norma --modo vibecoding tokens --operacion <OPERACION>`: mide el ahorro de tokens (contexto|cambios|verificacion).
- `norma --modo vibecoding renombrar --map <JSON>`: renombra rutas y recodifica referencias.

## Ejecucion

```bash
python -m norma --modo vibecoding cambios
python -m norma --modo vibecoding contexto
python -m norma --modo vibecoding verificar
python -m norma --modo vibecoding auditar documentacion
python -m norma --modo vibecoding auditar seguridad
python -m norma --modo vibecoding pruebas --bateria CAMBIOS
python -m norma --modo vibecoding estado
python -m norma --modo vibecoding preparar entrega
python -m norma --modo vibecoding documentar
python -m norma --modo vibecoding comparar --repo . --base HEAD --head HEAD
python -m norma --modo vibecoding personalizar --proyecto "Equipo Sueco" --repo . --config config.json
python -m norma --modo vibecoding tokens --operacion contexto
```

Los comandos que emiten el esquema v1 devuelven codigo de salida `1` cuando hay
error o fallos verificados, lo que permite usarlos en integracion continua.

## MCP (integracion con agentes)

El servidor MCP en stdio se expone desde `norma/mcp/server.py` y puede conectarse
desde agentes como Antigravity o Codex:

```bash
python -m norma.mcp.server
```

Herramientas disponibles: `cambios`, `contexto`, `verificar`, `auditar_documentacion`, `auditar_seguridad`, `diagnostico`, `pruebas`, `generar_documento`, `estado`, `preparar_entrega`, `documentar`, `comparar`, `personalizar`, `licencia`, `estructura`, `tokens`, `adoptar` (17 en total; `renombrar` es exclusivo de CLI).

## Integracion obligatoria en agentes locales

`norma update` y `norma integrar` instalan de forma no destructiva e idempotente
un skill/plugin `norma` en los agentes locales detectados (OpenCode,
Antigravity, Codex, Claude Code, Cursor y DeepSeek Harness). Solo se escriben
archivos propios bajo `skills/norma`, `plugins/norma` y `rules/norma.mdc`; nunca
se sobrescriben `AGENTS.md`, `CLAUDE.md` ni configuraciones principales.

La regla instalada obliga a ejecutar `norma contexto` antes de intervenir y
`norma verificar`/`norma auditar documentacion`/`norma auditar seguridad` antes
de entregar, y a delegar en `gt` (tokens) y `gtm` (Git/GitHub) cuando esten
disponibles.

## Seguridad

- Herramienta local: no abre puertos ni realiza conexiones de red.
- El servidor MCP usa stdio y debe consumirse solo por procesos locales autorizados.
- No almacenar secretos en `.norma/config.json`, logs ni en la documentacion.
- `renombrar` valida que origen y destino permanezcan dentro del proyecto.
- Para `git`/`gh` contra GitHub se recomienda
  [GitHub Token Manager](https://github.com/Ydalgo/GitHub-Token-Manager):
  GitHub App acotada por repositorio como metodo habitual, sesion local cifrada
  con caducidad (`GTM_SESSION_TTL`), respaldo local append-only (`gtm backup`)
  y, en proyectos colaborativos, credenciales personales por persona con DCO
  (ver [UNIVERSALES/seguridad.md](../UNIVERSALES/seguridad.md#proyectos-colaborativos)).

## Licencia y créditos

NORMA se distribuye bajo **licencia dual EUPL-1.2 o AGPL-3.0-only**.
Consulta [LICENSING.md](../LICENSING.md), [ATTRIBUTION.md](../ATTRIBUTION.md)
y [TRADEMARK.md](../TRADEMARK.md).

Desarrollo asistido por IA con **OpenCode**, **Flint40b Free** y
**DeepSeekV4.1 Flash Free**. Consulta [CREDITS.md](../CREDITS.md) y el
[README principal](../README.md).

[![Invítame a un café](https://img.shields.io/badge/%E2%98%95%20Inv%C3%ADtame%20a%20un%20caf%C3%A9-PayPal-00457C?logo=paypal&logoColor=white)](https://paypal.me/ydalgo)

## Documentos relacionados

- [../README.md](../README.md)
- [../SIVP.md](../SIVP.md)
- [../CHECKLIST.md](../CHECKLIST.md)
- [../docs/ROADMAP.md](../docs/ROADMAP.md)
