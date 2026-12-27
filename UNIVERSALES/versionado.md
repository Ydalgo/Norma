# Norma universal de versionado (`X.Y.Z`)

## Objetivo

Garantizar trazabilidad clara en commits, paquetes instalados, extensiones y
registros de ejecución (*logs*) mediante un esquema único, determinista y
verificable de versionado.

## Formato obligatorio

Todo proyecto regulado por NORMA debe usar el formato numérico `X.Y.Z`
(compatible con PEP 440 y gestores de paquetes estándar):

- **`X` (unidad / mayor)**: hitos mayores, publicaciones estables principales o
  cambios incompatibles de contrato. Al incrementarse, `Y` y `Z` vuelven a `0`.
- **`Y` (décima / menor)**: cambios grandes de diseño, nuevas capacidades
  relevantes o arrastre desde `Z`. Al incrementarse, `Z` vuelve a `0`.
- **`Z` (milésima / parche)**: incremento obligatorio en cada commit o entrega
  incremental.

## Regla de incremento y arrastre

Límite por defecto: **`0–99`** (configurable en `.norma/config.json` bajo
`versionado.limite_parche` y `versionado.limite_menor`):

| Acción | Entrada | Salida | Criterio |
|---|---|---|---|
| Commit normal (`parche`) | `0.1.0` | `0.1.1` | +1 a `Z` en cada commit |
| Arrastre de parche (`Z > 99`) | `0.1.99` | `0.2.0` | `Z` pasa a `0` y suma +1 a `Y` |
| Cambio grande de diseño (`menor`) | `0.1.14` | `0.2.0` | +1 voluntario a `Y`; `Z` pasa a `0` |
| Arrastre de menor (`Y > 99`) | `0.99.99` | `1.0.0` | `Y` y `Z` pasan a `0` y suma +1 a `X` |
| Hito mayor / ruptura (`mayor`) | `1.4.2` | `2.0.0` | +1 a `X`; `Y` y `Z` pasan a `0` |

## Reglas de cumplimiento

- **VER-010 (M)**: la versión debe declararse en formato válido `X.Y.Z` (sin
  sufijos ambiguos para publicaciones normales).
- **VER-011 (M)**: todas las fuentes de versión del proyecto (por ejemplo,
  `pyproject.toml` y `APP_VERSION` en `dependencias.py`, o las declaradas en
  `versionado.archivos`) deben coincidir exactamente.
- **VER-012 (M)**: no debe confundirse la versión del paquete/proyecto
  (`APP_VERSION`, `norma version`) con la versión del esquema de contrato JSON
  (`schema: norma/v1`, `version: 1`).
- **VER-013 (R)**: reflejar la versión real en paquetes instalados,
  extensiones, `CHANGELOG.md` y registros de ejecución para facilitar el
  diagnóstico de qué versión está activa.
- **VER-014 (M)**: toda publicación con cambios funcionales o de código debe
  incrementar la versión (`norma versionar parche|menor|mayor`) antes de subir
  el commit, regenerar el SBOM si existe (`norma sbom generar`) y resincronizar
  paquetes e integraciones. Ningún proyecto puede entregar cambios continuos
  manteniendo congelada la misma versión.

## Automatización recomendada

Usar el comando de NORMA para calcular y aplicar el incremento de forma atómica:

```bash
norma versionar parche   # +1 a Z (con arrastre 0-99 -> Y)
norma versionar menor    # +1 a Y (Z -> 0, con arrastre 0-99 -> X)
norma versionar mayor    # +1 a X (Y -> 0, Z -> 0)
```

Para comprobar coherencia sin modificar archivos:

```bash
norma verificar
```
