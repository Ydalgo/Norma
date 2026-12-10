# Seguridad - Normas universales

## Proposito
Establecer las obligaciones universales de seguridad.

## Contenido
- No almacenar secretos en el repositorio.
- Autenticacion y permisos verificables.
- Escaneo de vulnerabilidades y secretos.
- Gestion segura de credenciales de GitHub.

## Reglas
- Prohibido el commit de secretos.
- Toda autenticacion y permiso debe ser verificable.
- Escaneos de vulnerabilidades en el pipeline.
- Las credenciales nunca se escriben en codigo, documentacion, informes ni historial de comandos.
- Todo almacenamiento y toda transmision/recepcion de datos debe usar criptografia postcuantica (ver [UNIVERSALES/criptografia.md](criptografia.md)).

## Autenticacion con GitHub

Para operaciones `git` y `gh` contra GitHub se recomienda
[GitHub Token Manager](https://github.com/Ydalgo/GitHub-Token-Manager):

- Ejecuta los comandos sin exponer credenciales al agente ni al historial.
- **Método habitual: GitHub App acotada por repositorio** con permisos mínimos
  (`gtm app token --repo <owner/repo> --perm contents=write`). El OAuth de
  cuenta completa (`start` / `login`) abarca todos los repositorios de la
  cuenta; GTM avisa de ese riesgo y lo reserva a la configuración inicial.
- La sesión local se guarda cifrada (DPAPI) fuera del repositorio y **caduca**
  (1 hora por defecto, `GTM_SESSION_TTL`); al caducar se reautoriza con `start`.
- Permite asociar un perfil por proyecto con `bind`.
- Antes de comandos destructivos, `gtm exec` sincroniza un **respaldo local
  doble append-only** (`gtm backup`: copia corta de 7 días y larga de 45 días);
  `gtm backup list|diff|restore` permite recuperar ficheros o ramas por error.
- `gtm setup` guía la primera configuración (GitHub App y copias de respaldo).
- `gtm git contrib-check` detecta si un repositorio exige DCO o CLA.

Flujo recomendado:

1. Ejecutar el comando a traves del lanzador del gestor:
   `"<ruta>/lanzador.cmd" exec -- <comando>`.
2. Si devuelve un error de configuracion, ejecutar `"<ruta>/lanzador.cmd" start`.
3. Mostrar al usuario la URL y el codigo de dispositivo; esperar la autorizacion.
4. No leer archivos de sesion, `.git/config` ni variables de entorno buscando credenciales.

## Proyectos colaborativos

Cuando varias personas (y agentes) trabajan en el mismo repositorio:

- **Credenciales personales e intransferibles.** Cada colaborador usa su propia
  instalacion de GTM, su propia sesion y sus propios perfiles. Nunca se
  comparten tokens, archivos `session*.dat`, claves `.pem` ni copias de respaldo
  entre personas o maquinas. Lo unico potencialmente compartible es el respaldo
  remoto cifrado de extremo a extremo (ADR-0008 de GTM), solo si la politica del
  equipo lo permite y cumple la norma postcuantica.
- **Minimo privilegio por proyecto.** La GitHub App se instala por
  organizacion/repositorio con los permisos minimos; el token de instalacion
  acotado es el metodo habitual de trabajo.
- **Un perfil por proyecto y persona.** Cada colaborador asocia la carpeta del
  proyecto a su perfil con `gtm bind <perfil>`; la asociacion es local
  (`projects.json`) y no contiene secretos.
- **Sesiones de corta duracion.** No se alarga el TTL de sesion en proyectos
  compartidos; al caducar, cada persona reautoriza con `start`.
- **DCO por persona.** Cada commit de un colaborador lleva su propia firma
  `Signed-off-by` (`git commit -s`). Antes de contribuir se ejecuta
  `gtm git contrib-check`: si el repositorio exige DCO, se firma con `-s`; si
  exige CLA, solo la persona fisica puede firmarlo, nunca un agente en su
  nombre.
- **Bajas y revision de accesos.** Al salir un colaborador se le retira de la
  instalacion de la GitHub App, se revocan sus tokens (`gtm app revoke`) y se
  revisan los permisos del repositorio.
- **Respaldo local por maquina.** Las instantaneas de `gtm backup` son locales
  a cada equipo; no se suben a repositorios compartidos salvo como respaldo
  cifrado E2EE con criptografia postcuantica (ver
  [UNIVERSALES/criptografia.md](criptografia.md)).

## Verificacion
- `norma auditar seguridad` busca patrones de formato real (claves de acceso, tokens de GitHub y `github_pat_`, claves `sk-`, claves privadas PEM, JWT) y credenciales asignadas con valor citado o largo; las coincidencias se redactan (patrón y línea, nunca el valor).
- En prosa `.md`, las asignaciones de credenciales son advertencia (suelen ser ejemplos); los formatos de secreto son siempre error.
- Las rutas excluidas se configuran por proyecto en `.norma/config.json` (`seguridad.excluir`: patrones glob sobre la ruta relativa, p. ej. fixtures de pruebas).
- La declaracion PQC exige `UNIVERSALES/criptografia.md` no vacio o `criptografia.postcuantica: true` (booleano JSON estricto).

## Documentos relacionados
- [CHECKLIST.md](../CHECKLIST.md)
- [SIVP.md](../SIVP.md)
- [UNIVERSALES/criptografia.md](criptografia.md)
- [PROCEDIMIENTOS/publicar.md](../PROCEDIMIENTOS/publicar.md)
