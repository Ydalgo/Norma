# Criptografia - Normas universales (NORMA-SEC-001 §7)

## Proposito
Politica de proteccion criptografica completa para todo proyecto NORMA:
confidencialidad, integridad y autenticidad en almacenamiento y transmision,
con transicion postcuantica (PQC) hibrida y agilidad criptografica. No todo
dato exige PQC hoy; todo dato confidencial exige proteccion adecuada,
inventariada y verificable. Una declaracion documental no equivale a
cumplimiento tecnico.

## Contenido
- Criptografia simetrica autenticada, derivacion de claves y funciones hash.
- Criptografia postcuantica: inventario, hibridacion y migracion por fases.
- Gestion de claves segun riesgo (plataforma, dispositivos o HSM).
- Controles compensatorios para protocolos sin soporte PQC.

## Reglas generales
- SEC-CRY-001 (M): toda informacion confidencial se protege en transito y en reposo.
- SEC-CRY-002 (M): solo algoritmos y protocolos reconocidos, vigentes y apropiados.
- SEC-CRY-003 (M): prohibido desarrollar criptografia propia para produccion.
- SEC-CRY-004 (M): prohibidos algoritmos obsoletos/inseguros (MD5, SHA-1 para
  seguridad, TLS 1.0/1.1, modos sin autenticacion en desarrollo nuevo).
- SEC-CRY-005 (M): claves privadas y secretos nunca en claro en repositorio,
  documentacion, registros ni historial.

## Simetrica, derivacion y resumen
- SEC-CRY-010/011 (M): cifrado autenticado (AES-256-GCM o ChaCha20-Poly1305
  preferentes); unicidad de nonces garantizada.
- SEC-CRY-012/013 (M): separacion de claves por finalidad; rotacion,
  revocacion y recuperacion definidas.
- SEC-CRY-020 (M): contraseñas con Argon2id (sal individual, parametros
  resistentes); SEC-CRY-021 (C): PBKDF2 solo con requisitos FIPS/compatibilidad.
- SEC-CRY-022 (M): resumen minimo SHA-256 (preferir SHA-384/512 o SHA-3);
  SEC-CRY-024 (M): comparaciones de secretos en tiempo constante cuando aplique.

## Postcuantica e hibridacion
- SEC-CRY-030 (M): inventario criptografico mantenido (abajo).
- SEC-CRY-031 (M): agilidad criptografica: sustituir algoritmos/proveedores
  sin rediseno completo.
- SEC-CRY-032 (M): evaluar captura ahora/descifrado despues para datos de
  confidencialidad a largo plazo.
- SEC-CRY-033 (R): hibridos clasico+PQC cuando exista perfil interoperable,
  estandarizado y soportado. SEC-CRY-034 (M): ML-KEM (FIPS 203) como
  referencia de establecimiento de claves. SEC-CRY-035 (R): ML-DSA (FIPS 204)
  para firmas; SEC-CRY-036 (C): SLH-DSA (FIPS 205) como alternativa hash.
- SEC-CRY-037 (M): AES-256 o SHA-512 no son "postcuanticos" por si solos.
- SEC-CRY-038 (M): dos algoritmos sin composicion correcta no son "hibrido".
- SEC-CRY-039 (M): prohibida la degradacion silenciosa a clasico cuando la
  politica exige hibrido.
- SEC-CRY-040 (P): politica criptografica documentada con esta norma:
  algoritmos, versiones, parametros, finalidad, dependencias, limitaciones
  y plan de migracion. Revisar erratas/revisiones oficiales (FIPS 203/204).

## Gestion de claves
- SEC-CRY-050 (M): generacion con CSPRNG y controles de acceso, rotacion,
  revocacion, destruccion y recuperacion documentados.
- SEC-CRY-052 (M): separar el material criptografico de los datos cifrados
  cuando la arquitectura lo permita.
- SEC-CRY-053 (C): almacenes del SO, dispositivos criptograficos o HSM/KMS
  cuando la sensibilidad y el riesgo lo requieran (no universales).
- SEC-CRY-054 (M): las copias de claves, con proteccion equivalente o superior.
- Protocolo: [PROCEDIMIENTOS/gestion_claves.md](../PROCEDIMIENTOS/gestion_claves.md).

## Protocolos sin soporte PQC
Cuando un protocolo aun no soporta PQC (p. ej. SSH en algun tramo, o APIs de
terceros que imponen su esquema), se aplican controles compensatorios
adecuados al riesgo y al protocolo —no una VPN postcuantica universal—,
documentados como excepcion temporal en el registro de excepciones.

## Inventario criptográfico

Obligatorio (SEC-CRY-030). Cada proyecto mantiene esta tabla actualizada;
`norma auditar seguridad` comprueba su existencia junto al plan (el código
decide, no basta una declaración):

| Mecanismo | Algoritmo / protocolo | Finalidad | Dependencia y versión | Estado PQC |
|---|---|---|---|---|
| (ejemplo) Cifrado de sesión en reposo | AES-256-GCM | Confidencialidad local | librería X, vY | Clásico; plan híbrido fase 2 |

## Plan de migración

1. **Inventario (desde la adopción):** tabla anterior completa y revisada
   en cada cambio criptográfico.
2. **Híbrido en lo controlable:** establecimiento de claves híbrido clásico
   + ML-KEM en los puntos propios cuando haya perfil interoperable soportado.
3. **Terceros:** migrar cuando el proveedor lo ofrezca (firmas impuestas,
   TLS de terceros); mientras tanto, excepción temporal registrada.
4. **Revisión:** anual y ante nuevas publicaciones NIST/erratas FIPS.

## Verificacion
- `norma auditar seguridad` comprueba secretos redactados, criptografia
  debil, HTTP plano y declaracion PQC completa: `UNIVERSALES/criptografia.md`
  con inventario y plan de migración, o `.norma/config.json` con
  `criptografia.postcuantica: true` e `inventario: true`. Sin ambos elementos
  es advertencia, nunca cumplimiento.
- Las excepciones siguen el registro de [docs/seguridad/excepciones.md](../docs/seguridad/excepciones.md).

## Documentos relacionados
- [UNIVERSALES/seguridad.md](seguridad.md)
- [UNIVERSALES/repositorio.md](repositorio.md)
- [PROCEDIMIENTOS/gestion_claves.md](../PROCEDIMIENTOS/gestion_claves.md)
- [CHECKLIST.md](../CHECKLIST.md)
- [SIVP.md](../SIVP.md)
