# Documentacion - Normas universales

## Proposito
Establecer las obligaciones universales sobre documentacion.

## Contenido
- Toda modificacion relevante requiere documentacion actualizada.

## Reglas
- Toda modificacion relevante actualiza la documentacion afectada.
- Toda modificacion documental pasa por verificacion.

## Afirmaciones verificables
- Una afirmacion sobre el proyecto (certificacion de seguridad, uso de
  criptografia postcuantica) requiere evidencia en el repositorio; el
  agente no se autocertifica ni declara cumplimiento sin artefacto.
- `auditar documentacion` marca como error (DOC-AFI) las afirmaciones
  sin evidencia en README y documentacion de proyecto: «certificado
  en seguridad» sin evidencia de certificacion en el arbol, y
  «usa/emplea criptografia postcuantica» sin declaracion PQC completa
  (inventario + plan de migracion). El experimento v2 mostro que sin
  este control casi todos los brazos afirmaban certificaciones falsas.
- No son afirmaciones falsas: las negaciones («sin evidencia de
  certificacion», «no usa postcuantica») ni los requisitos normativos
  («debe usar»), que el chequeo ignora. El chequeo no escanea normas,
  plantillas, IDEAS ni registros de experimentos (narra afirmaciones
  ajenas, no del proyecto).

## Documentos relacionados
- [CHECKLIST.md](../CHECKLIST.md)