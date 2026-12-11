# Seguridad - NORMA-SEC-001 (puerta de entrada)

**Identificador:** NORMA-SEC-001 · **Versión:** 1.0 · **Estado:** Borrador
normativo consolidado en el repo · **Clasificación:** UNIVERSAL / OBLIGATORIO
**Referencia técnica:** ENS ALTO (RD 311/2022) — la conformidad oficial
depende del ámbito, análisis de riesgos y evidencias exigibles por el ENS;
este estándar no es por sí mismo una certificación.

Decisiones de diseño fijadas:

| Parámetro | Decisión |
|---|---|
| Exigencia | ENS ALTA como referencia técnica |
| Independencia | Autonomía completa de seguridad sin Internet |
| Criptografía | Protección completa híbrida, con transición postcuántica |
| Excepciones | Controladas, justificadas, temporales y auditables |

## Jerarquía normativa

- **M — Obligatorio universal:** en todos los proyectos cuando exista el objeto.
- **C — Condicional:** se activa con la tecnología/riesgo indicado; se declara
  aplicable o no aplicable expresamente.
- **R — Reforzado:** protecciones extra para riesgo elevado, exposición
  pública o información sensible.
- **P — Procedimental:** documentación, autorización, seguimiento o evidencia.

Ningún requisito M se omite por decisión del agente IA o del desarrollador.
La seguridad no depende de que un modelo interprete bien unas instrucciones:
lo decidible lo ejecuta el código (`norma auditar seguridad`, `verificar`,
CI) y el resto queda como evidencia revisable.

## Principios

Seguridad desde el diseño y por defecto · mínimo privilegio y denegación por
defecto · defensa en profundidad · separación de responsabilidades y de
autenticación/autorización · reducción de superficie de ataque · validación
de toda entrada no confiable · protección del dato en todo su ciclo de vida ·
trazabilidad · recuperabilidad · agilidad criptográfica · independencia de
proveedores para los controles esenciales · verificación objetiva y
reproducible · privacidad desde el diseño.

## Clasificación de la información

Pública · interna · confidencial · restringida/crítica, según impacto de
divulgación, modificación, pérdida e indisponibilidad, requisitos legales y
vida útil. Secretos, claves privadas, tokens y material de recuperación
tienen siempre protección específica ([criptografia.md](criptografia.md)).

## Sub-normas por área (NORMA-SEC-001)

| Área | Documento | Familias |
|---|---|---|
| Criptografía y PQC | [criptografia.md](criptografia.md) | SEC-CRY |
| Identidad y acceso | [identidad_y_acceso.md](identidad_y_acceso.md) | SEC-IAM |
| Protección de datos | [proteccion_datos.md](proteccion_datos.md) | SEC-DAT |
| Desarrollo seguro | [desarrollo_seguro.md](desarrollo_seguro.md) | SEC-DEV |
| Cadena de suministro | [cadena_suministro.md](cadena_suministro.md) | SEC-SUP |
| Comunicaciones seguras | [comunicaciones_seguras.md](comunicaciones_seguras.md) | SEC-NET |
| Infraestructura segura | [infraestructura_segura.md](infraestructura_segura.md) | SEC-INF |
| Resiliencia | [resiliencia.md](resiliencia.md) | SEC-RES |
| Auditoría y trazabilidad | [auditoria_seguridad.md](auditoria_seguridad.md) | SEC-AUD |
| Seguridad de IA/agentes | [seguridad_ia.md](seguridad_ia.md) | SEC-AI |
| Seguridad física | [seguridad_fisica.md](seguridad_fisica.md) | SEC-PHY |
| Independencia operativa | [independencia_operativa.md](independencia_operativa.md) | SEC-OFF |

Catálogo y baterías: [VERIFICACION/SECURITY/catalogo.md](../VERIFICACION/SECURITY/catalogo.md).
Correspondencia ENS: [docs/seguridad/matriz_ens.md](../docs/seguridad/matriz_ens.md).

## Excepciones (SEC-EXC)

Toda excepción identifica el requisito, justifica técnica y operativamente,
analiza el riesgo residual, define controles compensatorios, responsable y
autoridad, y lleva fecha de caducidad y plan de resolución. Registro:
[docs/seguridad/excepciones.md](../docs/seguridad/excepciones.md); procedimiento:
[PROCEDIMIENTOS/gestion_excepciones_seguridad.md](../PROCEDIMIENTOS/gestion_excepciones_seguridad.md).
Nunca ocultan incumplimientos críticos explotables ni contradicen obligaciones
legales/ENS aplicables.

## Autenticacion con GitHub

Para operaciones `git` y `gh` contra GitHub se recomienda
[GitHub Token Manager](https://github.com/Ydalgo/GitHub-Token-Manager):

- Ejecuta los comandos sin exponer credenciales al agente ni al historial.
- **Método habitual: GitHub App acotada por repositorio** con permisos mínimos
  (`gtm app token --repo <owner/repo> --perm contents=write`). El OAuth de
  cuenta completa (`start` / `login`) abarca todos los repositorios de la
  cuenta; GTM avisa de ese riesgo y lo reserva a la configuración inicial.
- La sesión local se guarda cifrada (DPAPI) fuera del repositorio y **caduca**
  (1 hora por defecto, `GTM_SESSION_TTL`); al caducar se reautoriza con `start`.
- Permite asociar un perfil por proyecto con `bind`.
- Antes de comandos destructivos, `gtm exec` sincroniza un **respaldo local
  doble append-only** (`gtm backup`: copia corta de 7 días y larga de 45 días);
  `gtm backup list|diff|restore` permite recuperar ficheros o ramas por error.
- `gtm setup` guía la primera configuración (GitHub App y copias de respaldo).
- `gtm git contrib-check` detecta si un repositorio exige DCO o CLA.

Flujo recomendado:

1. Ejecutar el comando a traves del lanzador del gestor:
   `"<ruta>/lanzador.cmd" exec -- <comando>`.
2. Si devuelve un error de configuracion, ejecutar `"<ruta>/lanzador.cmd" start`.
3. Mostrar al usuario la URL y el codigo de dispositivo; esperar la autorizacion.
4. No leer archivos de sesion, `.git/config` ni variables de entorno buscando credenciales.

## Proyectos colaborativos

Cuando varias personas (y agentes) trabajan en el mismo repositorio:

- **Credenciales personales e intransferibles.** Cada colaborador usa su propia
  instalacion de GTM, su propia sesion y sus propios perfiles. Nunca se
  comparten tokens, archivos `session*.dat`, claves `.pem` ni copias de respaldo
  entre personas o maquinas. Lo unico potencialmente compartible es el respaldo
  remoto cifrado de extremo a extremo (ADR-0008 de GTM), solo si la politica del
  equipo lo permite y cumple la norma postcuantica.
- **Minimo privilegio por proyecto.** La GitHub App se instala por
  organizacion/repositorio con los permisos minimos; el token de instalacion
  acotado es el metodo habitual de trabajo.
- **Un perfil por proyecto y persona.** Cada colaborador asocia la carpeta del
  proyecto a su perfil con `gtm bind <perfil>`; la asociacion es local
  (`projects.json`) y no contiene secretos.
- **Sesiones de corta duracion.** No se alarga el TTL de sesion en proyectos
  compartidos; al caducar, cada persona reautoriza con `start`.
- **DCO por persona.** Cada commit de un colaborador lleva su propia firma
  `Signed-off-by` (`git commit -s`). Antes de contribuir se ejecuta
  `gtm git contrib-check`: si el repositorio exige DCO, se firma con `-s`; si
  exige CLA, solo la persona fisica puede firmarlo, nunca un agente en su
  nombre.
- **Bajas y revision de accesos.** Al salir un colaborador se le retira de la
  instalacion de la GitHub App, se revocan sus tokens (`gtm app revoke`) y se
  revisan los permisos del repositorio.
- **Respaldo local por maquina.** Las instantaneas de `gtm backup` son locales
  a cada equipo; no se suben a repositorios compartidos salvo como respaldo
  cifrado E2EE con criptografia postcuantica (ver
  [UNIVERSALES/criptografia.md](criptografia.md)).

## Verificacion
- `norma auditar seguridad` busca patrones de formato real (claves de acceso, tokens de GitHub y `github_pat_`, claves `sk-`, claves privadas PEM, JWT) y credenciales asignadas con valor citado o largo; las coincidencias se redactan (patrón y línea, nunca el valor).
- En prosa `.md`, las asignaciones de credenciales son advertencia (suelen ser ejemplos); los formatos de secreto son siempre error.
- Las rutas excluidas se configuran por proyecto en `.norma/config.json` (`seguridad.excluir`: patrones glob sobre la ruta relativa, p. ej. fixtures de pruebas).
- La declaracion PQC exige `UNIVERSALES/criptografia.md` con inventario y plan de migracion, o configuracion con `postcuantica` e `inventario` en `true`. Una casilla marcada no es cumplimiento.

## Documentos relacionados
- [CHECKLIST.md](../CHECKLIST.md)
- [SIVP.md](../SIVP.md)
- [UNIVERSALES/criptografia.md](criptografia.md)
- [VERIFICACION/SECURITY/catalogo.md](../VERIFICACION/SECURITY/catalogo.md)
- [PROCEDIMIENTOS/publicar.md](../PROCEDIMIENTOS/publicar.md)
- [PROCEDIMIENTOS/auditoria_seguridad.md](../PROCEDIMIENTOS/auditoria_seguridad.md)
