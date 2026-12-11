# Identidad y acceso - NORMA-SEC-001

## Proposito
Identidades individuales, autenticación resistente y autorización verificada
en el punto de ejecución, con mínimo privilegio.

## Requisitos
- SEC-IAM-001 (M): toda identidad humana o técnica es identificable individualmente.
- SEC-IAM-002 (M): prohibidas las credenciales compartidas entre personas.
- SEC-IAM-003 (M): cuentas técnicas con identidad y finalidad diferenciadas.
- SEC-IAM-004 (M): cuentas predeterminadas eliminadas/desactivadas/protegidas antes de producción.
- SEC-IAM-005 (M): procedimiento de alta, modificación, suspensión y baja.
- SEC-IAM-010/011 (M): credenciales según su naturaleza; contraseñas con derivación específica, sal individual y parámetros resistentes (ver SEC-CRY-020).
- SEC-IAM-012 (R): MFA en operaciones administrativas, sensibles y de alto impacto.
- SEC-IAM-013 (M): protección frente a fuerza bruta, enumeración, reutilización y automatización abusiva.
- SEC-IAM-014 (M): sesiones con expiración, revocación y protección frente a fijación/robo/reuso.
- SEC-IAM-015 (C): tokens con alcance, audiencia, caducidad y permisos limitados.
- SEC-IAM-016 (M): la recuperación nunca es más débil que la autenticación que sustituye.
- SEC-IAM-020 (M): la autorización se verifica en el componente que ejecuta la operación.
- SEC-IAM-021 (M): mínimo privilegio y denegación por defecto.
- SEC-IAM-022 (M): separar lectura, modificación, administración y eliminación.
- SEC-IAM-024 (M): permisos sobre el recurso concreto, no solo sobre la funcionalidad.
- SEC-IAM-025 (R): operaciones destructivas/irreversibles con autorización reforzada.
- SEC-IAM-026 (P): cambios de privilegios registrados.

## Verificacion
- Automático hoy: escaneo de secretos y credenciales en `auditar seguridad`.
- Manual/pendiente motor SEC: matriz de permisos, prueba de denegación por
  defecto y de expiración/revocación de sesiones (ver catálogo SEC-IAM).

## Documentos relacionados
- [UNIVERSALES/seguridad.md](seguridad.md)
- [UNIVERSALES/criptografia.md](criptografia.md)
- [VERIFICACION/SECURITY/catalogo.md](../VERIFICACION/SECURITY/catalogo.md)
