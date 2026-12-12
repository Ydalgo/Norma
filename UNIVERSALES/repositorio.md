# Repositorio - Normas universales

## Proposito
Estandar de estructura y formatos de git y GitHub para todo proyecto.

## Contenido
- Ficheros base en la raiz.
- Estructura de `.github/`.
- Modelo de ramas y pull requests con firma DCO.
- Formatos de texto: UTF-8 y LF (CRLF en scripts Windows).

## Reglas
- La rama principal es `main`; los cambios entran por pull request con el CI en verde.
- Todo commit de contribucion lleva `Signed-off-by` (DCO); antes de contribuir se comprueba con `gtm git contrib-check` si el repositorio exige DCO o CLA, y un CLA solo lo firma la persona fisica, nunca un agente.
- En proyectos colaborativos cada persona usa sus propias credenciales de GitHub (ver [UNIVERSALES/seguridad.md](seguridad.md#proyectos-colaborativos)).
- Ficheros base en la raiz: `README.md`, `CHANGELOG.md`, `LICENSE`/`LICENSING.md`, `CONTRIBUTING.md`, `DCO`, `.gitignore`, `.gitattributes`, `.editorconfig`.
- Planificacion estrategica en `docs/ROADMAP.md` (fases, hitos, criterios de aceptacion); generador de roadmap operativo en `norma/reporting/roadmap.py` (tres vistas en tiempo de evaluacion). Ver distinciones en `docs/ROADMAP.md#11-definiciones-y-distinciones-criterio-norma`.
- `.github/` contiene `workflows/verificar.yml` y `PULL_REQUEST_TEMPLATE.md`; `FUNDING.yml` es opcional.
- El pipeline verifica la firma DCO en pull requests, las auditorias documental y de seguridad, y el escaneo de secretos.
- Commits en imperativo, un proposito por commit y referencia a la incidencia cuando exista.
- Formatos: UTF-8 y fin de linea LF, salvo `.ps1`, `.cmd` y `.bat` en CRLF (ver `.gitattributes` y `.editorconfig`).

## Personalizacion
- `.norma/config.json` admite `estructura: {nivel}` (`basica`: 12 documentos obligatorios; `completa` —defecto—: 21) y claves propias del proyecto. La auditoria documental aplica el perfil configurado.
- Aplicar la estructura base: `norma estructura aplicar --repo .`.
- Las zonas y nombres pueden ampliarse por proyecto sin romper los minimos.

## Documentos relacionados
- [UNIVERSALES/licencias.md](licencias.md)
- [UNIVERSALES/criptografia.md](criptografia.md)
- [PROCEDIMIENTOS/publicar.md](../PROCEDIMIENTOS/publicar.md)
- [CHECKLIST.md](../CHECKLIST.md)
