# SPDX-FileCopyrightText: 2026 Ydalgo
# SPDX-License-Identifier: EUPL-1.2 OR AGPL-3.0-only

"""Motor de aplicabilidad: determina qué requisitos aplican a un perfil de proyecto."""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from datetime import datetime, timezone
import json

from .models import (
    Requirement,
    ApplicabilityRule,
    ApplicabilityStatus,
    Instrument,
    InstrumentStatus,
)


@dataclass
class ApplicabilityResult:
    """Resultado de la evaluación de aplicabilidad de un requisito concreto."""
    requirement_id: str
    status: ApplicabilityStatus
    matched_rules: List[str] = field(default_factory=list)
    missing_data: List[str] = field(default_factory=list)
    confidence: float = 1.0
    explanation: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "requirement_id": self.requirement_id,
            "status": self.status.value,
            "matched_rules": self.matched_rules,
            "missing_data": self.missing_data,
            "confidence": self.confidence,
            "explanation": self.explanation,
        }


@dataclass
class ProjectProfile:
    """Perfil de proyecto para la evaluación de aplicabilidad."""
    # Ubicación y operación
    pais_operacion: List[str] = field(default_factory=list)
    pais_establecimiento: List[str] = field(default_factory=list)

    # Naturaleza de la entidad
    sector: Optional[str] = None
    naturaleza_publica: bool = False
    tamano_entidad: Optional[str] = None      # Valores: micro, pequena, mediana, grande

    # Finalidad y usuarios
    finalidad: Optional[str] = None
    usuarios_previstos: List[str] = field(default_factory=list)

    # Datos personales
    categorias_datos: List[str] = field(default_factory=list)
    tiene_menores_vulnerables: bool = False

    # IA
    usa_ia: bool = False
    finalidad_ia: Optional[str] = None
    rol_ia: Optional[str] = None              # Valores: provider, deployer, importer, distributor

    # Cadena de suministro
    rol_cadena_suministro: Optional[str] = None
    comercializa_producto: bool = False
    producto_digital: bool = False

    # Infraestructuras y criticidad
    infraestructuras_criticas: bool = False
    sector_regulado: Optional[str] = None

    # Contratos y certificaciones
    requisitos_contractuales: List[str] = field(default_factory=list)
    licencias_requeridas: List[str] = field(default_factory=list)
    certificaciones_solicitadas: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convierte a diccionario para la evaluación de reglas."""
        return {
            "pais_operacion": self.pais_operacion,
            "pais_establecimiento": self.pais_establecimiento,
            "sector": self.sector,
            "naturaleza_publica": self.naturaleza_publica,
            "tamano_entidad": self.tamano_entidad,
            "finalidad": self.finalidad,
            "usuarios_previstos": self.usuarios_previstos,
            "categorias_datos": self.categorias_datos,
            "tiene_menores_vulnerables": self.tiene_menores_vulnerables,
            "usa_ia": self.usa_ia,
            "finalidad_ia": self.finalidad_ia,
            "rol_ia": self.rol_ia,
            "rol_cadena_suministro": self.rol_cadena_suministro,
            "comercializa_producto": self.comercializa_producto,
            "producto_digital": self.producto_digital,
            "infraestructuras_criticas": self.infraestructuras_criticas,
            "sector_regulado": self.sector_regulado,
            "requisitos_contractuales": self.requisitos_contractuales,
            "licencias_requeridas": self.licencias_requeridas,
            "certificaciones_solicitadas": self.certificaciones_solicitadas,
        }

    def get_missing_fields(self, required_fields: List[str]) -> List[str]:
        """Comprueba qué campos obligatorios faltan en el perfil."""
        missing = []
        profile_dict = self.to_dict()
        for field_name in required_fields:
            if field_name not in profile_dict or not profile_dict[field_name]:
                missing.append(field_name)
        return missing


class ApplicabilityEngine:
    """Motor para evaluar la aplicabilidad de requisitos frente a perfiles de proyecto."""

    def __init__(self):
        self.requirements: Dict[str, Requirement] = {}
        self.rules: Dict[str, List[ApplicabilityRule]] = {}  # requirement_id -> reglas
        self.instruments: Dict[str, Instrument] = {}

    def load_catalog(
        self,
        requirements: List[Requirement],
        rules: List[ApplicabilityRule],
        instruments: List[Instrument],
    ) -> None:
        """Carga los datos del catálogo en el motor."""
        self.requirements = {r.id: r for r in requirements}
        self.instruments = {i.id: i for i in instruments}

        # Agrupa las reglas por requisito
        self.rules = {}
        for rule in rules:
            if rule.requirement_id not in self.rules:
                self.rules[rule.requirement_id] = []
            self.rules[rule.requirement_id].append(rule)

    def evaluate_requirement(
        self,
        requirement_id: str,
        profile: ProjectProfile,
    ) -> ApplicabilityResult:
        """Evalúa la aplicabilidad de un requisito concreto."""
        requirement = self.requirements.get(requirement_id)
        if not requirement:
            return ApplicabilityResult(
                requirement_id=requirement_id,
                status=ApplicabilityStatus.PENDING,
                explanation="Requisito no encontrado en el catálogo",
                confidence=0.0,
            )

        # Comprueba el estado del instrumento
        instrument = self.instruments.get(requirement.instrument_id)
        if instrument and instrument.status != InstrumentStatus.IN_FORCE:
            return ApplicabilityResult(
                requirement_id=requirement_id,
                status=ApplicabilityStatus.NOT_APPLICABLE,
                explanation=f"El instrumento {instrument.id} tiene estado {instrument.status.value}",
                confidence=1.0,
            )

        # Comprueba las fechas
        now = datetime.now(timezone.utc).date()
        if instrument:
            if instrument.application_date:
                try:
                    app_date = datetime.fromisoformat(instrument.application_date).date()
                    if now < app_date:
                        return ApplicabilityResult(
                            requirement_id=requirement_id,
                            status=ApplicabilityStatus.NOT_APPLICABLE,
                            explanation=f"Instrumento aún no aplicable (fecha de aplicación: {instrument.application_date})",
                            confidence=1.0,
                        )
                except ValueError:
                    pass

            if instrument.repeal_date:
                try:
                    rep_date = datetime.fromisoformat(instrument.repeal_date).date()
                    if now > rep_date:
                        return ApplicabilityResult(
                            requirement_id=requirement_id,
                            status=ApplicabilityStatus.NOT_APPLICABLE,
                            explanation=f"Instrumento derogado el {instrument.repeal_date}",
                            confidence=1.0,
                        )
                except ValueError:
                    pass

        # Evalúa las reglas de aplicabilidad
        req_rules = self.rules.get(requirement_id, [])

        if not req_rules:
            # Sin reglas = aplicable por defecto (con advertencia)
            return ApplicabilityResult(
                requirement_id=requirement_id,
                status=ApplicabilityStatus.APPLICABLE,
                explanation="Sin reglas de aplicabilidad definidas; se asume aplicable por defecto",
                confidence=0.7,
            )

        # Contadores de resultados
        applicable_votes = 0
        not_applicable_votes = 0
        pending_votes = 0
        inconclusive_votes = 0
        matched_rules = []
        missing_data = []
        explanations = []

        for rule in req_rules:
            result = rule.evaluate(profile.to_dict())
            matched_rules.append(rule.id)

            if result == ApplicabilityStatus.APPLICABLE:
                applicable_votes += 1
                explanations.append(f"Regla {rule.id}: {rule.description or 'coincide'}")
            elif result == ApplicabilityStatus.NOT_APPLICABLE:
                not_applicable_votes += 1
                explanations.append(f"Regla {rule.id}: excluida - {rule.description or 'condición cumplida'}")
            elif result == ApplicabilityStatus.PENDING:
                pending_votes += 1
                # Comprueba los datos que faltan
                try:
                    condition = json.loads(rule.condition_json)
                    for key in condition.keys():
                        if key not in profile.to_dict() or not profile.to_dict()[key]:
                            missing_data.append(key)
                except json.JSONDecodeError:
                    pass
                explanations.append(f"Regla {rule.id}: pendiente - faltan datos o condición no cumplida")
            elif result == ApplicabilityStatus.INCONCLUSIVE:
                inconclusive_votes += 1
                # Comprueba los datos que faltan (condición no cumplida por campos ausentes del perfil)
                try:
                    condition = json.loads(rule.condition_json)
                    for key in condition.keys():
                        if key not in profile.to_dict() or not profile.to_dict()[key]:
                            missing_data.append(key)
                except json.JSONDecodeError:
                    pass
                explanations.append(f"Regla {rule.id}: inconcluso - condición no cumplida")

        # Determina el estado final
        if not_applicable_votes > 0 and applicable_votes == 0:
            final_status = ApplicabilityStatus.NOT_APPLICABLE
        elif applicable_votes > 0 and not_applicable_votes == 0:
            final_status = ApplicabilityStatus.APPLICABLE
        elif applicable_votes > 0 and not_applicable_votes > 0:
            # Conflicto: inclusión y exclusión explícitas
            final_status = ApplicabilityStatus.PENDING
            explanations.append("CONFLICTO: reglas de inclusión y exclusión coinciden simultáneamente")
        elif pending_votes > 0:
            final_status = ApplicabilityStatus.PENDING
        else:
            # Solo votos inconclusos = PENDING
            final_status = ApplicabilityStatus.PENDING

        # Calcula la confianza
        total_rules = len(req_rules)
        if total_rules > 0:
            confidence = max(applicable_votes, not_applicable_votes) / total_rules
        else:
            confidence = 0.5

        return ApplicabilityResult(
            requirement_id=requirement_id,
            status=final_status,
            matched_rules=matched_rules,
            missing_data=list(set(missing_data)),
            confidence=confidence,
            explanation="; ".join(explanations) if explanations else "Evaluado",
        )

    def evaluate_all(
        self,
        profile: ProjectProfile,
        instrument_filter: Optional[List[str]] = None,
    ) -> List[ApplicabilityResult]:
        """Evalúa todos los requisitos para un perfil."""
        results = []

        for req_id, requirement in self.requirements.items():
            # Filtra por instrumento si se especifica
            if instrument_filter and requirement.instrument_id not in instrument_filter:
                continue

            result = self.evaluate_requirement(req_id, profile)
            results.append(result)

        return results

    def get_applicable_requirements(
        self,
        profile: ProjectProfile,
        instrument_filter: Optional[List[str]] = None,
    ) -> List[Requirement]:
        """Obtiene la lista de requisitos aplicables."""
        results = self.evaluate_all(profile, instrument_filter)
        applicable_ids = [r.requirement_id for r in results if r.status == ApplicabilityStatus.APPLICABLE]
        return [self.requirements[req_id] for req_id in applicable_ids]

    def get_summary(self, results: List[ApplicabilityResult]) -> Dict[str, int]:
        """Obtiene el recuento resumen por estado."""
        summary = {
            "total": len(results),
            "applicable": 0,
            "not_applicable": 0,
            "pending": 0,
        }
        for r in results:
            if r.status == ApplicabilityStatus.APPLICABLE:
                summary["applicable"] += 1
            elif r.status == ApplicabilityStatus.NOT_APPLICABLE:
                summary["not_applicable"] += 1
            elif r.status == ApplicabilityStatus.PENDING:
                summary["pending"] += 1
        return summary
