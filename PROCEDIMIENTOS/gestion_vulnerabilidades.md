# Gestion de vulnerabilidades - Procedimiento

## Proposito
Tratar las vulnerabilidades conocidas de forma priorizada y trazable
(SEC-INC-001/002).

## Pasos
1. **Detectar.** Inventario de dependencias y escaneo (CI) + avisos upstream.
2. **Clasificar** por severidad y explotabilidad en este proyecto.
3. **Tratar.** Critica/explotada: prioritaria inmediata. Alta: antes de la
   siguiente entrega. Media: planificada con fecha.
4. **Verificar.** Re-ejecutar escaneo y tests tras el parche.
5. **Registrar** decision, version corregida y evidencia; si no se puede
   corregir, excepcion temporal registrada.

## Reglas
- Sin escaneo disponible, la revision manual del inventario suple el paso 1
  y queda documentada (nunca «no verificado = superado»).

## Documentos relacionados
- [UNIVERSALES/cadena_suministro.md](../UNIVERSALES/cadena_suministro.md)
- [UNIVERSALES/seguridad.md](../UNIVERSALES/seguridad.md)
- [Respuesta ante incidentes](respuesta_incidentes.md)
