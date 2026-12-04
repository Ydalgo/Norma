# Criptografia - Normas universales

## Proposito
Garantizar que todo almacenamiento, transmision y recepcion de datos usa criptografia resistente a la computacion cuantica (postcuantica, PQC).

## Contenido
- Algoritmos PQC aprobados (NIST): ML-KEM (Kyber), ML-DSA (Dilithium), SLH-DSA (SPHINCS+).
- Cifrado hibrido (clasico + PQC) durante la transicion.
- Ambito: datos en reposo, datos en transito y gestion de claves.

## Reglas
- Todo almacenamiento en reposo debe cifrarse con algoritmos PQC o con esquema hibrido.
- Toda transmision y recepcion de datos (web, APIs, git sobre HTTPS, correo, mensajeria, copias de seguridad, CI/CD) debe usar TLS 1.3 con intercambio de claves hibrido PQC cuando este disponible; no se admite depender solo de RSA o ECC a largo plazo.
- Los protocolos que aun no soportan PQC (por ejemplo SSH) deben protegerse con controles compensatorios (tunel TLS o VPN postcuantico) hasta su migracion.
- Las claves privadas nunca se almacenan en claro en el repositorio, la documentacion ni el historial.
- La gestion de claves usa HSM o KMS con soporte PQC.
- Prohibidos los algoritmos debiles: MD5, SHA-1 y TLS 1.0/1.1.
- Cada proyecto declara su politica PQC en este documento o en `.norma/config.json` (`criptografia.postcuantica: true`) y mantiene un plan de migracion con fechas.
- Las excepciones deben documentarse, aprobarse y tener fecha de caducidad.

## Verificacion
- `norma auditar seguridad` comprueba secretos, criptografia debil, HTTP plano y la declaracion PQC.

## Documentos relacionados
- [UNIVERSALES/seguridad.md](seguridad.md)
- [UNIVERSALES/repositorio.md](repositorio.md)
- [CHECKLIST.md](../CHECKLIST.md)
- [SIVP.md](../SIVP.md)
