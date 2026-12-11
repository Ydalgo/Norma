# ADR-0002: Fragmentación de ficheros por niveles

- **Estado:** Aceptada (2026-12-11); sustituye a ADR-0001
- **Contexto:** ADR-0001 fijó un límite único (advertencia 500, error
  1000). En la práctica produce dos efectos indeseados: particiones
  artificiales para «cumplir el número» en ficheros cohesivos, y
  errores en ficheros grandes pero bien diseñados (catálogos,
  fixtures, documentos normativos). Además, el conteo de líneas no
  detecta el problema real: responsabilidades mezcladas, funciones
  extensas o complejidad alta en ficheros pequeños.

## Decisión

1. Niveles de obligación creciente: revisar (>500), modularización
   preferente con justificación (>1000), modularización obligatoria
   (>1500, error en CI salvo excepción) e incidencia arquitectónica
   (>2000). **1000 líneas es el umbral de revisión arquitectónica
   obligatoria, no de partición automática.**
2. Excepciones: categorías automáticas en el script (generado,
   textos legales/catálogos, migraciones, pruebas/fixtures, normas)
   y declaradas con motivo en `.norma/config.json`
   (`ficheros_grandes.excepciones`).
3. El script añade advertencias AST en Python: funciones >150 líneas
   y complejidad ciclomática >15. La duplicación entre ficheros se
   audita aparte (`auditar codigo`). Acoplamiento, ciclos y
   testabilidad quedan como trabajo futuro declarado, no simulado.
4. Umbrales configurables por proyecto manteniendo la cadena;
   `--advertencia`/`--error` se conservan como alias.

## Alternativas consideradas

- Mantener el límite único 500/1000: simple, pero fuerza particiones
  artificiales y marca error en ficheros legítimos grandes.
- Solo revisión manual por el modelo: no determinista y gasta tokens;
  contra el principio del estándar (el código decide lo decidible).
- Métricas estructurales completas desde el día uno: mayor
  superficie de falsos positivos; se empieza por tamaño, longitud de
  funciones, complejidad y duplicación, que ya tienen evidencia.

## Consecuencias

- Un fichero de 911 líneas (p. ej. una suite de pruebas) ya no es
  error: es revisión, y las suites quedan exceptuadas como categoría.
- Superar 1500 líneas sin excepción registrada bloquea la CI: el
  coste de no dividir pasa a ser explícito, no accidental.
