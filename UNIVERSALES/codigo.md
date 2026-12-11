# Codigo - Normas universales

## Proposito
Establecer los criterios universales de calidad y estilo de codigo.

## Contenido
- Estilo del codigo mediante formateadores y analizadores.
- Calidad mediante analisis estatico.
- Deuda tecnica registrada y mitigada.

## Reglas
- El estilo se define con herramientas, no con opiniones.
- El analisis estatico forma parte de la verificacion de cambios.
- La deuda tecnica se registra y mitiga progresivamente.
- Fuente unica de verdad: una constante o configuracion compartida se
  define en un modulo y se importa desde el; copiar el literal en
  varios ficheros lo detecta `auditar codigo` (advertencia si el valor
  coincide, error si las copias divergen).
- El tamano por niveles ([ficheros_grandes](ficheros_grandes.md)) se
  complementa con metricas de estructura avisadas por codigo:
  funciones excesivamente extensas y complejidad ciclomática alta; un
  fichero pequeno puede estar peor disenado que uno grande.

## Documentos relacionados
- [CHECKLIST.md](../CHECKLIST.md)
- [SIVP.md](../SIVP.md)