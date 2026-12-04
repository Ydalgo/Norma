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

- Centraliza la autorizacion OAuth mediante codigo de dispositivo.
- Ejecuta los comandos sin exponer credenciales al agente ni al historial.
- Permite asociar un perfil por proyecto con `bind`.
- Si la sesion no existe o faltan permisos, se inicia con `start` y se autoriza en el navegador.

Flujo recomendado:

1. Ejecutar el comando a traves del lanzador del gestor:
   `"<ruta>/lanzador.cmd" exec -- <comando>`.
2. Si devuelve un error de configuracion, ejecutar `"<ruta>/lanzador.cmd" start`.
3. Mostrar al usuario la URL y el codigo de dispositivo; esperar la autorizacion.
4. No leer archivos de sesion, `.git/config` ni variables de entorno buscando credenciales.

## Documentos relacionados
- [CHECKLIST.md](../CHECKLIST.md)
- [SIVP.md](../SIVP.md)
- [UNIVERSALES/criptografia.md](criptografia.md)
- [PROCEDIMIENTOS/publicar.md](../PROCEDIMIENTOS/publicar.md)
