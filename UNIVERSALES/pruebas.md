# Pruebas - Normas universales

## Proposito
Establecer las obligaciones universales de verificacion mediante pruebas,
evitando dar por valido un cambio basandose unicamente en sintaxis o compilacion.

## Contenido
- Toda modificacion genera pruebas aplicables.
- Baterias predefinidas en [VERIFICACION/baterias.md](../VERIFICACION/baterias.md).

## Cinco dimensiones obligatorias de verificacion
1. **Sintaxis y compilacion:** parseo, tipos, lint y ausencia de errores de carga.
2. **Funcionalidad:** pruebas unitarias y de integracion que validen el comportamiento esperado y casos limite.
3. **Precision:** exactitud de calculos, contratos de salida, clasificaciones y control de falsos positivos/negativos.
4. **Diseno:** cohesion, legibilidad, limites de tamano, bajo acoplamiento, ausencia de duplicacion innecesaria y seguridad.
5. **Ejecucion real segun el entorno de destino:**
   - **Aplicaciones web / UI:** interaccion real en navegador (renderizado, clics, formularios, flujos completos y ausencia de errores en consola). Compilar o pasar lint nunca sustituye probar la UI real.
   - **Scripts Linux / shell (`.sh`):** cuando se desarrollen desde Windows, la bateria debe exigir ejecucion real en **WSL, Docker o CI Linux**. Si el entorno no dispone de ninguno de esos ejecutores, el resultado se declara explicitamente como `NO_VERIFICABLE`, nunca como `CONFORME`.
   - **CLI / API / bibliotecas:** ejecucion real del comando, endpoint o paquete instalado en su entorno objetivo.

## Reglas
- Toda modificacion genera pruebas aplicables en las dimensiones que le correspondan.
- Una bateria limitada a sintaxis/compilacion **no es suficiente** para aprobar una entrega.
- Las verificaciones no se declaran sin evidencia real de ejecucion.
- `norma verificar` ejecuta por codigo los comandos configurados en
  `.norma/config.json` (`verificar.comandos`, listas sin shell, con timeout)
  ademas del analisis de cambios; sin comandos configurados se limita al
  analisis. Lo ejecutable lo ejecuta el codigo, no el modelo.

## Documentos relacionados
- [SIVP.md](../SIVP.md)
- [VERIFICACION/baterias.md](../VERIFICACION/baterias.md)
