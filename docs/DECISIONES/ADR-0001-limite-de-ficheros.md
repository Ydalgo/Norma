# ADR-0001: Límite de tamaño de ficheros

- **Estado:** Sustituida por ADR-0002 (2026-12-11)
- **Contexto:** En proyectos creados con asistencia de IA es frecuente que
  el modelo genere un único macrofichero (miles de líneas). Esto dificulta la
  lectura, la revisión, el reciclado de código/funciones y el gasto de tokens
  al cargar contexto.

## Decisión

1. Umbral de **advertencia: 500 líneas**; umbral de **error: 1000 líneas**
   (ficheros de texto). Configurables por proyecto en
   `.norma/config.json` (`ficheros_grandes.advertencia/error`).
2. Chequeo determinista en código: `scripts/check_ficheros_grandes.py`,
   ejecutado en el CI (paso «Revisar tamaño de ficheros»); sale con 1 si hay
   ficheros sobre el umbral de error. El modelo no interpreta esto: lo decide
   el script.
3. Norma de prevención en `UNIVERSALES/ficheros_grandes.md`: al proponer un
   fichero que superaría el umbral, el agente debe proponer su división en
   módulos/funciones reutilizables.
4. Excepciones (fixtures, datos masivos, código generado) solo con
   justificación escrita y exclusión explícita del chequeo o del umbral.

## Alternativas consideradas

- Solo lint por longitud de línea (E501): mide columnas, no el tamaño total
  del fichero; insuficiente para detectar macroficheros.
- Revisión manual del modelo: no determinista y gasta tokens; se descarta por
  el principio del estándar (el código decide lo decidible).

## Consecuencias

- Refactorizar al superar la advertencia es trabajo planificado, no deuda
  sorpresa.
- Ficheros por encima del error bloquean el CI hasta fragmentarlos o
  justificar la excepción con una ADR nueva.

## Documentos relacionados

- [UNIVERSALES/ficheros_grandes.md](../../UNIVERSALES/ficheros_grandes.md)
- [ROADMAP.md](../ROADMAP.md)
