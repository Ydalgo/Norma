# Tamaño de ficheros - Normas universales

## Proposito
Evitar macroficheros: un fichero de miles de lineas suele ser señal de falta
de separacion de responsabilidades. Debe poder dividirse en funciones y
librerias reutilizables.

## Contenido
- Umbrales: advertencia a partir de 500 lineas; error a partir de 1000.
- Script de chequeo `scripts/check_ficheros_grandes.py` (CI y local).
- Configuracion por proyecto en `.norma/config.json`:
  `ficheros_grandes: {advertencia, error}`.
- Decision registrada en [ADR-0001](../docs/DECISIONES/ADR-0001-limite-de-ficheros.md).

## Reglas
- Ningun fichero nuevo supera las 1000 lineas sin una ADR que lo justifique.
- Entre 500 y 1000 lineas se programa la refactorizacion (extraer funciones,
  dividir en modulos/paquetes) en la siguiente iteracion.
- El modelo IA no deberia meter todo en un macrofichero: ante una peticion
  que produciria un fichero gigante, debe proponer la division en ficheros
  logicos (p. ej. modelo, controlador, vistas, utilidades).
- Las excepciones (datos de prueba masivos, codigo generado, fixtures)
  se justifican por escrito y se excluyen del chequeo si procede.

## Verificacion
- `python scripts/check_ficheros_grandes.py [--advertencia N] [--error N] [--raiz R]`:
  sale con 1 si hay ficheros sobre el umbral de error.
- Paso «Revisar tamaño de ficheros» en `.github/workflows/verificar.yml`.

## Documentos relacionados
- [UNIVERSALES/codigo.md](codigo.md)
- [CHECKLIST.md](../CHECKLIST.md)
- [docs/DECISIONES/ADR-0001-limite-de-ficheros.md](../docs/DECISIONES/ADR-0001-limite-de-ficheros.md)
