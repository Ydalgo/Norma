# Licencias - Normas universales

## Proposito
Definir como se licencia el software de todo proyecto que adopte el estandar.

## Contenido
- Estandar por defecto: doble licencia libre disyuntiva `EUPL-1.2 OR AGPL-3.0-only` (modelo GuarIdA).
- Ficheros minimos de licencia, atribucion y marcas.
- Certificacion DCO para contribuciones; sin CLA salvo declaracion expresa.
- Personalizacion por proyecto via `.norma/config.json`.

## Reglas
- Todo proyecto distribuido debe declarar su licencia de forma visible.
- El estandar por defecto es la doble licencia libre disyuntiva `EUPL-1.2 OR AGPL-3.0-only` (preset `dual-eupl-agpl-only`), salvo que `.norma/config.json` indique otro preset (`norma licencia listar`).
- Ficheros minimos: `LICENSE` (aviso con SPDX), `LICENSES/` con los textos completos, `LICENSING.md`, `NOTICE`, `ATTRIBUTION.md`, `TRADEMARK.md` y `REUSE.toml` (en el preset disyuntivo); en presets clasicos, los textos `LICENSE-*` van en la raiz.
- Toda contribucion externa lleva firma DCO (`git commit -s`); no se exige CLA.
- Se conservan los avisos de copyright y `NOTICE`, y se senalan las modificaciones y su fecha.
- Las dependencias deben ser compatibles con la licencia elegida.
- Los nombres del proyecto no se usan para respaldar versiones derivadas (ver `TRADEMARK.md`).

## Personalizacion
- `.norma/config.json` admite `licencia: {preset, autor, anio, repositorio_url}`.
- Presets disponibles: `dual-eupl-agpl-only` (defecto, estilo GuarIdA con `LICENSES/` y `REUSE.toml`), `dual-eupl-agpl`, `agpl-3.0`, `eupl-1.2`, `mit`.
- Aplicar un preset: `norma licencia aplicar <preset> --repo .` (con `--force` sobrescribe ficheros existentes).
- Listar presets y preset actual: `norma licencia listar`.

## Documentos relacionados
- [UNIVERSALES/repositorio.md](repositorio.md)
- [UNIVERSALES/seguridad.md](seguridad.md)
- [CONTRIBUTING.md](../CONTRIBUTING.md)
- [DCO](../DCO)
