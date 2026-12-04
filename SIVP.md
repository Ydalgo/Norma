# SIVP — Sistema Integral de Verificación y Pruebas

## 1. Propósito

Garantizar que cualquier elemento del proyecto sea verificable: código, arquitectura, configuración, documentación, dependencias, seguridad, despliegues e incluso modificaciones realizadas por agentes de IA.

## 2. Dimensiones de las pruebas

1. Qué se prueba.
2. Tipo de prueba.
3. Cuándo se ejecuta.
4. Cómo se demuestra el resultado.

## 3. Clasificación de pruebas

### 3.1. Pruebas TST (verificación técnica)

| ID | Familia | Finalidad |
|---|---|---|
| TST-01 | Verificación de cambios | Comprobar exclusivamente los cambios realizados. |
| TST-02 | Pruebas unitarias | Comprobar funciones, métodos y componentes aislados. |
| TST-03 | Pruebas de integración | Verificar la interacción entre componentes. |
| TST-04 | Pruebas funcionales | Comprobar funcionalidades y requisitos. |
| TST-05 | Pruebas de regresión | Detectar errores introducidos en funcionalidades existentes. |
| TST-06 | Pruebas de sistema | Verificar el funcionamiento global de la aplicación. |
| TST-07 | Pruebas de aceptación | Comprobar que se cumplen los criterios de aceptación. |
| TST-08 | Pruebas de interfaz y UX | Verificar interfaces, navegación y experiencia de usuario. |
| TST-09 | Pruebas de accesibilidad | Comprobar el cumplimiento de criterios de accesibilidad. |
| TST-10 | Pruebas de seguridad | Detectar vulnerabilidades y configuraciones inseguras. |
| TST-11 | Pruebas de rendimiento | Medir tiempos, consumo y capacidad de respuesta. |
| TST-12 | Pruebas de carga y estrés | Evaluar el comportamiento bajo diferentes cargas. |
| TST-13 | Pruebas de compatibilidad | Comprobar sistemas operativos, navegadores y plataformas. |
| TST-14 | Pruebas de infraestructura | Verificar servidores, servicios, contenedores y configuración. |
| TST-15 | Pruebas de datos | Validar integridad, consistencia, migraciones y persistencia. |
| TST-16 | Pruebas de API e interoperabilidad | Verificar contratos, respuestas e integraciones externas. |
| TST-17 | Pruebas de instalación y despliegue | Verificar instalación, actualización, compilación y publicación. |
| TST-18 | Pruebas de recuperación | Comprobar restauración, copias de seguridad y continuidad. |
| TST-19 | Pruebas de documentación | Verificar existencia, actualización, enlaces y correspondencia documental. |
| TST-20 | Pruebas de trazabilidad | Comprobar relaciones entre requisitos, cambios, pruebas y resultados. |
| TST-21 | Pruebas de dependencias | Verificar versiones, licencias, vulnerabilidades y compatibilidad. |
| TST-22 | Pruebas de calidad del código | Analizar complejidad, duplicidades, convenciones y deuda técnica. |
| TST-23 | Pruebas de IA y agentes | Comprobar resultados, permisos, restricciones y acciones de agentes. |
| TST-24 | Pruebas de cumplimiento normativo | Verificar requisitos legales, técnicos y administrativos aplicables. |

### 3.2. Pruebas documentales

| ID | Prueba | Qué verifica |
|---|---|---|
| DOC-T01 | Existencia | Que los documentos obligatorios existen. |
| DOC-T02 | Estructura | Que respetan las plantillas y apartados establecidos. |
| DOC-T03 | Actualización | Que se han actualizado cuando corresponde. |
| DOC-T04 | Coherencia | Que coinciden con la implementación real. |
| DOC-T05 | Referencias | Que los enlaces y referencias funcionan. |
| DOC-T06 | Trazabilidad | Que los requisitos y cambios tienen documentación asociada. |
| DOC-T07 | Versionado | Que las versiones y fechas son correctas. |
| DOC-T08 | Integridad | Que no faltan apartados, anexos o evidencias obligatorias. |
| DOC-T09 | Generación | Que la documentación puede generarse correctamente. |
| DOC-T10 | Vigencia | Que no contiene instrucciones o especificaciones obsoletas. |

## 4. Modalidades de ejecución

| Modalidad | Funcionamiento |
|---|---|
| Cambios | Analiza el último conjunto de modificaciones y ejecuta las comprobaciones afectadas. |
| Individual | Ejecuta una prueba concreta identificada. |
| Predefinida | Ejecuta un procedimiento de verificación previamente establecido. |
| Batería | Ejecuta un conjunto organizado de pruebas relacionadas. |
| Completa | Ejecuta todas las pruebas aplicables al proyecto. |
| Automática por evento | Se dispara ante commits, cambios de archivos, compilaciones o despliegues. |
| Manual | Requiere intervención humana o comprobación visual. |
| Comparativa | Compara resultados actuales con anteriores o referencias. |
| Aceptación final | Verifica que el proyecto cumple los requisitos para su entrega. |

## 5. Verificación de cambios

Ciclo de verificación de cambios:

1. Identificación del cambio.
2. Análisis de impacto.
3. Selección de pruebas.
4. Ejecución.
5. Verificación de resultados.
6. Generación de evidencias.
7. Aceptación o rechazo.

Regla fundamental: no basta con que el agente diga que ha terminado. Debe demostrar qué ha cambiado, qué pruebas ha ejecutado y cuáles han sido sus resultados.

## 6. Ficha normalizada de cada prueba

| Campo | Descripción |
|---|---|
| ID | Identificador único e invariable. |
| Name | Nombre descriptivo. |
| Family | Categoría de prueba. |
| Objective | Qué pretende verificar. |
| Scope | Elementos que comprueba. |
| Preconditions | Qué necesita para ejecutarse. |
| Procedure | Qué operaciones realiza. |
| Expected result | Qué condiciones debe cumplir. |
| Acceptance criteria | Cuándo se considera superada. |
| Criticality | Importancia del incumplimiento. |
| Automation | Automática, manual o mixta. |
| Dependencies | Otras pruebas o recursos necesarios. |
| Evidence | Registros, informes, capturas y resultados. |
| Execution | Comando o mecanismo para invocarla. |

## 7. Interfaz común de comandos (ejemplos)

- `test run DOC-T01`
- `test run DOC`
- `test run SEC`
- `test suite FULL`
- `test changes`
- `test all`
- `test report`

## 8. Baterías predefinidas

| Código | Nombre | Finalidad |
|---|---|---|
| RÁPIDAS | Comprobaciones rápidas | Verificaciones esenciales. |
| CAMBIOS | Verificación de cambios | Comprobar modificaciones realizadas. |
| CÓDIGO | Calidad del código | Estilo, análisis estático y pruebas unitarias. |
| SEGURIDAD | Seguridad | Vulnerabilidades, secretos y protección. |
| DOCUMENTACIÓN | Integridad documental | Existencia, actualización y coherencia. |
| DATOS | Integridad de datos | Bases de datos, migraciones y persistencia. |
| INTEGRACIÓN | Integración | APIs, servicios y dependencias. |
| RENDIMIENTO | Rendimiento | Carga, estrés y eficiencia. |
| DESPLIEGUE | Despliegue | Compilación, instalación y publicación. |
| REGRESIÓN | Regresión | Detección de errores introducidos. |
| CUMPLIMIENTO | Cumplimiento normativo | Requisitos legales y técnicos. |
| COMPLETAS | Verificación completa | Todas las pruebas aplicables. |
| PUBLICACIÓN | Validación de publicación | Verificación previa a una entrega o versión. |
| FUNCIONALES | Pruebas funcionales | Verificar funciones y requisitos. |
| INTERFAZ | Interfaz y experiencia | Navegación, presentación y usabilidad. |
| ACCESIBILIDAD | Accesibilidad | Cumplimiento de criterios de accesibilidad. |
| COMPATIBILIDAD | Compatibilidad | Sistemas operativos, navegadores y plataformas. |
| INFRAESTRUCTURA | Infraestructura | Servidores, contenedores y servicios. |
| RECUERACIÓN | Recuperación | Copias de seguridad y restauración. |
| TRAZABILIDAD | Trazabilidad | Correspondencia entre requisitos, cambios y pruebas. |
| DEPENDENCIAS | Dependencias | Versiones, licencias y vulnerabilidades. |
| ACEPTACIÓN | Aceptación | Validación de requisitos antes de dar por terminado el proyecto. |
| NORMATIVA | Normativa | Legislación y documentación oficial exigible. |

Las baterías deberían poder componerse de otras baterías y admitir excepciones justificadas.

## 9. Reglas transversales

1. Testeabilidad universal: todo elemento susceptible de verificación debe disponer de un método de comprobación.
2. Independencia: las pruebas deben poder ejecutarse individualmente.
3. Reutilización: las pruebas deben poder incorporarse a diferentes baterías.
4. Automatización: automatizar todo aquello que sea técnicamente viable.
5. Verificación de cambios: toda modificación debe generar una evaluación de impacto y las pruebas correspondientes.
6. Regresión: los cambios no deben deteriorar funcionalidades existentes.
7. Documentación obligatoria: los cambios documentales deben formar parte de las comprobaciones.
8. Trazabilidad: cada prueba debe estar vinculada a los elementos que verifica.
9. Evidencias: los resultados deben quedar registrados y ser consultables.
10. Reproducibilidad: una prueba debe poder repetirse bajo las mismas condiciones.
11. Aislamiento: las pruebas deben evitar alterar datos reales o entornos de producción.
12. Criterios objetivos: los resultados no pueden depender exclusivamente de la valoración subjetiva del agente.
13. Control de falsos positivos: las pruebas deben distinguir errores reales de advertencias y limitaciones.
14. Integridad: no se permite modificar o eliminar pruebas para ocultar un incumplimiento sin autorización y justificación.
15. Cobertura: debe conocerse qué elementos están probados, cuáles no y por qué.

## 10. Arquitectura del SIVP

Componentes:

1. Catálogo: definiciones, identificadores y criterios de aceptación.
2. Ejecutor: ejecución individual, selectiva y automatizada.
3. Baterías: conjuntos de pruebas reutilizables.
4. Evidencias: resultados, registros e informes históricos.
5. Políticas de aceptación: condiciones para aprobar cambios, versiones y publicaciones.

El SIVP se orquesta centralmente.

## 11. Naturaleza de las pruebas (metadatos)

- Deterministas: mismas entradas y condiciones → mismo resultado.
- No deterministas: resultados variables (p. ej., agentes de IA).
- Destructivas: modifican o eliminan datos, infraestructura o recursos.
- No destructivas: verifican sin alterar el estado examinado.
- Estáticas: analizan sin ejecutar el sistema.
- Dinámicas: ejecutan o interactúan con el sistema.

Estas propiedades deben ser metadatos de cada prueba, no categorías excluyentes.
