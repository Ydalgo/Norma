# Arquitectura - Normas universales

## Proposito

Establecer los principios comunes de arquitectura aplicables a cualquier proyecto.

## Contenido

- Separacion de responsabilidades por modulo o capa.
- Dependencias aparentes minimas.
- Cambios estructurales requieren evaluacion de impacto.

## Reglas

- Toda decision estructural se documenta antes de aplicarse (ADR en `docs/DECISIONES/` cuando proceda).
- Los cambios estructurales exigen evaluacion de impacto sobre normas, codigo, pruebas y documentacion afectados.
- La separacion por capas se respeta: `core` (contratos de salida), `analyzers` (analisis), `runners` (ejecucion), `generadores` (plantillas), `mcp` (transporte) y CLI solo orquesta.
- Ninguna capa importa secretos ni ejecuta operaciones de red; el transporte MCP es stdio local.
- Las salidas publicas usan exclusivamente el esquema canonico v1; nada de `print` libre fuera de la CLI.
- Las rutas externas (`--repo`, `--root`, `--destino`) se resuelven y validan dentro del proyecto; se rechaza cualquier escape (path traversal).
- Toda nueva operacion se registra en `docs/IDEAS/NORMA_API.md` y se expone en CLI y MCP con el mismo contrato.

## Documentos relacionados

- [AGENTS.md](../AGENTS.md)
- [SIVP.md](../SIVP.md)
- [UNIVERSALES/arquitectura_modular.md](arquitectura_modular.md)