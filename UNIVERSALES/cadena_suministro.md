# Cadena de suministro - NORMA-SEC-001

## Proposito
Saber qué entra en el proyecto, de dónde viene y en qué estado de
vulnerabilidad está; nada de «funciona en mi máquina» sin inventario.

## Requisitos
- SEC-SUP-001 (M): inventario de dependencias directas y transitivas.
- SEC-SUP-002 (M): versiones e integridad verificadas (hashes/locks cuando aplique).
- SEC-SUP-003 (M): SBOM en SPDX o CycloneDX cuando se distribuya.
- SEC-SUP-004 (M): análisis de vulnerabilidades conocidas de dependencias.
- SEC-SUP-005 (M): procedencia verificada cuando existan mecanismos disponibles.
- SEC-SUP-006 (M): nada de ejecutar scripts de instalación/construcción no confiables sin revisión.
- SEC-SUP-007 (R): artefactos de distribución firmados y autenticidad verificada.
- SEC-SUP-008 (R): compilaciones reproducibles y verificables cuando sea viable.
- SEC-SUP-009 (P): dependencias críticas documentadas (mantenimiento y alternativas).

## Verificacion
- Automático hoy: NORMA con cero dependencias runtime (verificable en `pyproject.toml`); proyectos con deps: escaneo pendiente de motor SEC-SUP.
- Manual: revisión del lock/inventario y del SBOM en cada release.

## Documentos relacionados
- [UNIVERSALES/seguridad.md](seguridad.md)
- [UNIVERSALES/licencias.md](licencias.md)
- [VERIFICACION/SECURITY/catalogo.md](../VERIFICACION/SECURITY/catalogo.md)
