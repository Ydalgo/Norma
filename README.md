# NORMA

**Normativa Operativa y de Referencia para el Modelado y Desarrollo de Aplicaciones.**

Estandar universal y propio de ingenieria de software para iniciar proyectos, unificar criterios y verificar el trabajo de personas y agentes de IA con el minimo gasto de tokens.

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

## Inicio rapido

```bash
cd NORMA
python -m pip install -e .

# Analizar el proyecto
norma --modo vibecoding contexto
norma --modo vibecoding cambios
norma --modo vibecoding verificar

# Auditorias y entrega
norma --modo vibecoding auditar documentacion
norma --modo vibecoding auditar seguridad
norma --modo vibecoding preparar entrega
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

## Personalizacion por proyecto

Cada proyecto puede definir su propia capa en `.norma/config.json`:

```bash
norma --modo vibecoding personalizar --proyecto "Equipo Sueco" --config config.json
```

La capa admite glosario, estructuras y criterios propios sin modificar el modelo central.

## Estado

- Fase 0 (fundacion): completada.
- Fase 1 (contenido semilla): completada.
- Fase 2 (funciones de normas): completada, con 13 comandos, MCP, API formal, personalizacion y medicion de tokens.
- Fase 3 (adopcion): en curso.

Consulta el [roadmap](docs/ROADMAP.md) y la [auditoria de seguridad](docs/AUDITORIA_SEGURIDAD.md).

## Licencia

GNU Affero General Public License v3.0. Consulta [LICENSE](LICENSE).
