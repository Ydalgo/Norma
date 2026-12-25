# Idea: Sello (integrado en NORMA)

## Estado
- **Estado:** Fase 1 implementada dentro de NORMA (`NORMA/norma/core/sello.py`, CLI `norma sello generar|verificar`, esquema `sello/v1` y pruebas `NORMA/tests/test_sello.py`).
- **Decisión actual:** incubar estas capacidades como módulos dentro de NORMA en lugar de abrir un repositorio independiente. Solo se valorará extraerla como proyecto aparte (`Sello`) cuando tenga identidad propia, casos de uso autónomos fuera de NORMA y contratos estables.

## Implementado en Fase 1
- Inventario determinista con hashes `SHA-256` por archivo y `digest_raiz` global (reutilizando `core/walker.py`, por lo que respeta `.gitignore` y exclusiones).
- Procedencia Git (commit, rama y estado limpio/sucio) y enlace al estado del SBOM SPDX 2.3 (`core/sbom.py`).
- Firma opcional `HMAC-SHA256` vía variable de entorno `NORMA_SELLO_KEY` (sin almacenar ni imprimir la clave), con verificación en tiempo constante.
- Detección explícita de archivos `modificados`, `ausentes` y `nuevos`, y advertencia auditable si un manifiesto firmado se verifica sin clave.
- Subcomandos CLI `norma sello generar` y `norma sello verificar` bajo contrato `norma/v1`.

## Objetivo
Verificar de forma determinista y reproducible que lo que un proyecto instala, ejecuta, distribuye o entrega coincide realmente con lo que afirma ser.

## Capacidades propuestas (sobre lo que NORMA ya implementa)
NORMA ya cubre una base relevante:
- Generación y verificación de SBOM SPDX 2.3 (`NORMA/norma/core/sbom*.py`).
- Control de cadena de suministro (`SEC-SUP`) e higiene de workflows CI.
- Recopilación de evidencias y auditorías deterministas (`norma/evaluation/`).

Lo que se integraría progresivamente como extensión de esas capacidades:
1. **Procedencia:** registrar el origen verificable de cada dependencia, artefacto o componente externo.
2. **Integridad:** generación y comprobación de hashes SHA-256 y firmas digitales de artefactos y entregas.
3. **Cadena de suministro ampliada:** cruce del SBOM con licencias efectivas y avisos de vulnerabilidades conocidas (sin depender de servicios externos obligatorios).
4. **Reproducibilidad:** verificación de compilaciones/paquetes reproducibles y detección de deriva entre build y entrega.
5. **Atestaciones:** emisión de manifiestos de atestación JSON bajo contrato `norma/v1` vinculando commits, pruebas ejecutadas, auditorías y artefactos entregados.
6. **Verificación previa a distribución:** puerta de confianza (`trust verify`) reutilizable en CI/CD y antes de publicar releases.

## Principio arquitectónico
- **NORMA** define los requisitos y verifica el cumplimiento.
- **No duplicar responsabilidades** con `gt` (eficiencia/tokens) ni con `gtm` (identidad/autenticación GitHub).
- **Interoperabilidad opcional:** si un proyecto quiere firmar o verificar en CI usando credenciales temporales de GitHub, delega la autenticación en `gtm`.

## Criterios para extraerlo en el futuro (opcional)
- API y formato de atestaciones `v1` estabilizados.
- Demanda real de uso en proyectos/CI que no utilicen el resto de NORMA.
- Cero duplicación con `NORMA/norma/core/sbom*.py`.

## Documentos relacionados
- [ROADMAP.md](../ROADMAP.md)
- [NORMA_MEMORIA.md](NORMA_MEMORIA.md)
- [NORMA_API.md](NORMA_API.md)
- [UNIVERSALES/cadena_suministro.md](../../UNIVERSALES/cadena_suministro.md)
