# Tamaño de ficheros - Normas universales

## Proposito
Evitar macroficheros sin caer en fragmentacion artificial: un fichero
grande suele ser senal de falta de separacion de responsabilidades,
pero dividir por el solo conteo de lineas puede empeorar la navegacion
y el mantenimiento. Los umbrales definen obligaciones de revision
crecientes, no una particion automatica. Y contar lineas no basta: un
fichero de 300 lineas puede estar peor disenado que uno de 1500
(funciones excesivamente extensas, complejidad ciclomática alta,
duplicacion, acoplamiento), por lo que el chequeo combina tamano con
metricas de estructura.

## Contenido
| Lineas | Criterio |
|---|---|
| Hasta 500 | Sin restricciones especiales. |
| 501-1000 | Revisar cohesion y responsabilidades (advertencia). |
| 1001-1500 | Modularizacion preferente: dividir o justificar. Es el umbral de **revision arquitectonica obligatoria** de NORMA, no de particion automatica. |
| 1501-2000 | Modularizacion obligatoria, salvo excepcion justificada (error en CI). |
| Mas de 2000 | Incidencia arquitectonica: corregir o excepcion formal (error en CI). |

Son umbrales iniciales propuestos, no limites universales demostrados;
cada proyecto puede ajustarlos por configuracion (`revision`,
`preferente`, `obligatoria`, `incidencia`), manteniendo la cadena.

- Script de chequeo `scripts/check_ficheros_grandes.py` (CI y local;
  alias historicos `--advertencia`/`--error`).
- Configuracion por proyecto en `.norma/config.json`:
  `ficheros_grandes: {revision, preferente, obligatoria, incidencia,
  excepciones: [{ruta (glob), motivo}]}`.
- Decision en [ADR-0002](../docs/DECISIONES/ADR-0002-fragmentacion-por-niveles.md)
  (sustituye a ADR-0001).

## Reglas
- Hasta 500 lineas: sin restricciones especiales.
- 501-1000: revisar cohesion; el script avisa (REVISAR) y senala
  funciones extensas (>150 lineas) o complejidad ciclomática alta (>15)
  en cualquier fichero Python, tambien en los pequenos.
- 1001-1500: revision arquitectonica obligatoria antes de seguir
  creciendo; modularizacion preferente con justificacion escrita si
  no se divide (el script avisa PREFERENTE, no falla).
- 1501-2000: modularizacion obligatoria salvo excepcion justificada
  (el script sale con codigo 1).
- Mas de 2000: incidencia arquitectonica; corregir o registrar una
  excepcion formal con motivo (el script sale con codigo 1 sin ella).
- Excepciones automaticas del script (razonables, sin justificacion
  adicional): codigo generado, textos legales y catalogos estaticos,
  migraciones historicas, conjuntos de pruebas y fixtures, y
  documentos normativos cuya fragmentacion danaria su integridad.
  El resto de excepciones se declara en
  `ficheros_grandes.excepciones` con motivo; sin motivo se avisa.
- El modelo IA no debe meter todo en un macrofichero ni fragmentar en
  decenas de ficheros diminutos: ante un fichero que superaria el
  nivel preferente, propone la division en ficheros logicos
  (modelo, controlador, vistas, utilidades) o justifica la cohesion.
- Controles complementarios ya normados: la fuente unica de verdad
  entre ficheros la audita `auditar codigo` (duplicacion de
  constantes). Quedan como trabajo futuro, sin simularlos: metricas
  de acoplamiento, dependencias circulares y testabilidad aislada.

## Verificacion
- `python scripts/check_ficheros_grandes.py [--raiz R] [--revision N]
  [--preferente N] [--obligatoria N] [--incidencia N] [--funcion-max N]
  [--complejidad-max N]`: sale con 1 solo si hay ficheros no exceptuados
  sobre el nivel de modularizacion obligatoria.
- Paso «Revisar tamaño de ficheros» en `.github/workflows/verificar.yml`.

## Documentos relacionados
- [UNIVERSALES/codigo.md](codigo.md)
- [CHECKLIST.md](../CHECKLIST.md)
- [docs/DECISIONES/ADR-0002-fragmentacion-por-niveles.md](../docs/DECISIONES/ADR-0002-fragmentacion-por-niveles.md)
