# Auditoria de seguridad - Procedimiento

## Proposito
Ejecutar y tratar la auditoria de seguridad NORMA-SEC-001 una vez por
iteracion y ante cada cambio sensible.

## Pasos
1. **Inventario.** Revisa `.norma/config.json`: exclusiones (`seguridad.excluir`)
   justificadas e inventario criptografico al dia.
2. **Ejecucion.** `norma --modo vibecoding auditar seguridad --repo .` y
   `norma verificar` (con los comandos configurados).
3. **Triaje.** Formatos de secreto = error (bloqueante); cripto debil/HTTP/PQC
   = advertencia con tratamiento; asignaciones en prosa = advertencia.
4. **Excepciones.** Lo no corregible se registra en
   `docs/seguridad/excepciones.md` con caducidad (ver
   [gestion_excepciones_seguridad.md](gestion_excepciones_seguridad.md)).
5. **Evidencia.** Salida v1 y resultado del CI enlazados en el PR/cambio.

## Reglas
- Ninguna coincidencia se corrige suprimiendo la prueba: se corrige el hallazgo.
- Un secreto real en historial se revoca y rota, no solo se borra el fichero.

## Documentos relacionados
- [UNIVERSALES/seguridad.md](../UNIVERSALES/seguridad.md)
- [UNIVERSALES/auditoria_seguridad.md](../UNIVERSALES/auditoria_seguridad.md)
- [VERIFICACION/SECURITY/catalogo.md](../VERIFICACION/SECURITY/catalogo.md)
