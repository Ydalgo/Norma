# Auditoria de seguridad - NORMA

## 1. Alcance

Revision de seguridad del proyecto NORMA antes de iniciar la Fase 3 (adopcion):
- Escaneo automatico de secretos (`norma auditar seguridad`).
- Revision manual de: motor de renombrado, servidor MCP, personalizacion, medicion de tokens, llamadas a subprocess, launchers y dependencias.
- Revision de la norma universal de seguridad (`UNIVERSALES/seguridad.md`).

## 2. Metodologia

- Herramienta propia: `python -m norma --modo vibecoding auditar seguridad --repo .` (resultado: `ok`, 0 incidencias).
- Revision estatica manual de los modulos con mayor superficie de riesgo.
- Verificacion de ausencia de dependencias externas en `pyproject.toml`.

## 3. Hallazgos

| ID | Severidad | Hallazgo | Estado |
|---|---|---|---|
| SEC-01 | Alta | `renombrar` aceptaba rutas `../` o absolutas: podia escribir fuera del proyecto (path traversal). | Corregido |
| SEC-02 | Media | Llamadas a `git` sin timeout: un repositorio o FS lento podia bloquear el proceso. | Corregido |
| SEC-03 | Media | MCP: una excepcion en una herramienta tumbaba el bucle del servidor. | Corregido |
| SEC-04 | Baja | `personalizar` creaba directorios inexistentes en lugar de fallar. | Corregido |
| SEC-05 | Baja | Ausencia de `.gitignore`: riesgo de versionar artefactos (`__pycache__`, `dist`). | Corregido |
| SEC-06 | Info | Sin secretos detectados (escaneo propio + revision manual). | Verificado |
| SEC-07 | Info | Sin dependencias externas: solo biblioteca estandar. | Verificado |
| SEC-08 | Info | Launchers `norma.ps1`/`norma.cmd`: solo passthrough a `python -m norma`. | Revisado |
| SEC-09 | Info | Publicacion en GitHub: autenticacion mediante GitHub Token Manager, sin exponer credenciales. | Resuelto |
| SEC-10 | Info | Pipeline CI con auditorias y escaneo basico de secretos (`.github/workflows/verificar.yml`). | Resuelto |

## 4. Correcciones aplicadas

- `NORMA/norma/renombrar.py`: validacion de contencion (`_dentro_de`) y rechazo de rutas vacias, `.`, `..` o fuera de la raiz.
- `NORMA/norma/analyzers/changes.py`, `analyzers/estado.py`, `comparar.py`, `contexto.py`, `tokens.py`: timeout de 60 s con degradacion controlada.
- `NORMA/norma/mcp/server.py`: captura de excepciones por herramienta (`MCP-002`), limite de linea (1 MB) y soporte de `shutdown`/`exit`.
- `NORMA/norma/personalizar.py`: errores `PER-001` (repo inexistente), `PER-002` (proyecto vacio) y `PER-003` (config no objeto).
- `.gitignore` y `.gitattributes` en la raiz del proyecto.
- `.github/workflows/verificar.yml`: compilacion, auditoria documental, auditoria de seguridad y escaneo basico de secretos.
- `NORMA/norma/analyzers/documentation.py`: ruta corregida (`arquitectura.md`) y enlaces externos ignorados.
- `NORMA/norma/cli.py`: codigo de salida `1` cuando hay fallos verificados, para integracion continua.
- `NORMA/README.md`: seccion de seguridad e instalacion.
- `UNIVERSALES/seguridad.md` y `PROCEDIMIENTOS/publicar.md`: recomendacion y flujo con GitHub Token Manager.

## 5. Recomendaciones

- Mantener la autenticacion de GitHub exclusivamente mediante GitHub Token Manager.
- Inventario y SBOM (SEC-SUP-001/002/003) implementados por codigo (`scripts/sbom.py`, SPDX 2.3, check `suministro` en `auditar seguridad`); el escaneo de vulnerabilidades (SEC-SUP-004) queda como ampliacion posterior offline en la Fase 4.
- No almacenar secretos en `.norma/config.json` ni en informes generados.
- Revisar el workflow de CI cuando se incorporen nuevas tecnologias.

## 6. Conclusion

El escaneo automatico no detecta secretos y las correcciones eliminan los riesgos identificados. La autenticacion ya no expone credenciales y el pipeline verifica seguridad y documentacion en cada publicacion. El proyecto queda apto para la Fase 3 (adopcion).

## 7. Documentos relacionados

- [ROADMAP.md](ROADMAP.md)
- [IDEAS/NORMA_API.md](IDEAS/NORMA_API.md)
- [../UNIVERSALES/seguridad.md](../UNIVERSALES/seguridad.md)
- [../SIVP.md](../SIVP.md)
