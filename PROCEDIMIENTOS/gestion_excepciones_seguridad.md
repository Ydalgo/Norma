# Gestion de excepciones de seguridad - Procedimiento

## Proposito
Toda desviacion de NORMA-SEC-001 queda justificada, acotada en el tiempo y
trazable (SEC-EXC). Sin excepciones invisibles.

## Pasos
1. **Identificar** el requisito afectado (id SEC-*) y el motivo tecnico.
2. **Analizar** el riesgo residual si se acepta.
3. **Definir** controles compensatorios y plan de resolucion con fecha.
4. **Registrar** en `docs/seguridad/excepciones.md`: requisito, justificacion,
   riesgo, compensatorios, responsable, aprobacion y caducidad.
5. **Revisar** al caducar o al cambiar arquitectura/amenaza/contexto.

## Reglas
- No se aceptan excepciones que oculten incumplimientos criticos explotables
  ni que contradigan obligaciones legales/ENS aplicables.
- Caducada sin renovacion justificada, la excepcion deja de cubrir: el
  hallazgo vuelve a ser fallo.

## Documentos relacionados
- [UNIVERSALES/seguridad.md](../UNIVERSALES/seguridad.md)
- [Registro de excepciones](../docs/seguridad/excepciones.md)
