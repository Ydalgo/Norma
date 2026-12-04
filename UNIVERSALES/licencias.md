# Licencias - Normas universales

## Proposito
Definir como se licencia el software de todo proyecto que adopte el estandar.

## Contenido
- Estandar por defecto: licencia dual EUPL-1.2 o AGPL-3.0-or-later.
- Ficheros minimos de licencia, atribucion y marcas.
- Certificacion DCO para contribuciones; sin CLA salvo declaracion expresa.
- Personalizacion por proyecto via `.norma/config.json`.

## Reglas
- Todo proyecto distribuido debe declarar su licencia de forma visible.
- El estandar por defecto es la licencia dual EUPL-1.2 / AGPL-3.0-or-later, salvo que `.norma/config.json` indique otro preset (`norma licencia listar`).
- Ficheros minimos: `LICENSE` (o textos `LICENSE-*`), `LICENSING.md`, `NOTICE`, `ATTRIBUTION.md` y `TRADEMARK.md`.
- Toda contribucion externa lleva firma DCO (`git commit -s`); no se exige CLA.
- Se conservan los avisos de copyright y `NOTICE`, y se senalan las modificaciones y su fecha.
- Las dependencias deben ser compatibles con la licencia elegida.
- Los nombres del proyecto no se usan para respaldar versiones derivadas (ver `TRADEMARK.md`).

## Personalizacion
- `.norma/config.json` admite `licencia: {preset, autor, anio, repositorio_url}`.
- Presets disponibles: `dual-eupl-agpl` (defecto), `agpl-3.0`, `eupl-1.2`, `mit`.
- Aplicar un preset: `norma licencia aplicar <preset> --repo .` (con `--force` sobrescribe ficheros existentes).
- Listar presets y preset actual: `norma licencia listar`.

## Documentos relacionados
- [UNIVERSALES/repositorio.md](repositorio.md)
- [UNIVERSALES/seguridad.md](seguridad.md)
- [CONTRIBUTING.md](../CONTRIBUTING.md)
- [DCO](../DCO)
