# Catalogo de controles de seguridad (NORMA-SEC-001)

## Proposito
Relacionar cada familia de NORMA-SEC-001 con su batería SIVP, su método de
verificación actual y su estado de automatización. Principio: lo ejecutable
lo ejecuta el código (`norma auditar seguridad`, `norma verificar`, CI);
el modelo no interpreta resultados.

Las baterías SIVP se ejecutan con el ejecutor genérico cuando declaran
comandos en `.norma/config.json` (`baterias.<NOMBRE>.comandos`); sin
declaración quedan como no implementadas, nunca como superadas.

Resultados posibles por control: SUPERADO · FALLIDO · ADVERTENCIA ·
NO APLICABLE (justificado) · NO VERIFICABLE (nunca cuenta como superado).

## Baterías

| Batería | Familias | Método hoy | Automatización |
|---|---|---|---|
| SEC-BASE | Transversal (SEC-01 principios) | `auditar seguridad` + `verificar` + CI | Código |
| SEC-IAM | SEC-IAM (identidad/acceso) | Escaneo de credenciales; matriz de permisos manual | Parcial |
| SEC-CRYPTO | SEC-CRY (criptografía/PQC) | `auditar seguridad`: secretos redactados, cripto débil, HTTP plano, PQC con inventario+plan | Código (parcial) |
| SEC-DATA | SEC-DAT (datos/privacidad) | Escaneo parcial; revisión de logs manual | Parcial |
| SEC-DEV | SEC-DEV (desarrollo seguro) | `verificar` real + ruff + suite en CI | Código |
| SEC-SUPPLY | SEC-SUP (suministro) | SBOM SPDX 2.3 por código (Python/npm) + check `suministro` en `auditar seguridad` + `scripts/sbom.py comprobar` en CI; vulnerabilidades (SEC-SUP-004) fuera de alcance v1 | Código (parcial) |
| SEC-INFRA | SEC-INF (infraestructura) | Revisión manual de superficie | Manual |
| SEC-NET | SEC-NET (redes) | HTTP plano en config por código; TLS/límites manual | Parcial |
| SEC-AI | SEC-AI (IA/agentes) | Diseño: autorización fuera del modelo; pruebas adversariales manuales | Manual |
| SEC-AUDIT | SEC-AUD (auditoría) | Evidencias v1 por acción | Código |
| SEC-RES | SEC-RES (resiliencia) | Simulacro de restauración manual con evidencia | Manual |
| SEC-INC | SEC-INC (vulnerabilidades/incidentes) | Procedimientos documentados | Manual |
| SEC-PHYSICAL | SEC-PHY (física) | Inventario/custodia manual | Manual |
| SEC-OFFLINE | SEC-OFF (independencia) | NORMA stdlib-only sin red (comprobable en `pyproject.toml`) | Código |
| SEC-EXCEPTIONS | SEC-EXC (excepciones) | Registro en `docs/seguridad/excepciones.md` revisado en auditoría | Manual asistido |

## Política de bloqueo de publicación

| Resultado | Publicación |
|---|---|
| Obligatorios superados | Permitida |
| Fallo crítico | Bloqueada |
| Fallo alto | Bloqueada hasta resolver o excepción admisible |
| Fallo medio | Tratamiento y evaluación registrados |
| Advertencia | Permitida con seguimiento |
| No aplicable justificado | Permitida |
| No verificable | Nunca se considera superado |

## Evidencias

Cada ejecución conserva: identificador del control, versión del estándar,
elemento examinado, método, fecha/entorno, resultado y limitaciones. La
evidencia de NORMA es la salida v1 de la acción ejecutada, asociada al
commit (huella `git rev-parse HEAD` para reproducibilidad).

## Documentos relacionados
- [UNIVERSALES/seguridad.md](../../UNIVERSALES/seguridad.md)
- [docs/seguridad/matriz_ens.md](../../docs/seguridad/matriz_ens.md)
- [SIVP.md](../../SIVP.md)
- [CHECKLIST.md](../../CHECKLIST.md)
