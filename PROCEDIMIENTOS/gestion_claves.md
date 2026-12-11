# Gestion de claves - Procedimiento

## Proposito
Generar, almacenar, rotar, revocar y recuperar el material criptografico
con controles segun el riesgo (SEC-CRY-050..055).

## Pasos
1. **Generar** con CSPRNG del sistema/libreria aprobada; nunca a mano ni con
   algoritmos propios.
2. **Almacenar** separado de los datos cifrados: almacen del SO, fichero con
   permisos minimos fuera del repo o HSM/KMS cuando el riesgo lo exija.
3. **Usar** por finalidad (una clave por proposito); registrar donde vive.
4. **Rotar** segun calendario y ante sospecha de compromiso; **revocar**
   acceso al instante si se compromete.
5. **Respaldar** con proteccion equivalente o superior; **recuperar** siguiendo
   el procedimiento documentado y probandolo al menos una vez.

## Reglas
- Sin claves en claro en repo, docs, logs ni historial (SEC-CRY-005).
- Perder una clave no debe equivaler a perder los datos si existe recuperacion
  definida; si no existe, se declara ese riesgo en el inventario.

## Documentos relacionados
- [UNIVERSALES/criptografia.md](../UNIVERSALES/criptografia.md)
- [UNIVERSALES/identidad_y_acceso.md](../UNIVERSALES/identidad_y_acceso.md)
