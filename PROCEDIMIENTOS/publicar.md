# Publicar - Procedimiento

## Proposito
Publicar o desplegar cambios verificados, con evidencia y sin exponer credenciales.

## Requisitos previos

- Gate de entrega en verde: `norma --modo vibecoding preparar entrega`.
- Auditorias de documentacion y seguridad sin fallos.
- Sin secretos en el repositorio ni en los artefactos.
- Roadmap y `CHANGELOG.md` actualizados.
- `.gitignore` y `.gitattributes` revisados.

## Autenticacion

Las operaciones contra GitHub se ejecutan con
[GitHub Token Manager](https://github.com/Ydalgo/GitHub-Token-Manager):

```powershell
& "<ruta>/lanzador.cmd" exec -- git fetch origin
& "<ruta>/lanzador.cmd" exec -- git push origin main
& "<ruta>/lanzador.cmd" exec -- gh api user
```

- Si no hay sesion, ejecutar `start` y autorizar por codigo de dispositivo.
- Si el proyecto usa un perfil propio, asociarlo con `bind <perfil>`.
- No copiar credenciales a comandos, archivos ni mensajes del agente.

## Pasos

1. Verificar el estado del repositorio: `norma --modo vibecoding estado`.
2. Ejecutar el gate de entrega y conservar la evidencia.
3. Revisar que no se versionan artefactos ni configuracion local.
4. Crear el commit con un mensaje descriptivo.
5. Publicar con el gestor de credenciales.
6. Confirmar que la rama remota y la local coinciden.

## Documentos relacionados
- [SIVP.md](../SIVP.md)
- [CHECKLIST.md](../CHECKLIST.md)
- [UNIVERSALES/seguridad.md](../UNIVERSALES/seguridad.md)
