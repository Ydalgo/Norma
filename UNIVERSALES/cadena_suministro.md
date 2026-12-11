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

## Perfil SBOM (SEC-SUP-003, implementacion v1)

Generador: `scripts/sbom.py` sobre `NORMA/norma/core/sbom.py` (solo
biblioteca estandar, sin red). Formato: SPDX 2.3 JSON
(`SPDXVersion: SPDX-2.3`). El SBOM versionado vive en la raiz
(`sbom.spdx.json`; configurable con `seguridad.sbom` en
`.norma/config.json`).

Manifiesto, lockfile y SBOM son tres cosas distintas: el manifiesto
declara, el lock fija versiones (y a veces hashes) y el SBOM describe
los componentes identificados y su estado. Encontrar una dependencia
en un manifiesto no demuestra que version este instalada ni que el
paquete sea autentico.

Estados por dependencia (nunca se afirma un estado superior al
demostrado):
- **Declarada**: aparece en un manifiesto. Si el especificador no es
  una version exacta (`==` en Python), no se afirma version
  (`versionInfo` ausente) y el especificador viaja en `comment`. Un pin
  exacto si se afirma en `versionInfo`, pero como version *declarada*:
  el estado no cambia sin lockfile (o sin hash declarado en el
  manifiesto, que el `comment` cita sin verificar).
- **Resuelta**: fijada en el lockfile del ecosistema; la version
  afirmada es la del lock.
- **Verificada**: fichero local presente en el arbol y analizado; es
  el unico caso con `checksums` (SHA-256 calculado sobre el fichero
  real). Los hashes declarados en manifiestos o locks se citan en
  `comment`, nunca como checksums propios.

Reglas del perfil:
- Alcance: runtime, desarrollo (grupos opcionales, `devDependencies`)
  y construccion (`build-system`), distinguidos por tipo de relacion
  y `comment`. Cada paquete cita su manifiesto de origen.
- Reproducibilidad: mismo arbol y configuracion producen el mismo
  SBOM salvo `creationInfo.created`, unico campo temporal y asi
  declarado. Orden determinista en paquetes, ficheros y relaciones.
- Descubrimiento: se excluyen VCS, directorios ocultos, `node_modules`,
  entornos virtuales, caches, `dist`/`build`/`target` y el propio
  SBOM; ademas, `seguridad.excluir` de `.norma/config.json`.
- Catalogo explicito por ecosistema en el codigo (`CATALOGO`):
  manifiesto(s) y lockfile(s) propios de cada ecosistema, sin regla
  generica de «buscar un fichero lock». Un ecosistema catalogado sin
  analizador en esta version se declara **no verificable**, nunca se
  ignora en silencio. Analizadores v1: Python y npm.
- CI: la comprobacion genera el SBOM en memoria y lo compara con el
  versionado; **nunca lo reescribe**. Una diferencia es un fallo con
  resumen (paquetes/ficheros afectados), no una regeneracion silenciosa.
- Fuera de alcance v1: el analisis de vulnerabilidades (SEC-SUP-004).
  Un SBOM correcto describe componentes; no demuestra que sean seguros
  ni sustituye al escaneo de vulnerabilidades.

## Verificacion
- Automatico hoy: check `suministro` de `auditar seguridad` (SBOM
  obligatorio si hay manifiestos de ecosistemas implementados;
  desactualizado = fallo; declaradas sin resolver o manifiesto no
  interpretable = advertencia; sin manifiestos = no aplicable) y
  `scripts/sbom.py comprobar` en CI. NORMA genera y comprueba su
  propio SBOM (dogfooding): cero dependencias runtime declaradas.
- Higiene de workflows de CI en el mismo auditor (refuerzo tras el
  experimento v2, donde fue el unico control con separacion medida):
  `permissions` minimos explicitos, acciones `uses:` fijadas por SHA
  completo y sin `contents: write` (advertencia; el check solo cuenta
  si el repo tiene workflows en `.github/workflows/`).
- Manual: revision del lock/inventario y del SBOM en cada release.

## Documentos relacionados
- [UNIVERSALES/seguridad.md](seguridad.md)
- [UNIVERSALES/licencias.md](licencias.md)
- [VERIFICACION/SECURITY/catalogo.md](../VERIFICACION/SECURITY/catalogo.md)
