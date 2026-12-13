# Equidad - Norma Universal

## Propósito

Establecer los requisitos para evaluar y mitigar sesgos, discriminación y impactos desproporcionados en sistemas, algoritmos y procesos de decisión que afecten a personas.

## Alcance

Aplica a todos los sistemas que tomen decisiones automatizadas o semiautomatizadas con impacto en:
- Acceso a servicios, empleo, crédito, educación, salud
- Asignación de recursos, prioridades, puntuaciones
- Moderación, recomendación, clasificación de contenido

## Requisitos

### EQD-001 (M): Evaluación de sesgo
**Debe** existir un proceso documentado para identificar, medir y mitigar sesgos en datos de entrenamiento, características y resultados del modelo.

**Evidencia**: Informe de bias testing con métricas por grupos protegidos.

### EQD-002 (M): Métricas de equidad
**Debe** definirse y monitorearse al menos una métrica de equidad relevante:
- Paridad demográfica (Demographic Parity)
- Igualdad de oportunidades (Equal Opportunity)
- Paridad de odds igualados (Equalized Odds)
- Calibración entre grupos

**Evidencia**: Dashboard/métricas con desglose por grupos demográficos.

### EQD-003 (C): Datasets representativos
**Debe** documentarse la representatividad de datos de entrenamiento/validación respecto a la población afectada.

**Evidencia**: Data cards / dataset cards con estadísticas demográficas.

### EQD-004 (M): No discriminación
**No debe** el sistema producir impactos desproporcionados injustificados sobre grupos protegidos (edad, género, raza, discapacidad, origen, religión, orientación sexual).

**Evidencia**: Análisis de impacto dispar (disparate impact analysis) documentado.

### EQD-005 (M): Transparencia y recurso
**Debe** existir mecanismo para que personas afectadas puedan:
- Solicitar explicación de decisiones automatizadas
- Impugnar decisiones con intervención humana
- Acceder a datos personales usados en la decisión

**Evidencia**: Procedimiento documentado y canal de reclamación funcional.

### EQD-006 (R): Auditoría periódica
**Debe** realizarse auditoría de equidad al menos anual o tras cambios significativos en modelo/datos.

**Evidencia**: Informe de auditoría con fecha, alcance, hallazgos y plan de acción.

## Referencias

- ISO/IEC TR 24027:2021 (Bias in AI systems)
- EU AI Act Annex III (High-risk AI systems)
- NIST AI RMF 1.0 (Fairness)
- IEEE 7000-2021 (Ethical system design)