# Contribuir a NORMA

Gracias por querer aportar. NORMA es un proyecto abierto y las contribuciones
son bienvenidas, siempre que respeten la licencia, la atribución y el flujo de
verificación.

## Antes de empezar

- Abre una incidencia para cambios grandes o de diseño.
- Para correcciones pequeñas, puedes enviar directamente un pull request.
- Revisa `AGENTS.md`, `CHECKLIST.md` y `docs/ROADMAP.md`.

## Licencia de las contribuciones

NORMA se distribuye bajo licencia dual **EUPL-1.2 o AGPL-3.0-or-later**.
Al enviar una contribución:

- Certificas que tienes derecho a aportarla.
- La licencias bajo la misma licencia dual, a elección del usuario.
- Aceptas que Ydalgo pueda mantener esa doble licencia.

No se exige un CLA. La certificación se realiza con el
[Developer Certificate of Origin (DCO)](DCO).

## Firma DCO

Cada commit debe incluir una línea:

```text
Signed-off-by: Nombre <correo>
```

La forma más sencilla:

```bash
git commit -s -m "Descripcion del cambio"
```

Si olvidaste la firma:

```bash
git commit --amend -s --no-edit          # ultimo commit
git rebase --signoff <base>              # varios commits
```

La firma debe corresponder a la persona que envía la contribución. Si
contribuyes en nombre de una empresa, asegúrate de tener autorización.

## Requisitos técnicos

- Python 3.9 o posterior.
- Solo biblioteca estándar; no añadas dependencias sin justificarlo.
- Mantén la salida determinista del esquema v1.
- No incluyas secretos, credenciales ni datos personales.
- Actualiza la documentación y `CHANGELOG.md` cuando corresponda.
- Añade o actualiza pruebas cuando exista suite.

## Verificación antes de enviar

Desde `NORMA/`:

```bash
python -m compileall norma
python -m norma --modo vibecoding auditar documentacion --repo ..
python -m norma --modo vibecoding auditar seguridad --repo ..
python -m norma --modo vibecoding verificar --repo ..
```

El pipeline de GitHub ejecuta compilación, auditorías, escaneo de secretos y,
en pull requests, la comprobación DCO.

## Estilo de commits

- Mensajes en imperativo y en español o inglés, coherentes con el historial.
- Un commit, un propósito.
- Referencia la incidencia cuando exista: `(#123)`.

## Pull requests

- Describe el problema y la solución.
- Mantén el cambio pequeño y revisable.
- Indica cómo lo has verificado.
- Asegúrate de que el CI está en verde.
- No mezcles cambios de formato con cambios funcionales.

## Contribuciones asistidas por IA

El proyecto se desarrolla con asistencia de IA. Si usas IA:

- Asegúrate de que tienes derecho a aportar el resultado.
- Revisa que no incluya código de terceros incompatible con la licencia.
- Decláralo en la descripción del pull request si es relevante.

## Seguridad

No publiques vulnerabilidades en una incidencia abierta. Usa el aviso privado
de seguridad de GitHub si está disponible o contacta con el autor a través del
repositorio.

## Marcas y atribución

- Conserva los avisos de copyright y el `NOTICE`.
- No presentes tu versión como oficial ni sugieras respaldo de Ydalgo.
- Consulta `ATTRIBUTION.md` y `TRADEMARK.md`.

## Documentos relacionados

- [LICENSING.md](LICENSING.md)
- [DCO](DCO)
- [ATTRIBUTION.md](ATTRIBUTION.md)
- [TRADEMARK.md](TRADEMARK.md)
- [CHECKLIST.md](CHECKLIST.md)
