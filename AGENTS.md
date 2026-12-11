# AGENTS.md — Estándar Universal de Proyectos

## 1. Propósito

Router de normas y punto de entrada del estándar universal de documentación y desarrollo de proyectos.

Define el mandato de trabajo, las áreas de aplicación, la separación entre contenido estático y dinámico, y las reglas mínimas de cumplimiento.

## 2. Instrucciones permanentes (siempre activas)

- Cumplir las normas universales del catálogo.
- Respetar la arquitectura y decisiones documentadas.
- Evaluar el impacto de todos los cambios.
- Verificar los cambios antes de finalizarlos.
- Actualizar la documentación afectada.
- No declarar verificaciones superadas sin evidencias.
- Ejecutar las operaciones `git`/`gh` contra GitHub mediante GitHub Token Manager, sin exponer credenciales.

## 3. Consulta selectiva

Ejecutar `norma contexto` y cargar solo sus `normas_relevantes` (y las `decisiones` aplicables). Consultar [`INDICE.md`](INDICE.md) solo si el contexto no cubre la tarea.
- Nivel de intervención (`contexto.nivel_sugerido`, lo calcula el código): mínimo (solo relevantes + verificar cambios y secretos tocados), normal (verificaciones pertinentes), crítico (todas + evidencias). El mínimo nunca desactiva protecciones universales (secretos, PQC, DCO).
- Dos objetivos, en este orden: NORMA como estándar de calidad garantiza el cumplimiento aplicable aunque cueste tokens; NORMA como asistencia al agente minimiza ese consumo. El segundo nunca debilita al primero.

- Arquitectura: cambios estructurales.
- Seguridad: autenticación, permisos, datos y secretos.
- Criptografía: almacenamiento y transmisión/recepción postcuántica.
- Licencias y repositorio: licencias de software y estructura/formato de git y GitHub.
- Datos: modelos, persistencia y migraciones.
- Documentación: creación y modificación documental.
- Pruebas: modificaciones y verificaciones.
- Despliegue: compilación, instalación y publicación.

## 4. Eficiencia

- No releer documentación ya disponible en contexto.
- No duplicar instrucciones nativas de la herramienta.
- No repetir comprobaciones ya realizadas y verificadas.
- Reutilizar pruebas, herramientas y procedimientos existentes.
- No cargar normas ajenas a la tarea.

## 5. Documentos relacionados

- `GLOSARIO.md`: vocabulario y términos reservados.
- `docs/PLANTILLAS/FICHA_ROADMAP.md`: plantilla de ficha de fase.
- `CHECKLIST.md`: reglas de cumplimiento.
- `AREAS.md`: catálogo del marco de proceso de desarrollo.
- `SIVP.md`: sistema integral de verificación y pruebas.