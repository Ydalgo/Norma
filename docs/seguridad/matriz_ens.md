# Matriz de correspondencia ENS (RD 311/2022 — Anexo II)

> **Aviso legal y técnico:** NORMA-SEC-001 utiliza el ENS categoría **ALTA** como
> **referencia técnica**. Esta matriz no constituye una declaración de conformidad
> ENS (RD 311/2022, BOE-A-2022-7191): cada proyecto sujeto al ENS debe realizar
> su propia categorización, análisis de riesgos, declaración de aplicabilidad y
> recopilación de evidencias verificables.

---

## 1. Resumen por familias (NORMA-SEC-001 ↔ ENS)

| Familia ENS | Controles NORMA-SEC-001 relacionados |
|---|---|
| `org.1` Política de seguridad | `SEC-01` (`UNIVERSALES/seguridad.md`) |
| `org.2` Normativa de seguridad | `SEC-01` |
| `org.3` Procedimientos de seguridad | `SEC-01`, `SEC-INC` |
| `org.4` Proceso de autorización | `SEC-01`, `SEC-IAM` |
| `op.pl` Planificación | `SEC-01`, `SEC-RES` |
| `op.acc` Control de acceso | `SEC-IAM` |
| `op.exp` Explotación | `SEC-INF`, `SEC-AUD` |
| `op.mon` Monitorización del sistema | `SEC-AUD`, `SEC-INC` |
| `op.cont` Continuidad del servicio | `SEC-RES` |
| `mp.if` Instalaciones e infraestructura | `SEC-PHY`, `SEC-INF` |
| `mp.per` Personal | `SEC-01`, `SEC-IAM` |
| `mp.eq` Equipamiento | `SEC-INF`, `SEC-PHY` |
| `mp.com` Comunicaciones | `SEC-NET`, `SEC-CRY` |
| `mp.si` Soportes de información | `SEC-DAT`, `SEC-CRY` |
| `mp.sw` Aplicaciones informáticas | `SEC-DEV`, `SEC-SUP` |
| `mp.info` Información | `SEC-DAT` |
| `mp.s` Servicios | `SEC-NET`, `SEC-INF` |

---

## 2. Desglose medida a medida (Anexo II — referencia categoría ALTA)

> Los refuerzos indicados como `[ALTA]` corresponden a controles adicionales o
> más estrictos exigidos en la categoría ALTA del Anexo II.

### 2.1 Marco organizativo (`org`)

| Medida ENS | Descripción breve | Control NORMA | Refuerzo `[ALTA]` / Evidencia esperada |
|---|---|---|---|
| `org.1` | Política de seguridad | `SEC-01` | Aprobación por dirección, roles y revisión periódica en `UNIVERSALES/seguridad.md`. |
| `org.2` | Normativa de seguridad | `SEC-01` | Normas específicas aprobadas y publicadas en el repo (`AGENTS.md`, `UNIVERSALES/`). |
| `org.3` | Procedimientos de seguridad | `SEC-01`, `SEC-INC` | Guías operativas reproducibles (`PROCEDIMIENTOS/`). |
| `org.4` | Proceso de autorización | `SEC-01`, `SEC-IAM` | Autorizaciones documentadas de acceso, despliegue y excepciones (`excepciones.md`). |

### 2.2 Marco operacional (`op`)

| Medida ENS | Descripción breve | Control NORMA | Refuerzo `[ALTA]` / Evidencia esperada |
|---|---|---|---|
| `op.pl.1` | Análisis de riesgos | `SEC-01`, `SEC-RES` | `[ALTA]` Análisis formal actualizado ante cambios mayores o incidentes. |
| `op.pl.2` | Arquitectura de seguridad | `SEC-DEV`, `SEC-INF` | `[ALTA]` `docs/ARQUITECTURA.md` y ADRs con límites de confianza y controles. |
| `op.pl.3` | Adquisición de nuevos componentes | `SEC-SUP` | Evaluación previa de dependencias (`sbom.spdx.json`, licencias y `SEC-SUP-004`). |
| `op.pl.4` | Dimensionamiento / gestión de capacidades | `SEC-RES` | Umbrales, límites y alertas operativas documentados. |
| `op.acc.1` | Identificación | `SEC-IAM` | Identidad única por usuario/agente; sin cuentas genéricas compartidas. |
| `op.acc.2` | Requisitos de acceso | `SEC-IAM` | Principio de mínimo privilegio (p. ej. `permissions: contents: read` en CI). |
| `op.acc.3` | Segregación de funciones y tareas | `SEC-IAM` | `[ALTA]` Agentes no auto-aprueban excepciones ni promueven reglas globales. |
| `op.acc.4` | Proceso de gestión de derechos de acceso | `SEC-IAM` | Revisión y revocación periódica de tokens/permisos (delegación en `gtm`). |
| `op.acc.5` | Mecanismo de autenticación | `SEC-IAM`, `SEC-CRY` | `[ALTA]` Tokens temporales / MFA en repositorios y entornos críticos. |
| `op.acc.6` | Acceso local (*local logon*) | `SEC-IAM` | Protección de credenciales locales sin exponer secretos en código ni logs. |
| `op.acc.7` | Acceso remoto | `SEC-NET`, `SEC-IAM` | `[ALTA]` Canales cifrados (sin HTTP plano) y autenticación fuerte. |
| `op.exp.1` | Inventario de activos | `SEC-SUP`, `SEC-INF` | Inventario verificable (`sbom.spdx.json`, `.norma/project.db`). |
| `op.exp.2` | Configuración de seguridad | `SEC-INF` | Configuración mínima endurecida y verificada por código (`.norma/config.json`). |
| `op.exp.3` | Gestión de la configuración de seguridad | `SEC-DEV`, `SEC-INF` | `[ALTA]` Control de cambios en Git con DCO y validación en CI. |
| `op.exp.4` | Mantenimiento y actualizaciones de seguridad | `SEC-SUP` | Seguimiento de vulnerabilidades (`SEC-SUP-004` offline) y actualizaciones controladas. |
| `op.exp.5` | Gestión de cambios | `SEC-DEV` | PRs revisadas, pruebas automáticas y `CHANGELOG.md` actualizado. |
| `op.exp.6` | Protección frente a código dañino | `SEC-SUP`, `SEC-DEV` | `[ALTA]` Escaneo de secretos/patrones y acciones CI fijadas por SHA completo. |
| `op.exp.7` | Gestión de incidentes | `SEC-INC` | Procedimiento documentado de detección, contención y recuperación. |
| `op.exp.8` | Registro de la actividad | `SEC-AUD` | `[ALTA]` Logs append-only (`.norma/runs.jsonl`, `.norma/events.jsonl`, `audit_events`). |
| `op.exp.9` | Registro de la gestión de incidentes | `SEC-INC`, `SEC-AUD` | Trazabilidad de causa raíz, acciones correctivas y lecciones aprendidas. |
| `op.exp.10` | Protección de claves criptográficas | `SEC-CRY` | `[ALTA]` Sin claves privadas en repo; gestión externa y rotación. |
| `op.mon.1` | Detección de intrusión | `SEC-AUD`, `SEC-INC` | Supervisión de anomalías y alertas ante deriva o accesos no autorizados. |
| `op.mon.2` | Sistema de métricas | `SEC-AUD` | Métricas reproducibles (`norma verificar`, `norma auditar`, `norma doctor`). |
| `op.mon.3` | Vigilancia | `SEC-AUD`, `SEC-SUP` | Revisión periódica de workflows CI, SBOM y avisos de seguridad. |
| `op.cont.1` | Análisis de impacto | `SEC-RES` | Identificación de activos críticos, RTO/RPO y dependencias bloqueantes. |
| `op.cont.2` | Plan de continuidad | `SEC-RES` | Procedimiento de recuperación y doble copia independiente (`ADR-0003` §2.9). |
| `op.cont.3` | Pruebas periódicas | `SEC-RES` | `[ALTA]` Restauración probada de copias de seguridad y verificación de integridad. |

### 2.3 Medidas de protección (`mp`)

| Medida ENS | Descripción breve | Control NORMA | Refuerzo `[ALTA]` / Evidencia esperada |
|---|---|---|---|
| `mp.com.1` | Perímetro seguro | `SEC-NET` | Aislamiento de ejecución (sandbox, MCP solo `stdio` local). |
| `mp.com.2` | Protección de la confidencialidad | `SEC-NET`, `SEC-CRY` | `[ALTA]` TLS 1.2+; detección de HTTP plano en `auditar seguridad`. |
| `mp.com.3` | Protección de la autenticidad e integridad | `SEC-CRY`, `SEC-SUP` | `[ALTA]` Hashes SHA-256 / firmas (`core/sello.py`, `sello/v1`). |
| `mp.si.1` | Etiquetado | `SEC-DAT` | Clasificación explícita de sensibilidad y licencias (`REUSE.toml`, SPDX). |
| `mp.si.2` | Criptografía | `SEC-CRY` | `[ALTA]` Sin `md5`/`sha1` (salvo excepción documentada con motivo), plan PQC en `UNIVERSALES/criptografia.md`. |
| `mp.si.3` | Custodia | `SEC-DAT` | Separación de ámbitos (`global`, `learned`, `project`, `ephemeral`). |
| `mp.si.4` | Transporte | `SEC-DAT`, `SEC-NET` | `[ALTA]` Transferencias cifradas y verificadas por hash. |
| `mp.si.5` | Borrado y destrucción | `SEC-DAT` | `[ALTA]` Borrado en cascada al eliminar proyectos (índices, cachés, derivados). |
| `mp.sw.1` | Desarrollo de aplicaciones | `SEC-DEV` | `[ALTA]` Separación entornos, revisiones, pruebas unitarias y `auditar codigo`. |
| `mp.sw.2` | Aceptación y puesta en servicio | `SEC-DEV`, `SEC-SUP` | `[ALTA]` Puerta de entrega (`preparar entrega`, `verificar`, SBOM al día). |
| `mp.info.1` | Datos personales | `SEC-DAT` | Minimización, base legal RGPD/LOPDGDD y prohibición de datos reales en fixtures. |
| `mp.info.2` | Calificación de la información | `SEC-DAT` | Etiquetado y política de retención documentada. |
| `mp.info.3` | Firma electrónica / integridad | `SEC-CRY` | `[ALTA]` Firma de commits (DCO) y manifiestos `sello/v1`. |
| `mp.info.4` | Sellos de tiempo | `SEC-AUD` | `[ALTA]` Timestamps UTC ISO-8601 en `runs.jsonl`, `events.jsonl` y SBOM. |
| `mp.info.5` | Limpieza de documentos | `SEC-DAT` | Redacción automática de secretos en incidencias y sin rutas privadas en informes. |
| `mp.info.6` | Copias de seguridad | `SEC-RES` | `[ALTA]` Copias locales + independientes verificadas por hash (pendiente Fase 7). |
| `mp.s.1` | Protección del correo electrónico | `SEC-NET` | Aplicable según perfil de despliegue del proyecto. |
| `mp.s.2` | Protección de servicios y aplicaciones web | `SEC-NET`, `SEC-DEV` | `[ALTA]` Validación de entradas (`S6` en `comparar`), cabeceras y mínimo privilegio. |
| `mp.s.4` | Protección frente a denegación de servicio | `SEC-RES` | Timeouts y límites de tamaño/línea (p. ej. 1 MB en MCP, 60 s en git). |

---

## 3. Trazabilidad verificable a comandos de NORMA (automatizado vs. organizativo)

> Solo se marcan como **Automatizado** las medidas que tienen un comprobador determinista real ejecutado por código en NORMA. El resto requiere evidencia documental/organizativa por proyecto.

| Medidas ENS (Anexo II) | Modo de verificación | Comando / verificador real de NORMA | Evidencia producida |
|---|---|---|---|
| `op.pl.3`, `op.exp.1`, `op.exp.4` | **Automatizado** | `norma sbom generar` / `norma sbom comprobar` (`SEC-SUP-001..004`) | `sbom.spdx.json` (Python, npm, Cargo, Go, Maven, NuGet, Composer) + cruce offline `vulns_db` |
| `op.acc.2`, `op.exp.6`, `mp.com.2`, `mp.si.2`, `mp.info.5` | **Automatizado** | `norma auditar seguridad` (`security.py`, `security_excepciones.py`) | Secretos redactados, cripto débil multilenguaje, HTTP plano, workflows CI con SHA, PQC, ciclo de vida de excepciones |
| `op.acc.3`, `op.exp.3`, `op.exp.5`, `mp.sw.1`, `mp.sw.2` | **Automatizado** | `norma preflight`, `norma --detalle minimo ejecutar --flujo entrega`, `scripts/verificar_dco.py` | Contrato previo, auditorías paralelas, DCO en PR y `push`, reglas no excepcionables en código |
| `op.exp.8`, `op.mon.2`, `mp.info.4` | **Automatizado** | `norma resultados [run_id]`, `norma beneficios`, `norma doctor` | `.norma/runs.jsonl` (UTC ISO-8601 con bloqueo cooperativo) + diagnósticos |
| `mp.com.3`, `mp.info.3` | **Automatizado** | `norma sello generar` / `norma sello verificar` (`sello/v1`) | Manifiesto SHA-256 + firma `HMAC-SHA256` opcional + atestación `HEAD`/SBOM/`run_id` |
| `op.mon.3` | **Automatizado (24 h)** | `norma normativa comprobar` (`actualizador_normativo.py`) | Seguimiento SHA-256 de fuentes oficiales (BOE/EUR-Lex) con validación HTTPS y tope de 10 MiB |
| `org.1..4`, `op.pl.1`, `op.exp.7/9`, `op.cont.1..3`, `mp.if.*`, `mp.per.*`, `mp.info.1/6` | **Organizativo / Manual** | Revisión documental y auditoría externa del proyecto (`norma auditar documentacion` solo comprueba coherencia formal) | Actas, análisis de riesgos, pruebas reales de restauración, RAT/RGPD |

---

## 4. Plantilla de matriz por proyecto (uso operativo)

Copiar y completar en cada proyecto sujeto a ENS (sin declarar `CONFORME` si no existe evidencia verificable):

| Requisito NORMA | Medida ENS | Análisis de riesgos | Responsable | Evidencia | Estado | Excepción asociada |
|---|---|---|---|---|---|---|
| `SEC-SUP-001/002/003` | `op.exp.1`, `op.pl.3` | Cadena de suministro | *(asignar)* | `sbom.spdx.json` | `PENDIENTE` | — |
| `SEC-SUP-004` | `op.exp.4` | Vulnerabilidades conocidas | *(asignar)* | Base local `seguridad.vulns_db` | `NO_VERIFICABLE` | — |
| `SEC-CRY` | `mp.si.2`, `op.exp.10` | Cripto débil / PQC | *(asignar)* | `UNIVERSALES/criptografia.md` + `auditar seguridad` | `PENDIENTE` | — |
| `SEC-IAM` | `op.acc.2`, `op.acc.3` | Privilegios excesivos | *(asignar)* | `.github/workflows/*.yml` | `PENDIENTE` | — |

---

## 4. Documentos relacionados

- [UNIVERSALES/seguridad.md](../../UNIVERSALES/seguridad.md)
- [UNIVERSALES/criptografia.md](../../UNIVERSALES/criptografia.md)
- [UNIVERSALES/cadena_suministro.md](../../UNIVERSALES/cadena_suministro.md)
- [VERIFICACION/SECURITY/catalogo.md](../../VERIFICACION/SECURITY/catalogo.md)
- [excepciones.md](excepciones.md)
- RD 311/2022 (BOE-A-2022-7191)
