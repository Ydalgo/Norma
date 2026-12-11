# Pruebas - Normas universales

## Proposito
Establecer las obligaciones universales de verificacion mediante pruebas.

## Contenido
- Toda modificacion genera pruebas aplicables.
- Baterias predefinidas en [VERIFICACION/baterias.md](../VERIFICACION/baterias.md).

## Reglas
- Toda modificacion genera pruebas aplicables.
- Las verificaciones no se declaran sin evidencia.
- `norma verificar` ejecuta por codigo los comandos configurados en
  `.norma/config.json` (`verificar.comandos`, listas sin shell, con timeout)
  ademas del analisis de cambios; sin comandos configurados se limita al
  analisis. Lo ejecutable lo ejecuta el codigo, no el modelo.

## Documentos relacionados
- [SIVP.md](../SIVP.md)
- [VERIFICACION/baterias.md](../VERIFICACION/baterias.md)